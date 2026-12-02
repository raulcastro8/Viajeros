import {randomUUID} from 'node:crypto';

const providerEndpoint = 'https://api.api.sh/omio/v1/search';
const modes = ['train','bus','flight'];
const queries = new Map();
const tickets = new Map();
let active = 0;
const maxAge = 15 * 60 * 1000;

function safeBookingUrl(value) {
  try {
    const url = new URL(value);
    if (url.protocol==='https:' && ['www.omio.com','www.omio.es'].includes(url.host) &&
        /^\/app\/search-frontend\/results\/[a-z\d-]+(?:\/(?:train|bus|flight|ferry))?\/?$/i.test(url.pathname) &&
        !url.username && !url.password) return url.href;
  } catch {}
  return null;
}

function journeyKey(trip) {
  const segments = Array.isArray(trip.segments) ? trip.segments : [];
  return JSON.stringify([trip.mode, trip.departure, trip.arrival, trip.operator_code || trip.operator,
    trip.stops, segments.map(segment=>[segment.from?.id || segment.from?.name,segment.to?.id || segment.to?.name,
      segment.departure,segment.arrival,segment.service])]);
}

function normalizeOffers(data, mode) {
  const acceptedModes = mode==='all' ? modes : [mode];
  const trips = (Array.isArray(data.trips) ? data.trips : []).filter(trip=>
    acceptedModes.includes(trip.mode) && Number.isFinite(Date.parse(trip.departure)) &&
    Date.parse(trip.arrival)>Date.parse(trip.departure)
  ).map(trip=>{
    const segments = Array.isArray(trip.segments) ? trip.segments : [];
    const amount = trip.bookable===true && trip.price!==null && trip.price!=='' &&
      Number.isFinite(Number(trip.price)) && Number(trip.price)>=0 && /^[A-Z]{3}$/.test(trip.currency)
      ? Number(trip.price) : null;
    return {
      key:journeyKey(trip), mode:trip.mode, amount, currency:amount===null?null:trip.currency,
      departure:trip.departure, arrival:trip.arrival, duration:trip.duration_min,
      stops:trip.stops, operator:trip.operator || 'Operador sin especificar',
      origin:segments[0]?.from?.name || '', destination:segments.at(-1)?.to?.name || '',
      split:trip.split_ticket===true
    };
  });
  return trips.sort((a,b)=>a.departure.localeCompare(b.departure));
}

async function providerSearch(query, key, fresh) {
  const cacheKey = JSON.stringify([query,fresh]);
  const existing = queries.get(cacheKey);
  if (existing?.until > Date.now()) return existing.promise;
  if (active >= 3) throw Object.assign(new Error('Hay varias búsquedas en curso. Inténtalo en unos segundos.'),{status:429});
  if (queries.size>=100) queries.delete(queries.keys().next().value);
  const params = new URLSearchParams({
    from:query.from,to:query.to,date:query.date,modes:query.mode==='all'?modes.join(','):query.mode,
    adults:'1',currency:'EUR',locale:'es',sort:'price',limit:'300',fresh:'1',raw:'0'
  });
  active++;
  const promise = (async ()=>{
    try {
      const response = await fetch(providerEndpoint+'?'+params,{headers:{'x-api-key':key},signal:AbortSignal.timeout(35000)});
      if (response.status===404) return {offers:[],bookingUrl:null};
      if (!response.ok) throw new Error('El proveedor no ha devuelto tarifas. Prueba los enlaces de consulta.');
      const body = await response.json();
      const data = body.data ?? body;
      if (body.success===false || !Array.isArray(data.trips)) throw new Error('Respuesta de tarifas no disponible.');
      return {offers:normalizeOffers(data,query.mode),bookingUrl:safeBookingUrl(data.url),
        checkedAt:data.fetched_at || body.fetched_at || new Date().toISOString()};
    } catch (error) {
      queries.delete(cacheKey);
      throw error;
    } finally {active--;}
  })();
  queries.set(cacheKey,{promise,until:Date.now()+(fresh?2000:45000)});
  return promise;
}

export async function fareResponse(url, key, validDate) {
  if (!key) return [503,{error:'El motor de precios requiere configurar la clave de API.SH en el servidor.'}];
  try {
    if (url.pathname==='/api/fares/recheck') {
      const id=url.searchParams.get('id');
      const ticket=tickets.get(id);
      if (!ticket || ticket.until<Date.now()) return [410,{error:'La consulta ha caducado. Vuelve a buscar el viaje.'}];
      const result=await providerSearch({...ticket.query,mode:ticket.offer.mode},key,true);
      const current=result.offers.find(offer=>offer.key===ticket.offer.key && offer.amount!==null && offer.currency===ticket.offer.currency);
      if (!current) return [404,{error:'El proveedor ya no devuelve esta tarifa.',bookingUrl:result.bookingUrl}];
      return [200,{amount:current.amount,currency:current.currency,
        changed:current.amount!==ticket.offer.amount,checkedAt:result.checkedAt,bookingUrl:result.bookingUrl}];
    }
    const query={
      from:(url.searchParams.get('from')||'').trim(),to:(url.searchParams.get('to')||'').trim(),
      date:url.searchParams.get('date'),mode:url.searchParams.get('mode')||'all'
    };
    if (!query.from||!query.to||query.from.length>100||query.to.length>100||
        query.from.toLowerCase()===query.to.toLowerCase()||!validDate(query.date)||!['all',...modes].includes(query.mode)) {
      return [400,{error:'Comprueba el origen, el destino, la fecha y el transporte.'}];
    }
    const result=await providerSearch(query,key,false);
    const offers=modes.flatMap(mode=>result.offers.filter(offer=>offer.mode===mode).slice(0,100)).map(offer=>{
      if (tickets.size>=3000) tickets.delete(tickets.keys().next().value);
      const id=offer.amount===null?null:randomUUID();
      if (id) tickets.set(id,{query,offer,until:Date.now()+maxAge});
      const {key:journey,...publicOffer}=offer;
      return {...publicOffer,id};
    });
    return [200,{offers,bookingUrl:result.bookingUrl,checkedAt:result.checkedAt}];
  } catch (error) {
    return [error.status || 502,{error:error.status===429?error.message:'No se han podido consultar las tarifas. Prueba los enlaces del proveedor.'}];
  }
}

let liveSearch;
async function renderLiveFlights(search) {
  liveSearch?.abort();
  const panel = el('live-flights');
  const base = window.VIA_EUROPA.apiBase;
  if (!base || !search.to || search.transport==='train' || search.transport==='bus') return;
  const controller = new AbortController();
  liveSearch = controller;
  panel.hidden = false;
  const codes = search.departures.map(name=>[name,locationCode(name).toUpperCase()]);
  const to = locationCode(search.to).toUpperCase();
  const via = search.via && !autoStop(search.via) ? search.via : '';
  const isCode = value => /^[A-Z]{3}$/.test(value);
  if (!isCode(to) || (via && !isCode(locationCode(via).toUpperCase())) || !codes.some(([,code])=>isCode(code))) {
    panel.textContent = 'Para comparar vuelos aquí, selecciona ciudades del catálogo o introduce códigos IATA.';
    return;
  }
  panel.textContent = 'Consultando vuelos para un adulto…';
  const results = [];
  for (const [name,from] of codes) {
    if (!isCode(from) || from===to) continue;
    const stops = autoStop(search.via) ? stopCandidates({from:name,to:search.to}) : via ? [via] : [];
    const routes = ['',...stops];
    for (const stop of routes) {
      if (controller.signal.aborted) return;
      const params = new URLSearchParams({from,to,date:search.date});
      if (stop) {params.set('via',locationCode(stop).toUpperCase());params.set('onward',search.onward);}
      try {
        const response = await fetch(base.replace(/\/$/,'')+'/api/flights?'+params,{signal:controller.signal});
        const data = await response.json();
        if (!response.ok) throw new Error(data.error);
        const usable = stop ? data.offers.filter(o=>waitingMinutes(o)>=360) : data.offers;
        const groups = groupCurrencies(usable);
        const offers = [...groups.values()].flatMap(list=>list.sort((a,b)=>a.amount-b.amount).slice(0,8));
        results.push({name,stop,offers,test:data.test});
      } catch {
        if (controller.signal.aborted) return;
        results.push({name,stop,error:true});
      }
    }
  }
  if (controller.signal.aborted) return;
  const section = ({name,stop,offers,test,error}) => {
    const title = 'Desde '+escape(name)+(stop?' vía '+escape(stop):'');
    if (error || !offers.length) return '<h3>'+title+'</h3><p>'+(error?'Consulta no disponible. Revisa los enlaces de proveedores.':'El proveedor no devolvió ofertas.')+'</p>';
    return '<h3>'+title+'</h3>'+(test?'<p>Tarifas de prueba del proveedor.</p>':'')+offers.map(offer=>{
      const price = new Intl.NumberFormat('es-ES',{style:'currency',currency:offer.currency}).format(offer.amount);
      const legs = offer.slices.map(slice=>{
        const route = slice.segments.map(seg=>escape(seg.from+' '+seg.leave.replace('T',' ')+' → '+seg.to+' '+seg.arrive.replace('T',' ')+' · '+seg.carrier)).join('<br>');
        return '<p>'+route+'<br>'+ (slice.segments.length===1?'Directo':(slice.segments.length-1)+' escala(s)')+'</p>';
      }).join('');
      const wait = stop ? '<p>Tiempo entre vuelos: '+time(waitingMinutes(offer))+' en el mismo aeropuerto.</p>' : '';
      return '<article class="card"><strong>'+escape(price)+'</strong>'+legs+wait+'</article>';
    }).join('');
  };
  panel.innerHTML = '<h3>Vuelos del proveedor</h3>'+results.map(section).join('');
}
function groupCurrencies(offers) {
  const groups = new Map();
  for (const offer of offers) {
    if (!groups.has(offer.currency)) groups.set(offer.currency,[]);
    groups.get(offer.currency).push(offer);
  }
  return groups;
}

function waitingMinutes(offer) {
  const arrive = offer.slices[0]?.segments.at(-1);
  const leave = offer.slices[1]?.segments[0];
  if (!arrive || !leave || arrive.to!==leave.from) return 0;
  return Math.round((Date.parse(leave.leave+'Z')-Date.parse(arrive.arrive+'Z'))/60000);
}

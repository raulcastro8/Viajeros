import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {fareResponse} from './fares.mjs';

const assets = new Map([
  ['/', ['index.html', 'text/html']], ['/index.html', ['index.html', 'text/html']],
  ['/style.css', ['style.css', 'text/css']], ['/app.js', ['app.js', 'text/javascript']],
  ['/vuelos.js', ['vuelos.js', 'text/javascript']], ['/precios.js', ['precios.js', 'text/javascript']], ['/horarios.js', ['horarios.js', 'text/javascript']], ['/config.js', ['config.js', 'text/javascript']], ['/live.js', ['live.js', 'text/javascript']]
]);
const token = process.env.DUFFEL_ACCESS_TOKEN;
const allowedOrigin = process.env.PAGES_ORIGIN;
const iata = /^[A-Z]{3}$/;
const datePattern = /^\d{4}-\d{2}-\d{2}$/;
const validDate = date => datePattern.test(date) && Number.isFinite(Date.parse(date)) &&
  new Date(date).toISOString().slice(0,10) === date && date >= new Date().toISOString().slice(0,10);
const cache = new Map();
let busy = 0;

async function getOffers(slices) {
  const key = JSON.stringify(slices);
  const cached = cache.get(key);
  if (cached && cached.until > Date.now()) return cached.promise;
  if (busy >= 4) throw new Error('Hay varias búsquedas en curso. Inténtalo en unos segundos.');
  if (cache.size >= 100) cache.delete(cache.keys().next().value);
  busy++;
  const promise = (async () => {
    try {
      const response = await fetch('https://api.duffel.com/air/offer_requests?return_offers=true&supplier_timeout=10000',{
        method:'POST', signal:AbortSignal.timeout(16000),
        headers:{Authorization:'Bearer '+token,'Duffel-Version':'v2','Content-Type':'application/json',Accept:'application/json','Accept-Encoding':'gzip'},
        body:JSON.stringify({data:{slices,passengers:[{type:'adult'}],cabin_class:'economy'}})
      });
      if (!response.ok) throw new Error('El proveedor de vuelos no pudo completar la consulta.');
      const {data} = await response.json();
      return data.offers.filter(o=>Number.isFinite(Number(o.total_amount))).slice(0,1000).map(o=>({
        amount:Number(o.total_amount),currency:o.total_currency,expires:o.expires_at,
        slices:o.slices.map(s=>({duration:s.duration,segments:s.segments.map(x=>({
          from:x.origin.iata_code,to:x.destination.iata_code,leave:x.departing_at,arrive:x.arriving_at,
          carrier:x.marketing_carrier.name
        }))}))
      }));
    } catch (error) {
      cache.delete(key);
      throw error;
    } finally {busy--;}
  })();
  cache.set(key,{promise,until:Date.now()+60000});
  return promise;
}

const server = createServer(async (req,res)=>{
  const url = new URL(req.url,'http://localhost');
  const json = (status,value) => {
    res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store',
      ...(allowedOrigin && req.headers.origin===allowedOrigin ? {'Access-Control-Allow-Origin':allowedOrigin,Vary:'Origin'} : {})});
    res.end(JSON.stringify(value));
  };
  if (req.method!=='GET') return json(405,{error:'Método no admitido.'});
  if (url.pathname==='/api/status') return json(200,{apiShConfigured:Boolean(process.env.APISH_KEY),duffelConfigured:Boolean(token)});
  if (['/api/fares','/api/fares/recheck'].includes(url.pathname)) {
    const [status,data]=await fareResponse(url,process.env.APISH_KEY,validDate);
    return json(status,data);
  }
  if (url.pathname==='/api/flights') {
    if (!token) return json(503,{error:'La consulta de vuelos aún no está configurada.'});
    const from=url.searchParams.get('from'),to=url.searchParams.get('to'),date=url.searchParams.get('date');
    const via=url.searchParams.get('via'),onward=url.searchParams.get('onward');
    if (!from||!to||!iata.test(from)||!iata.test(to)||from===to||!validDate(date)||
      (via && (!iata.test(via)||[from,to].includes(via)||!validDate(onward)||onward<date))) {
      return json(400,{error:'Comprueba los códigos IATA y las fechas.'});
    }
    const slices=[{origin:from,destination:via||to,departure_date:date}];
    if(via) slices.push({origin:via,destination:to,departure_date:onward});
    try {
      return json(200,{test:token.startsWith('duffel_test_'),offers:await getOffers(slices)});
    } catch(error) {
      return json(502,{error:error.message?.startsWith('Hay varias') ? error.message : 'El proveedor no respondió. Consulta también los enlaces externos.'});
    }
  }
  const timetable = /^\/horarios\/(?:(?:index|vuelos)\.json|(?:renfe|flix|alsa)\/(?:stops(?:-\d+)?|\d{8})\.json)$/.test(url.pathname);
  const asset = timetable ? [url.pathname.slice(1),'application/json'] : assets.get(url.pathname);
  if (!asset) return json(404,{error:'Página no encontrada.'});
  try {
    let source=await readFile(new URL('./'+asset[0],import.meta.url));
    if (url.pathname==='/config.js') source='window.VIA_EUROPA = {apiBase: location.origin};';
    res.writeHead(200,{'Content-Type':asset[1]+'; charset=utf-8'}).end(source);
  } catch {json(500,{error:'No se pudo cargar la página.'});}
});
server.listen(Number(process.env.PORT)||8080);

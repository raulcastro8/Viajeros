const timetableCache = new Map();
let timetableRequest = 0;
const cityAliases = {
  londres:['london'], paris:['paris'], bruselas:['brussels','brussel','bruxelles'],
  lisboa:['lisbon'], oporto:['porto'], berlin:['berlin'], munich:['munchen','munich'],
  amsterdam:['amsterdam'], ginebra:['geneve','geneva'], zurich:['zurich','zuerich'],
  roma:['rome'], florencia:['firenze','florence'], milan:['milano','milan'],
  viena:['wien','vienna'], praga:['praha','prague'], varsovia:['warszawa','warsaw'],
  'san sebastian':['donostia','san sebastian'],
  'a coruna':['la coruna','a coruna'], 'santiago':['santiago de compostela']
};
function stationMatches(station, city) {
  const clean = name => normalize(name).replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const target = clean(city);
  const label = clean(station);
  return [target,...(cityAliases[target] || [])].some(name=>label===name || label.startsWith(name+' '));
}
async function scheduleData(path) {
  if (!timetableCache.has(path)) {
    if (timetableCache.size>24) timetableCache.delete(timetableCache.keys().next().value);
    timetableCache.set(path,fetch(new URL('horarios/'+path,document.baseURI)).then(response=>{
      if (!response.ok) throw new Error('Horarios no disponibles');
      return response.json();
    }).catch(error=>{timetableCache.delete(path);throw error;}));
  }
  return timetableCache.get(path);
}
function serviceDate(date, offset) {
  const day = new Date(date+'T00:00:00Z');
  day.setUTCDate(day.getUTCDate()+offset);
  return day.toISOString().slice(0,10).replace(/-/g,'');
}
function clock(day, minutes, agencyZone, stationZone) {
  const instant = new Date(Date.UTC(+day.slice(0,4),+day.slice(4,6)-1,+day.slice(6,8),0,minutes));
  if (agencyZone!=='UTC') return instant.toISOString().slice(0,16).replace('T',' ');
  const options = {timeZone:stationZone || 'UTC',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'};
  const parts = Object.fromEntries(new Intl.DateTimeFormat('sv-SE',options).formatToParts(instant).map(p=>[p.type,p.value]));
  return parts.year+'-'+parts.month+'-'+parts.day+' '+parts.hour+':'+parts.minute;
}
function directSchedules(stops, patterns, day, search) {
  const origins = new Set(), destinations = new Set();
  stops.forEach(([name],index)=>{
    if (search.departures.some(city=>stationMatches(name,city))) origins.add(index);
    if (stationMatches(name,search.to)) destinations.add(index);
  });
  const result = [];
  if (!origins.size || !destinations.size) return result;
  for (const [mode,operator,line,zone,sequence] of patterns) {
    if (search.transport!=='all' && search.transport!==mode) continue;
    for (let i=0;i<sequence.length-1;i++) {
      const [from,depart,,pickup] = sequence[i];
      if (!origins.has(from) || !(pickup & 1)) continue;
      const departure = clock(day,depart,zone,stops[from][1]);
      if (!departure.startsWith(search.date+' ')) continue;
      for (const [to,,arrive,dropoff] of sequence.slice(i+1)) {
        if (to===from || !destinations.has(to) || !(dropoff & 2)) continue;
        const arrival = clock(day,arrive,zone,stops[to][1]);
        result.push({mode,operator,line,from:stops[from][0],to:stops[to][0],departure,arrival,duration:arrive-depart});
      }
    }
  }
  return result;
}
async function renderTimetables(search) {
  const request = ++timetableRequest;
  const panel = el('timetable');
  panel.hidden = !search.to || search.transport==='flight';
  if (panel.hidden) return;
  panel.textContent = 'Consultando horarios programados…';
  try {
    const index = await scheduleData('index.json');
    const days = [-2,-1,0,1].map(offset=>serviceDate(search.date,offset));
    const sources = Object.entries(index).filter(([key])=>key!=='renfe'||search.transport!=='bus');
    const batches = await Promise.allSettled(sources.map(async ([key,feed])=>{
      const available = days.filter(day=>feed.days.includes(day));
      if (!available.length) throw new Error(feed.name);
      const stops = await scheduleData(key+'/stops.json');
      return (await Promise.all(available.map(async day=>directSchedules(stops,await scheduleData(key+'/'+day+'.json'),day,search)))).flat();
    }));
    if (request!==timetableRequest) return;
    const schedules = [...new Map(batches.flatMap(batch=>batch.status==='fulfilled'?batch.value:[]).map(row=>[JSON.stringify(row),row])).values()]
      .sort((a,b)=>a.departure.localeCompare(b.departure)||a.duration-b.duration);
    const unavailable = batches.flatMap((batch,i)=>batch.status==='rejected'?[sources[i][1].name]:[]);
    const credits = '<p>Horarios programados. Fuentes: '+link('https://data.renfe.com/dataset/horarios-de-alta-velocidad-larga-distancia-y-media-distancia','Renfe Data')+link('https://www.transit.land/data/feeds/f-u-flixbus/','FlixBus / FlixTrain')+'</p>';
    const cards = schedules.slice(0,100).map(row=>'<article class="card"><strong>'+escape(labels[row.mode]+' · '+row.operator+' · Directo')+'</strong><p>'+
      escape(row.departure.slice(11)+' '+row.from)+' → '+escape((row.arrival.startsWith(search.date)?row.arrival.slice(11):row.arrival)+' '+row.to)+
      '</p><p>'+escape(time(row.duration))+'</p>'+link({Renfe:'https://www.renfe.com/es/es',FlixBus:'https://www.flixbus.es/',FlixTrain:'https://www.flixtrain.com/'}[row.operator],'Consultar precio')+'</article>').join('');
    panel.innerHTML = '<h3>Horarios de tren y autobús</h3>'+(unavailable.length?'<p>Sin datos para esta fecha de '+escape(unavailable.join(', '))+'.</p>':'')+
      (cards?'<div class="cards">'+cards+'</div>':'<p>Sin trayectos directos en los horarios consultados. Revisa los enlaces para otros operadores y conexiones.</p>')+
      (schedules.length>100?'<p>Mostrando los primeros 100 horarios.</p>':'')+credits;
  } catch {
    if (request===timetableRequest) panel.textContent = 'Los horarios publicados no están disponibles en este momento. Puedes consultar los proveedores.';
  }
}

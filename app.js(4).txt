const el = id => document.getElementById(id);
const cities = {Santander:'SDR',Madrid:'MAD',Barcelona:'BCN',Bilbao:'BIO',Lisboa:'LIS',Oporto:'OPO',París:'PAR',Londres:'LON',Roma:'ROM',Milán:'MIL',Berlín:'BER',Ámsterdam:'AMS',Bruselas:'BRU',Dublín:'DUB',Funchal:'FNC',Sevilla:'SVQ',Valencia:'VLC',Málaga:'AGP',Viena:'VIE',Zúrich:'ZRH',Praga:'PRG',Atenas:'ATH',Estambul:'IST',Copenhague:'CPH',Oslo:'OSL',Estocolmo:'STO',Ginebra:'GVA',Múnich:'MUC',Alicante:'ALC',Santiago:'SCQ',Vigo:'VGO','A Coruña':'LCG',Zaragoza:'ZAZ',Granada:'GRX','Bérgamo':'BGY','Palma de Mallorca':'PMI',Ibiza:'IBZ',Tenerife:'TCI','Las Palmas de Gran Canaria':'LPA',Oviedo:'OVD',Gijón:'OVD',Avilés:'OVD','San Sebastián':'EAS','Vitoria-Gasteiz':'VIT','Burdeos':'BOD',Lyon:'LYS',Marsella:'MRS',Niza:'NCE',Toulouse:'TLS',Edimburgo:'EDI',Mánchester:'MAN',Birmingham:'BHX',Hamburgo:'HAM',Fráncfort:'FRA',Düsseldorf:'DUS',Colonia:'CGN',Eindhoven:'EIN',Luxemburgo:'LUX',Budapest:'BUD',Varsovia:'WAW',Cracovia:'KRK',Helsinki:'HEL',Riga:'RIX',Tallin:'TLL',Vilna:'VNO',Bucarest:'BUH',Sofía:'SOF',Zagreb:'ZAG',Liubliana:'LJU',Venecia:'VCE',Bolonia:'BLQ',Florencia:'FLR',Nápoles:'NAP',Turín:'TRN',Faro:'FAO','Ponta Delgada':'PDL'};
const normalize = s => s.trim().normalize('NFD').replace(/\p{Diacritic}/gu,'').toLowerCase();
const departureZones = {
  Cantabria:['Santander'],
  'País Vasco':['Bilbao','San Sebastián','Vitoria-Gasteiz'],
  Asturias:['Oviedo','Gijón','Avilés'],
  'Norte de España':['Santander','Bilbao','Oviedo','San Sebastián'],
  Galicia:['Santiago','Vigo','A Coruña'],
  Andalucía:['Sevilla','Málaga','Granada'],
  'Comunidad Valenciana':['Valencia','Alicante'],
  'Île-de-France':['París'],
  'Norte de Portugal':['Oporto'],
  'Madeira':['Funchal'],
  'Lombardía':['Milán','Bérgamo'],
  'Renania del Norte-Westfalia':['Düsseldorf','Colonia']
};
const originsFor = name => departureZones[Object.keys(departureZones).find(zone=>normalize(zone)===normalize(name))] || [name];
const escape = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dateLocal = new Date();
const today = [dateLocal.getFullYear(),String(dateLocal.getMonth()+1).padStart(2,'0'),String(dateLocal.getDate()).padStart(2,'0')].join('-');
el('date').min = today;
el('date').value = today <= '2026-12-10' ? '2026-12-10' : today;
el('onward').value = el('date').value;
el('cities').innerHTML = Object.keys(cities).map(city=>'<option value="'+city+'"></option>').join('');
el('origins').innerHTML = [...Object.keys(departureZones),...Object.keys(cities)].map(name=>'<option value="'+name+'"></option>').join('');
el('stop-cities').innerHTML = '<option value="Automática"></option>'+el('cities').innerHTML;
const autoStop = via => normalize(via)==='automatica';
const stopCandidates = ({from,to}) => ['Barcelona','Madrid','París','Lisboa','Ámsterdam']
  .filter(city=>![from,to].some(place=>normalize(place)===normalize(city) || locationCode(place)===locationCode(city))).slice(0,3);
const labels = {flight:'Avión',train:'Tren',bus:'Autobús'};
const formatDate = date => new Intl.DateTimeFormat('es-ES',{dateStyle:'long',timeZone:'UTC'}).format(new Date(date));
const money = amount => new Intl.NumberFormat('es-ES',{style:'currency',currency:'EUR'}).format(amount);
const time = minutes => Math.floor(minutes/60)+' h '+String(minutes%60).padStart(2,'0')+' min';
const link = (url,name) => '<a class="link" href="'+escape(url)+'" target="_blank" rel="noopener noreferrer">'+escape(name)+'</a>';
const google = text => 'https://www.google.com/travel/flights?q='+encodeURIComponent(text);
const locationCode = name => cities[Object.keys(cities).find(city=>normalize(city)===normalize(name))] || name;
function flight(from,to,date) {
  return google('Flights from '+locationCode(from)+' to '+(to ? locationCode(to) : 'anywhere in Europe')+' on '+date+' one way');
}
const omio = (from,to) => 'https://www.omio.es/viajes/'+[from,to].map(s=>encodeURIComponent(normalize(s).replace(/\s+/g,'-'))).join('/');
let query;
let mode = 'real';
let filters = {stops:'all',sort:'price'};
function showSearchError(message, field) {
  const error = el('search-error');
  error.textContent = message;
  error.hidden = false;
  el(field).focus();
}
function submit(reveal = false) {
  const from = el('origin').value.trim(), to = el('destination').value.trim(), date = el('date').value;
  const transport = el('transport').value;
  const wantsStop = Boolean(to) && (transport==='all' || transport==='flight') && el('stop').checked;
  const via = wantsStop ? el('via').value.trim() : '';
  const onward = el('onward').value;
  const error = el('search-error');
  error.hidden = true;
  error.textContent = '';
  if (!from) return showSearchError('Introduce una ciudad o zona de salida.', 'origin');
  if (!date || date < today) return showSearchError('Elige una fecha de salida desde hoy en adelante.', 'date');
  const departures = originsFor(from).filter(city=>!to || normalize(city)!==normalize(to));
  if (!departures.length) return showSearchError('Elige un destino distinto de la ciudad de salida.', 'destination');
  if (wantsStop && (!via || [from,to,...departures].some(city=>normalize(city)===normalize(via)))) {
    return showSearchError('Elige una ciudad de escala distinta de la salida y del destino.', 'via');
  }
  if (wantsStop && (!onward || onward<date)) {
    return showSearchError('Elige una fecha para el segundo vuelo igual o posterior a la salida.', 'onward');
  }
  query = {from,to,date,transport,via,onward,departures};
  mode = 'real';
  render();
  el('live-flights').hidden = true;
  renderTimetables(query);
  renderScheduledFlights(query);
  if (reveal) {
    renderFares(query);
    renderLiveFlights(query);
  }
  if (reveal) {
    el('heading').focus({preventScroll:true});
    el('heading').scrollIntoView({block:'start'});
  }
}
function renderProviders({from,to,date,transport,via,onward}) {
  const domestic = [from,to].every(name=>['santander','madrid','barcelona','bilbao','sevilla','valencia','malaga'].includes(normalize(name)));
  const ground = omio(from,to);
  const card = (title,details,links) => '<article class="card"><h3>'+title+'</h3><p>'+details+'</p>'+links+'</article>';
  const cards = {
    flight:card('✈ Avión','Búsqueda de ida con ciudades y fecha.',link(flight(from,to,date),'Google Flights')),
    train:card('▤ Tren','Selecciona la fecha y el filtro de tren en el proveedor.',link(ground,'Omio')+(domestic?link('https://www.renfe.com/es/es','Renfe'):'')),
    bus:card('▰ Autobús','Selecciona la fecha y el filtro de autobús en el proveedor.',link(ground,'Omio')+(domestic?link('https://www.alsa.es/','ALSA'):'')+link('https://www.flixbus.es/','FlixBus'))
  };
  const stops = via && autoStop(via) ? stopCandidates({from,to}) : via ? [via] : [];
  return '<div class="cards'+(transport==='all'?' provider-grid':'')+'">'+
    (transport==='all'?Object.values(cards).join(''):cards[transport])+'</div>'+
    stops.map(via=>'<article class="visit"><h3>Visitar '+escape(via)+' durante el trayecto</h3><p>Compara el vuelo habitual con una búsqueda multidestino y la suma de dos billetes. Cuenta traslados, equipaje y alojamiento si haces noche. Si compras por separado, revisa qué ocurre si pierdes el segundo vuelo.</p>'+
      link(google('Multi city flights '+from+' to '+via+' on '+date+', '+via+' to '+to+' on '+onward),'Consultar multidestino')+
      link(flight(from,via,date),from+' a '+via)+link(flight(via,to,onward),via+' a '+to)+'</article>').join('');
}
const suggestedRoutes = {
  santander:{flight:['Madrid','Barcelona','Londres','Roma'],train:['Madrid','Palencia','Valladolid'],bus:['Bilbao','Oviedo','Burgos','Madrid']},
  bilbao:{flight:['París','Londres','Lisboa','Ámsterdam'],train:['Madrid','Valladolid','Miranda de Ebro'],bus:['Santander','San Sebastián','Vitoria-Gasteiz','Burgos']},
  madrid:{flight:['Lisboa','París','Roma','Dublín'],train:['Barcelona','Valencia','Sevilla','Valladolid'],bus:['Salamanca','Burgos','Zaragoza','Santander']},
  barcelona:{flight:['Roma','París','Londres','Lisboa'],train:['Madrid','Girona','Valencia','Zaragoza'],bus:['Tarragona','Girona','Andorra la Vella','Zaragoza']},
  oviedo:{flight:['Madrid','Barcelona','Londres'],train:['Madrid','León','Gijón'],bus:['Santander','Bilbao','León','Gijón']},
  gijon:{flight:['Madrid','Barcelona','Londres'],train:['Oviedo','León','Madrid'],bus:['Oviedo','Santander','Bilbao']},
  'san sebastian':{flight:['Madrid','Barcelona'],train:['Madrid','Vitoria-Gasteiz','Irun'],bus:['Bilbao','Pamplona','Bayona']},
  'vitoria-gasteiz':{flight:['Sevilla','Málaga'],train:['Madrid','Burgos','San Sebastián'],bus:['Bilbao','Logroño','Pamplona']},
  lisboa:{flight:['Madrid','Barcelona','París','Funchal'],train:['Oporto','Coímbra','Faro'],bus:['Oporto','Madrid','Sevilla','Faro']},
  oporto:{flight:['Madrid','París','Londres','Funchal'],train:['Lisboa','Coímbra','Braga'],bus:['Vigo','Lisboa','Santiago','Madrid']},
  paris:{flight:['Madrid','Roma','Lisboa','Berlín'],train:['Bruselas','Londres','Lyon','Burdeos'],bus:['Bruselas','Lille','Ámsterdam','Lyon']},
  berlin:{flight:['Madrid','Lisboa','Roma','París'],train:['Hamburgo','Praga','Múnich','Varsovia'],bus:['Praga','Dresde','Hamburgo','Varsovia']},
  amsterdam:{flight:['Madrid','Lisboa','Barcelona','Roma'],train:['Bruselas','París','Róterdam','Colonia'],bus:['Bruselas','París','Düsseldorf','Utrecht']},
  roma:{flight:['Madrid','París','Londres','Atenas'],train:['Florencia','Nápoles','Milán','Bolonia'],bus:['Nápoles','Florencia','Perugia','Pescara']},
  bruselas:{flight:['Madrid','Roma','Lisboa','Viena'],train:['París','Ámsterdam','Londres','Colonia'],bus:['París','Lille','Ámsterdam','Luxemburgo']},
  aviles:{flight:['Madrid','Barcelona','Londres'],train:['Oviedo','Gijón'],bus:['Oviedo','Gijón','Santander']}
};
const sampleDestinations = {flight:['Madrid','París','Roma','Ámsterdam'],train:['París','Bruselas','Berlín','Viena'],bus:['París','Bruselas','Praga','Milán']};
function renderOpen({from,date,transport}) {
  const modes = transport==='all' ? Object.keys(labels) : [transport];
  return originsFor(from).map(city=>'<section class="open-results"><h3>Desde '+escape(city)+'</h3><div class="cards'+(modes.length>1?' provider-grid':'')+'">'+
    modes.map(type=>{
      const destinations = suggestedRoutes[normalize(city)]?.[type] || sampleDestinations[type];
      const links = destinations.filter(to=>normalize(to)!==normalize(city)).map(to=>link(type==='flight'?flight(city,to,date):omio(city,to),to)).join('');
      return '<article class="card"><h3>'+labels[type]+'</h3><p>Destinos para consultar</p>'+links+
        (type==='flight'?'<p>'+link(flight(city,'',date),'Explorar más vuelos')+'</p>':'')+'</article>';
    }).join('')+'</div></section>').join('');
}
const examples = [
  {mode:'flight',leave:'09:15',arrive:'10:25',minutes:70,price:64,stops:0},
  {mode:'train',leave:'10:05',arrive:'14:10',minutes:245,price:38,stops:0},
  {mode:'bus',leave:'08:30',arrive:'13:55',minutes:325,price:24,stops:0},
  {mode:'train',leave:'12:00',arrive:'17:05',minutes:305,price:33,stops:1,via:'Palencia'},
  {mode:'flight',leave:'07:10',arrive:'18:40',minutes:690,price:51,stops:1,via:'Barcelona',layover:520}
];
function renderDemo() {
  const sample = query && normalize(query.from)==='santander' && normalize(query.to)==='madrid' && query.date==='2026-12-10';
  if (!sample) return '<div class="card">La demostración usa la ruta Santander a Madrid del 10 de diciembre de 2026. Puedes consultar tu ruta en Proveedores.</div>';
  const list = examples.filter(item => (query.transport==='all'||item.mode===query.transport) &&
    (filters.stops==='all'||item.stops===Number(filters.stops))).sort((a,b)=>a[filters.sort]-b[filters.sort]);
  const select = (key,title,options) => '<label>'+title+'<select data-filter="'+key+'">'+options.map(([value,name])=>'<option value="'+value+'" '+(filters[key]===value?'selected':'')+'>'+name+'</option>').join('')+'</select></label>';
  const cards = list.map(item=>'<article class="card"><div class="card-head"><strong>'+labels[item.mode]+' · '+(item.stops?'1 '+(item.mode==='flight'?'escala':'transbordo')+' en '+item.via:'Directo')+'</strong><span class="price">'+money(item.price)+'</span></div><p>'+item.leave+' – '+item.arrive+' · '+time(item.minutes)+'</p></article>').join('');
  const visit = query.via && (normalize(query.via)==='barcelona'||autoStop(query.via)) && query.onward===query.date;
  return '<div class="filters">'+select('stops','Trayecto',[['all','Cualquiera'],['0','Directo'],['1','Con escala o transbordo']])+
    select('sort','Ordenar por',[['price','Menor precio'],['minutes','Menor duración']])+'</div><div class="cards">'+(cards||'<p>No hay ejemplos con estos filtros.</p>')+'</div>'+
    (visit?'<article class="visit"><h3>Escala para visitar Barcelona</h3><p>8 h 40 min entre vuelos. Con un margen ilustrativo de 3 h para desplazamientos y controles, quedarían 5 h 40 min de visita.</p><p>51 € de vuelos + 8 € de traslados = 59 € por persona. Ahorras 5 € frente al vuelo directo de ejemplo (64 €). El autobús directo cuesta 24 €.</p></article>':
    query.via?'<p>Hay un ejemplo de visita con escala en Barcelona y segundo vuelo el mismo día.</p>':'');
}
function render() {
  el('demo').hidden = !query.to || normalize(query.from)!=='santander' || normalize(query.to)!=='madrid' || query.date!=='2026-12-10';
  if (!query.to) mode = 'real';
  el('real').setAttribute('aria-pressed',mode==='real');
  el('demo').setAttribute('aria-pressed',mode==='demo');
  el('heading').textContent = query.to ? query.from+' a '+query.to : 'Destinos desde '+query.from;
  el('status').textContent = formatDate(query.date)+' · '+(labels[query.transport] || 'Todos los transportes')+' · '+(mode==='real'?'Consulta horarios, disponibilidad y precios en los proveedores.':'Horarios y precios ficticios para probar el comparador.');
  if (!query.to) {
    el('status').textContent = formatDate(query.date)+' · Destinos sugeridos. Confirma la disponibilidad y el precio en el proveedor. Para tren o autobús, selecciona allí el transporte y la fecha.';
    el('content').innerHTML = renderOpen(query);
    return;
  }
  if (mode==='demo') {
    el('content').innerHTML = renderDemo();
    return;
  }
  el('content').innerHTML = query.departures.map(city=>{
    const cards = renderProviders({...query,from:city});
    return city===query.from ? cards : '<section class="open-results"><h3>Desde '+escape(city)+'</h3>'+cards+'</section>';
  }).join('');
}
el('search').addEventListener('submit',e=>{e.preventDefault();submit(true);});
el('swap').onclick = () => { [el('origin').value,el('destination').value] = [el('destination').value,el('origin').value]; };
function syncStopFields() {
  const hasDestination = Boolean(el('destination').value.trim());
  el('swap').disabled = !hasDestination;
  const allowsStop = hasDestination && ['all','flight'].includes(el('transport').value);
  el('stop').closest('.stop').hidden = !allowsStop;
  const showFields = allowsStop && el('stop').checked;
  el('stop-fields').hidden = !showFields;
  el('via').required = el('onward').required = showFields;
}
el('stop').onchange = syncStopFields;
el('transport').onchange = syncStopFields;
el('destination').oninput = syncStopFields;
el('explore').onclick = () => {
  el('destination').value = '';
  syncStopFields();
  submit(true);
};
syncStopFields();
el('date').onchange = () => {el('onward').min=el('date').value;if(el('onward').value<el('date').value)el('onward').value=el('date').value;};
el('date').onchange();
el('real').onclick = () => {mode='real';render();};
el('demo').onclick = () => {mode='demo';render();};
el('content').onchange = e => {
  if(e.target.dataset.filter){filters[e.target.dataset.filter]=e.target.value;render();el('content').querySelector('[data-filter="'+e.target.dataset.filter+'"]').focus();}
};
submit();

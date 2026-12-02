let scheduledFlightRequest = 0;
async function renderScheduledFlights(search) {
  const request = ++scheduledFlightRequest;
  const panel = el('scheduled-flights');
  panel.hidden = !['all','flight'].includes(search.transport);
  if (panel.hidden) return;
  panel.textContent = 'Cargando horarios de vuelos directos…';
  try {
    const response = await fetch(new URL('horarios/vuelos.json', document.baseURI));
    if (!response.ok) throw new Error('Horarios de vuelos no publicados');
    const data = await response.json();
    if (request!==scheduledFlightRequest) return;
    const matches = data.routes.filter(route=>search.departures.some(city=>normalize(city)===normalize(route.origin)) &&
      (!search.to || normalize(search.to)===normalize(route.destination)));
    const dates = matches.filter(route=>Object.hasOwn(route.days,search.date));
    const cards = dates.flatMap(route=>route.days[search.date].flights.map(flight=>({route,flight})))
      .sort((a,b)=>a.flight.departure.localeCompare(b.flight.departure));
    const message = cards.length ? 'Horarios guardados de vuelos directos. Confirma la disponibilidad y el precio antes de comprar.'
      : dates.length ? 'La fuente no devolvió vuelos directos para esta fecha.'
      : !data.configured ? 'La importación de vuelos se activa con APISH_KEY en GitHub Actions.'
      : matches.length ? 'Esta fecha aún no se ha importado para la ruta.'
      : 'Esta ruta todavía no está guardada.';
    const live = search.to && window.VIA_EUROPA.apiBase && !cards.length
      ? ' La consulta de la ruta sigue disponible en Horarios y precios del proveedor.' : '';
    panel.innerHTML = '<h3>Horarios de avión</h3><p>'+escape(message+live)+'</p>'+
      '<div class="cards">'+cards.map(({route,flight:row})=>{
        const arrival = row.arrival.startsWith(search.date) ? row.arrival.slice(11,16) : row.arrival.slice(0,16).replace('T',' ');
        return '<article class="card"><strong>'+escape([row.carrier,row.number,'Directo'].filter(Boolean).join(' · '))+'</strong><p>'+
          escape(row.departure.slice(11,16)+' '+row.origin+' → '+arrival+' '+row.destination)+
          '</p><p>'+escape(time(row.duration))+'</p>'+link(flight(route.origin,route.destination,search.date),'Consultar vuelo y precio')+'</article>';
      }).join('')+'</div>';
  } catch {
    if (request===scheduledFlightRequest) panel.textContent = 'El calendario de vuelos aún no está publicado. Puedes consultar los enlaces de avión.';
  }
}

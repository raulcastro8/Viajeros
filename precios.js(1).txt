let faresController;
const farePrice = (amount,currency) => new Intl.NumberFormat('es-ES',{style:'currency',currency}).format(amount);
const fareClock = value => String(value).slice(0,16).replace('T',' ');
const fareStamp = value => {
  const date = new Date(value);
  return value && Number.isFinite(date.getTime()) ? new Intl.DateTimeFormat('es-ES',{dateStyle:'short',timeStyle:'short'}).format(date) : '';
};
async function fareApi(path, params, signal) {
  const base = window.VIA_EUROPA.apiBase.replace(/\/$/,'');
  const response = await fetch(base+'/api/fares'+path+'?'+new URLSearchParams(params),{signal});
  return response.json();
}
async function renderFares(search) {
  faresController?.abort();
  const panel = el('fares');
  panel.hidden = !search.to;
  if (panel.hidden) return;
  if (!window.VIA_EUROPA.apiBase) {
    panel.textContent = 'Para mostrar tarifas aquí, conecta el servidor de Viajeros. Puedes consultar los proveedores desde sus enlaces.';
    return;
  }
  const controller = new AbortController();
  faresController = controller;
  panel.innerHTML = '<h3>Horarios y precios del proveedor</h3><p>Consultando trayectos de ida para un adulto…</p>';
  const content = document.createElement('div');
  panel.append(content);
  const message = panel.querySelector('p');
  let returned = 0;
  try {
    for (const from of search.departures) {
      const result = await fareApi('',{from,to:search.to,date:search.date,mode:search.transport},controller.signal);
      if (controller.signal.aborted) return;
      const fallback = omio(from,search.to);
      const booking = result.bookingUrl || fallback;
      const section = document.createElement('section');
      section.className = 'open-results';
      const checkout = url => link(url,'Ver resultados en Omio');
      section.innerHTML = '<h4>'+escape(from+' a '+search.to)+'</h4>';
      content.append(section);
      if (result.error || !result.offers?.length) {
        section.innerHTML += '<p>'+escape(result.error || 'El proveedor no ha devuelto trayectos para esta búsqueda. Consulta también los horarios guardados y los enlaces.')+'</p>'+checkout(booking);
        if (!result.offers && search.departures.length===1) break;
        continue;
      }
      returned += result.offers.length;
      const stamp = fareStamp(result.checkedAt);
      if (stamp) section.innerHTML += '<p>Consulta del proveedor: '+escape(stamp)+'</p>';
      for (const mode of [...new Set(result.offers.map(offer=>offer.mode))]) {
        const heading = document.createElement('h4');
        heading.textContent = labels[mode];
        section.append(heading);
        for (const offer of result.offers.filter(item=>item.mode===mode)) {
          const card = document.createElement('article');
          card.className = 'card fare-card';
          const price = offer.amount===null ? 'Precio por confirmar' : farePrice(offer.amount,offer.currency);
          const stops = offer.stops===0 ? 'Directo' : Number.isInteger(offer.stops) ? offer.stops+' cambio(s)' : '';
          const duration = Number.isFinite(offer.duration) && offer.duration>=0 ? time(offer.duration) : '';
          card.innerHTML = '<div class="card-head"><strong>'+escape(offer.operator)+'</strong><span class="price">'+escape(price)+'</span></div>'+
            '<p>'+escape([fareClock(offer.departure),offer.origin].filter(Boolean).join(' ')+' → '+[fareClock(offer.arrival),offer.destination].filter(Boolean).join(' '))+'</p>'+
            '<p>'+escape([duration,stops,offer.split?'Billetes separados':''].filter(Boolean).join(' · '))+'</p>'+
            (offer.id?'<button type="button">Volver a consultar precio</button>':'')+checkout(booking)+'<p class="fare-check" aria-live="polite"></p>';
          section.append(card);
          const button=card.querySelector('button');
          if (!button) continue;
          const status=card.querySelector('.fare-check');
          button.onclick=async ()=>{
            button.disabled=true;
            status.textContent='Comprobando la tarifa más reciente…';
            try {
              const current=await fareApi('/recheck',{id:offer.id},controller.signal);
              if (controller.signal.aborted) return;
              if (current.error) {
                status.textContent=current.error;
              } else {
                const updated=farePrice(current.amount,current.currency);
                card.querySelector('.price').textContent=updated;
                status.textContent='Última consulta: '+updated+(fareStamp(current.checkedAt)?' · '+fareStamp(current.checkedAt):'');
              }
              if (current.bookingUrl) card.querySelector('a').href=current.bookingUrl;
            } catch {
              if (!controller.signal.aborted) status.textContent='La comprobación no ha respondido. Revisa el proveedor.';
            } finally {button.disabled=false;}
          };
        }
      }
    }
    if (!controller.signal.aborted) message.textContent=returned
      ? 'Resultados de ida para un adulto. Los horarios se muestran en hora local. El precio definitivo se confirma al comprar.'
      : 'Consulta los enlaces de cada ruta para comprobar otras opciones.';
  } catch {
    if (!controller.signal.aborted) message.textContent='El servidor de precios no responde. Puedes seguir consultando los horarios y enlaces.';
  }
}

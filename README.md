# Vía Europa

Buscador personal de viajes por España y Europa. Permite buscar por ciudad o zona y fecha, con destino concreto o abierto, y filtrar entre avión, tren y autobús.

## Publicar en GitHub Pages

1. Crea un repositorio en GitHub, por ejemplo `via-europa`.
2. Sube el contenido de este proyecto a la raíz del repositorio.
3. En **Settings → Pages → Source**, elige **GitHub Actions**. En **Actions**, ejecuta el flujo **Publicar Viajeros y actualizar horarios** si no se inicia al subir el código.
4. Abre la dirección que indique GitHub Pages. Sigue las condiciones de visibilidad del repositorio y de Pages para tu plan.

GitHub Actions descarga los ficheros GTFS, prepara los horarios y publica la web. El flujo se vuelve a ejecutar a diario. Si mantienes la publicación desde la rama, usa **main / (root)** y sube también la carpeta `horarios/` incluida, que contiene una muestra fechada. En ese modo debes regenerar los datos para ampliarlos o actualizarlos con `python3 scripts/horarios.py` y volver a subirlos.

La página muestra horarios programados de trayectos directos de Renfe (alta velocidad, larga y media distancia), FlixBus y FlixTrain para búsquedas con origen, destino y fecha. No incluyen ocupación, precios, retrasos ni otros operadores. Los horarios de vuelos y su precio se muestran al configurar Duffel. Los enlaces a proveedores se mantienen para consultar disponibilidad, precios terrestres y conexiones.

GitHub Pages sirve la versión estática sin instalar dependencias. Los vuelos se enlazan a Google Flights. Para tren y autobús, los enlaces llevan a Omio y, cuando proceda, Renfe, ALSA o FlixBus. Selecciona de nuevo la fecha y el medio en el proveedor terrestre. Con destino abierto, el catálogo propone ciudades para consultar. Las sugerencias no acreditan que haya servicio en esa fecha ni que sea directo.

## Consultar vuelos dentro de la app

Requiere Node.js 20 o posterior y una cuenta de Duffel. Ejecuta `node server.mjs` y abre http://localhost:8080. Configura la variable de entorno `DUFFEL_ACCESS_TOKEN` en la máquina o en el alojamiento del servidor antes de arrancarlo. Usa una clave de prueba para validar la conexión y una autorizada para producción para obtener ofertas reales. Las ofertas de prueba se identifican en pantalla.

El servidor también aloja la interfaz. Si quieres usar GitHub Pages como interfaz, despliega el servidor por separado en un alojamiento HTTPS, establece `PAGES_ORIGIN` con el origen exacto de Pages (sin ruta ni barra final) y escribe la URL HTTPS del servidor en `apiBase` dentro de `config.js`. Deja la clave exclusivamente en el servidor. Si publicas ese servidor, configura autenticación o límites por cliente en el alojamiento para controlar el consumo de la API. El código aplica un límite de cuatro consultas concurrentes y caché de un minuto. CORS controla la lectura desde el navegador y no autentica el acceso a la API.

## Escalas y cobertura

- Para visitar una ciudad durante el trayecto, elige una escala o deja **Automática**. Se prueban hasta tres ciudades candidatas por salida, además de la ruta habitual, en la fecha del segundo vuelo que indiques.
- Con Duffel activo, la app muestra el precio total por un adulto, los segmentos, las horas locales y las escalas. Las propuestas de visita requieren seis horas o más entre los vuelos en el mismo aeropuerto. Ese intervalo incluye desplazamientos y controles. Comprueba los requisitos de entrada y el precio final con equipaje, traslados o alojamiento. Compara importes de la misma moneda.
- El catálogo inicial reúne ciudades españolas y europeas. Puedes introducir otras ciudades para buscar en proveedores externos y códigos IATA para vuelos integrados. Para ampliar zonas o sugerencias, edita `departureZones` y `suggestedRoutes` en `app.js`.
- El inventario depende de los proveedores. La versión actual muestra horarios terrestres programados. Las tarifas se consultan en los proveedores.

[Documentación de GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [API de vuelos de Duffel](https://duffel.com/docs/api/v2/offer-requests)

## Activar la consulta de precios de tren, autobús y avión

GitHub Pages sirve la interfaz. El servidor Node hace las consultas a la API de búsqueda de API.SH, un proveedor externo de resultados de Omio. La consulta requiere una clave propia y está sujeta al consumo de créditos del proveedor.

1. Descomprime el ZIP y sube su contenido a la raíz del repositorio `raulcastro8/Viajeros`. Conserva las carpetas `.github`, `scripts` y `horarios`. Los nombres de los JavaScript terminan en `.js`.
2. Consigue una clave en [API.SH](https://app.api.sh/signup) y guárdala como variable de entorno `APISH_KEY` del servidor.
3. En un alojamiento Node.js, por ejemplo [Render](https://render.com/docs/deploy-node-express-app), crea un Web Service conectado al repositorio. Usa Node.js 20 o posterior, deja la raíz del proyecto por defecto, pon `node --check server.mjs` como comando de compilación y `node server.mjs` como comando de arranque. Configura `APISH_KEY` y `PAGES_ORIGIN=https://raulcastro8.github.io` en Environment. Limita el gasto de la clave en API.SH y protege o limita el acceso a la API antes de compartir el servidor públicamente.
4. Si mantienes la interfaz en GitHub Pages, edita `config.js` y pon la URL HTTPS del servicio Node, sin ruta. Por ejemplo, `window.VIA_EUROPA = {apiBase: 'https://TU-SERVICIO.onrender.com'};`. También puedes abrir la URL del servidor directamente: en esa dirección la app se configura sola para usar el mismo servidor. Nunca publiques la clave en `config.js`.
5. Busca una ruta con origen, destino y fecha. El bloque **Precios disponibles** muestra hasta 20 ofertas por medio, con precio de ida para un adulto, operador, horarios y número de cambios. El botón **Volver a consultar precio** solicita datos actuales y comprueba si el mismo itinerario sigue disponible. El botón **Ver resultados en Omio** abre la búsqueda que devolvió el proveedor o, si no hay enlace válido, la página de la ruta.

La consulta muestra una tarifa disponible en el momento de la búsqueda. La compra se confirma en el proveedor y el importe puede cambiar. La búsqueda con destino abierto sigue mostrando sugerencias. Para los vuelos multidestino con visita intermedia, la integración opcional de Duffel se configura por separado.

[Documentación de la API de búsqueda](https://api.sh/docs/omio-search).

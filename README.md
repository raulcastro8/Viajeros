# Vía Europa

Buscador personal de viajes por España y Europa. Permite buscar por ciudad o zona y fecha, con destino concreto o abierto, y filtrar entre avión, tren y autobús.

## Publicar en GitHub Pages

1. Crea un repositorio en GitHub, por ejemplo `via-europa`.
2. Sube el contenido de este proyecto, dejando `docs/` en la raíz.
3. En **Settings → Pages**, elige **Deploy from a branch**, la rama **main** y la carpeta **/docs**.
4. Abre la dirección que indique GitHub Pages. Sigue las condiciones de visibilidad del repositorio y de Pages para tu plan.

GitHub Pages sirve la versión estática sin instalar dependencias. Los vuelos se enlazan a Google Flights. Para tren y autobús, los enlaces llevan a Omio y, cuando proceda, Renfe, ALSA o FlixBus. Selecciona de nuevo la fecha y el medio en el proveedor terrestre. Con destino abierto, el catálogo propone ciudades para consultar. Las sugerencias no acreditan que haya servicio en esa fecha ni que sea directo.

## Consultar vuelos dentro de la app

Requiere Node.js 20 o posterior y una cuenta de Duffel. Ejecuta `node server.mjs` y abre http://localhost:8080. Configura la variable de entorno `DUFFEL_ACCESS_TOKEN` en la máquina o en el alojamiento del servidor antes de arrancarlo. Usa una clave de prueba para validar la conexión y una autorizada para producción para obtener ofertas reales. Las ofertas de prueba se identifican en pantalla.

El servidor también aloja la interfaz. Si quieres usar GitHub Pages como interfaz, despliega el servidor por separado en un alojamiento HTTPS, establece `PAGES_ORIGIN` con el origen exacto de Pages (sin ruta ni barra final) y escribe la URL HTTPS del servidor en `apiBase` dentro de `docs/config.js`. Deja la clave exclusivamente en el servidor. Si publicas ese servidor, configura autenticación o límites por cliente en el alojamiento para controlar el consumo de la API. El código aplica un límite de cuatro consultas concurrentes y caché de un minuto. CORS controla la lectura desde el navegador y no autentica el acceso a la API.

## Escalas y cobertura

- Para visitar una ciudad durante el trayecto, elige una escala o deja **Automática**. Se prueban hasta tres ciudades candidatas por salida, además de la ruta habitual, en la fecha del segundo vuelo que indiques.
- Con Duffel activo, la app muestra el precio total por un adulto, los segmentos, las horas locales y las escalas. Las propuestas de visita requieren seis horas o más entre los vuelos en el mismo aeropuerto. Ese intervalo incluye desplazamientos y controles. Comprueba los requisitos de entrada y el precio final con equipaje, traslados o alojamiento. Compara importes de la misma moneda.
- El catálogo inicial reúne ciudades españolas y europeas. Puedes introducir otras ciudades para buscar en proveedores externos y códigos IATA para vuelos integrados. Para ampliar zonas o sugerencias, edita `departureZones` y `suggestedRoutes` en `docs/app.js`.
- El inventario depende de los proveedores. La versión actual no integra horarios ni precios de tren o autobús en tiempo real y no incluye reservas.

[Documentación de GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [API de vuelos de Duffel](https://duffel.com/docs/api/v2/offer-requests)

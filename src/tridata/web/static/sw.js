// Service worker (unit 006, R7): the app opens with the PC off. Plain script, no build step.
// It only keeps the «shell» (the pages, their JS and CSS, the icon) and always asks the network first, so with
// the PC on the newest version arrives; the cache is only the fallback. Data (/api/*) never come
// from a cache and nothing that is not a GET is touched. Served from the root (/sw.js) so its
// scope is the whole app.

// change it when the list below changes (v11: unit 032, the chat; v12: unit 035, the sections of the day; v13:
// unit 040, plan.js; v14: unit 080, the app without the paid AI: the queue, the dictation, the cards and the chat
// are gone, and the new version makes the phone let go of the old cache and its pages; v15: unit 082, suplementacion.js)
// unit 120 keeps v19: tests/test_recetas_comodas.py (unit 118) pins it; the list below changed, so the phone installs
// this worker again and `addAll` puts the letters in that same cache (nothing left the list: nothing to purge)
const VERSION = "tridata-cascaron-v19";  // unit 118: the illustrated icon, under new names
const CASCARON = [
  "/", "/static/app.js", "/static/estilos.css",
  // unit 010: the Peso tab, the settings page and the home-screen icon
  "/static/peso.js", "/ajustes", "/static/ajustes.js", "/static/manifest.json",
  // unit 118: the illustrated icon, with new names so no cache keeps the photo of the 084
  "/static/icono-app-32.png", "/static/icono-app-180.png", "/static/icono-app-192.png", "/static/icono-app-512.png",
  "/static/icono-app-maskable-512.png",
  // unit 011: the Recetas tab
  "/static/recetas.js",
  // unit 017: the Balance tab and the weight-and-deficit chart
  "/static/balance.js", "/static/grafica.js",
  // unit 019: the search box of saved recipes and ingredients
  "/static/buscador.js",
  // unit 027: the styles of the Balance tab (the Peso tab is inside it; peso.js draws its weight of today)
  "/static/balance.css",
  // unit 030: the cards of Hoy
  "/static/hoy.js",
  // unit 031: the Fitness tab
  "/static/fitness.js",
  // unit 040: Fitness › Plan
  "/static/plan.js",
  // unit 082: the block «Suplementación» of Nutrición › Día
  "/static/suplementacion.js",
  // unit 120: the letters, Barlow Condensed (figures) and Inter (text), so the app opens with them without network
  "/static/fuentes/barlow-condensed-latin-600-normal.woff2", "/static/fuentes/barlow-condensed-latin-700-normal.woff2",
  "/static/fuentes/inter-latin-400-normal.woff2", "/static/fuentes/inter-latin-500-normal.woff2",
  "/static/fuentes/inter-latin-600-normal.woff2",
];
const ESPERA_RED_MS = 4000; // a PC that is off over Tailscale may hang instead of failing

self.addEventListener("install", (evento) => {
  evento.waitUntil(caches.open(VERSION).then((cache) => cache.addAll(CASCARON)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(caches.keys()
    .then((nombres) => Promise.all(nombres.filter((n) => n !== VERSION).map((n) => caches.delete(n))))
    .then(() => self.clients.claim()));
});

function conEspera(promesa, ms) {
  return new Promise((resolver, fallar) => {
    const reloj = setTimeout(() => fallar(new Error("sin respuesta")), ms);
    promesa.then((r) => { clearTimeout(reloj); resolver(r); }, (e) => { clearTimeout(reloj); fallar(e); });
  });
}

async function redPrimero(peticion, ruta) {
  const cache = await caches.open(VERSION);
  try {
    const respuesta = await conEspera(fetch(peticion), ESPERA_RED_MS);
    if (respuesta.ok) await cache.put(ruta, respuesta.clone());
    return respuesta;
  } catch (error) {
    const guardada = await cache.match(ruta);
    if (guardada) return guardada;
    throw error;
  }
}

self.addEventListener("fetch", (evento) => {
  const peticion = evento.request;
  if (peticion.method !== "GET") return;
  const url = new URL(peticion.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return; // data always from the PC, never from a cache
  if (!CASCARON.includes(url.pathname)) return;
  evento.respondWith(redPrimero(peticion, url.pathname));
});

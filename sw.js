/* Al Día — service worker: permite abrir la app sin conexión.
   Estrategia "red primero" para todo: siempre intenta traer lo más nuevo
   (noticias y versión de la app); si no hay red o tarda más de 4 s,
   usa la última copia guardada. Subir VERSION cuando cambien estos archivos. */

const VERSION = "aldia-v8";
const ESPERA_MAXIMA_MS = 4000;
const ARCHIVOS_APP = [
  "./",
  "index.html",
  "styles.css",
  "app.js",
  "manifest.json",
  "icons/icono-192.png",
  "icons/icono-512.png",
  "data/noticias.json",
];

self.addEventListener("install", (evento) => {
  // cache: "reload" salta la caché del navegador (GitHub Pages guarda 10 min):
  // así la versión nueva nunca se instala con archivos viejos.
  const pedidos = ARCHIVOS_APP.map((url) => new Request(url, { cache: "reload" }));
  evento.waitUntil(caches.open(VERSION).then((cache) => cache.addAll(pedidos)));
  self.skipWaiting(); // la versión nueva toma el control sin esperar
});

self.addEventListener("activate", (evento) => {
  // Borra copias de versiones anteriores
  evento.waitUntil(
    caches.keys()
      .then((nombres) => Promise.all(nombres.filter((n) => n !== VERSION).map((n) => caches.delete(n))))
      .then(() => self.clients.claim())
  );
});

/** Trae de la red con tiempo máximo; si responde bien, actualiza la copia guardada. */
async function redPrimero(pedido) {
  const cache = await caches.open(VERSION);
  try {
    const respuesta = await Promise.race([
      // Pide por URL (una navegación no acepta opciones) y pregunta al servidor si hay algo nuevo.
      fetch(pedido.url, { cache: "no-cache" }),
      new Promise((_, rechazar) => setTimeout(() => rechazar(new Error("sin respuesta")), ESPERA_MAXIMA_MS)),
    ]);
    if (respuesta.ok) cache.put(pedido, respuesta.clone());
    return respuesta;
  } catch (error) {
    const guardada = await cache.match(pedido, { ignoreSearch: true });
    if (guardada) return guardada;
    // Navegación sin copia exacta: se entrega la portada guardada
    if (pedido.mode === "navigate") return cache.match("./");
    throw error;
  }
}

self.addEventListener("fetch", (evento) => {
  const pedido = evento.request;
  // Solo archivos propios (los enlaces a los medios no pasan por aquí)
  if (pedido.method !== "GET" || new URL(pedido.url).origin !== self.location.origin) return;
  evento.respondWith(redPrimero(pedido));
});

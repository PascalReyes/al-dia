/* Al Día — app.
   Lee data/noticias.json (el único contrato con el backend) y muestra 3 pantallas:
   Hoy (#/), Categoría (#/categoria/<nombre>) y Estás al día (#/listo).
   Las noticias leídas se guardan solo en este teléfono (localStorage). */

"use strict";

const URL_DATOS = "data/noticias.json";
const SCHEMA_MAXIMA = 2;          // la versión 2 agregará "resumen" (Fase 2.5)
const CLAVE_LEIDAS = "aldia.leidas";
const HORAS_RECORDAR_LEIDAS = 48;
const ZONA = "America/Santiago";
const MAX_POR_CATEGORIA = 5;

// Color e ícono fijos por categoría (el color vive en styles.css: .cat-<clave>)
const CATEGORIAS = {
  chile: { nombre: "Chile", icono: "🏔️" },
  mundo: { nombre: "Mundo", icono: "🌎" },
  economia: { nombre: "Economía", icono: "📈" },
  tecnologia: { nombre: "Tecnología", icono: "💻" },
};

let datos = null;      // contenido de noticias.json
let leidas = {};       // { id: fecha en milisegundos }

// ---------- Utilidades ----------

/** Evita que texto de las noticias se interprete como HTML. */
function escapar(texto) {
  return String(texto ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

/** Solo enlaces web normales (nunca "javascript:"). */
function enlaceSeguro(url) {
  return /^https?:\/\//i.test(url) ? url : "#";
}

function haceCuanto(fechaIso, ahora = new Date()) {
  const minutos = Math.max(0, Math.round((ahora - new Date(fechaIso)) / 60000));
  if (minutos < 1) return "recién";
  if (minutos < 60) return `hace ${minutos} min`;
  const horas = Math.round(minutos / 60);
  return horas < 24 ? `hace ${horas} h` : `hace ${Math.round(horas / 24)} d`;
}

function horaChile(fecha) {
  return new Intl.DateTimeFormat("es-CL", {
    timeZone: ZONA, hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(fecha);
}

function fechaLarga(fecha) {
  const texto = new Intl.DateTimeFormat("es-CL", {
    timeZone: ZONA, weekday: "long", day: "numeric", month: "long",
  }).format(fecha);
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

/** Próxima actualización según el horario del workflow: :07, de 08 a 00 (hora de Chile). */
function proximaActualizacion(ahora = new Date()) {
  const [h, m] = horaChile(ahora).split(":").map(Number);
  if (h === 0 && m < 7) return "00:07";
  if (h < 8) return "08:07";
  if (m < 7) return `${String(h).padStart(2, "0")}:07`;
  return h === 23 ? "00:07" : `${String(h + 1).padStart(2, "0")}:07`;
}

// ---------- Leídas (solo en este teléfono) ----------

function cargarLeidas() {
  try {
    const guardadas = JSON.parse(localStorage.getItem(CLAVE_LEIDAS)) || {};
    const limite = Date.now() - HORAS_RECORDAR_LEIDAS * 3600 * 1000;
    // Olvida lo leído hace más de 48 horas para que el archivo no crezca.
    leidas = Object.fromEntries(Object.entries(guardadas).filter(([, t]) => t > limite));
  } catch {
    leidas = {};
  }
}

function marcarLeida(id) {
  if (leidas[id]) return;
  leidas[id] = Date.now();
  try { localStorage.setItem(CLAVE_LEIDAS, JSON.stringify(leidas)); } catch { /* sin espacio: se ignora */ }
}

// ---------- Datos ----------

async function cargarNoticias() {
  const respuesta = await fetch(URL_DATOS, { cache: "no-cache" });
  if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
  return respuesta.json();
}

function destacadas() {
  return datos.noticias.filter((n) => n.destacada).sort((a, b) => b.puntaje - a.puntaje);
}

function deCategoria(clave) {
  return datos.noticias
    .filter((n) => n.categoria === clave)
    .sort((a, b) => b.puntaje - a.puntaje)
    .slice(0, MAX_POR_CATEGORIA);
}

// ---------- Piezas de HTML ----------

function htmlCabecera() {
  const lista = destacadas();
  const leidasHoy = lista.filter((n) => leidas[n.id]).length;
  const porcentaje = lista.length ? Math.round((leidasHoy / lista.length) * 100) : 0;
  return `
    <div class="cabecera-interior">
      <h1>Al Día</h1>
      <p class="datos">${escapar(fechaLarga(new Date()))} · actualizado ${escapar(haceCuanto(datos.actualizado))}</p>
      <p class="datos">Lectura de hoy: ~${Number(datos.minutos_lectura) || 1} min</p>
      <div class="progreso" role="progressbar" aria-valuemin="0" aria-valuemax="${lista.length}"
           aria-valuenow="${leidasHoy}" aria-label="Noticias leídas">
        <div class="progreso-barra"><div class="progreso-relleno" style="width:${porcentaje}%"></div></div>
        <span>${leidasHoy} de ${lista.length} leídas</span>
      </div>
    </div>`;
}

function htmlTarjeta(noticia, esPrincipal = false) {
  const categoria = CATEGORIAS[noticia.categoria] || { nombre: noticia.categoria, icono: "📰" };
  const medios = 1 + (noticia.otras_fuentes?.length || 0);
  const texto = noticia.resumen || noticia.bajada; // resumen de Claude si existe; si no, bajada del medio
  const leida = Boolean(leidas[noticia.id]);
  const clases = ["tarjeta", `cat-${escapar(noticia.categoria)}`, esPrincipal && "principal", leida && "leida"]
    .filter(Boolean).join(" ");
  return `
    <li>
      <a class="${clases}" href="${escapar(enlaceSeguro(noticia.url))}" target="_blank" rel="noopener"
         data-id="${escapar(noticia.id)}">
        <span class="etiqueta">${categoria.icono} ${escapar(categoria.nombre)}</span>
        <h2>${escapar(noticia.titulo)}</h2>
        ${texto ? `<p>${escapar(texto)}</p>` : ""}
        <p class="meta">
          ${escapar(noticia.fuente)} · ${escapar(haceCuanto(noticia.publicado))}${medios > 1 ? ` · en ${medios} medios` : ""}
          ${leida ? ' · <span class="marca-leida">✓ Leída</span>' : ""}
        </p>
      </a>
    </li>`;
}

function htmlBotonesCategoria() {
  return Object.entries(CATEGORIAS).map(([clave, c]) => `
    <a class="boton categoria cat-${clave}" href="#/categoria/${clave}">${c.icono} ${c.nombre}</a>`).join("");
}

// ---------- Pantallas ----------

function pantallaHoy() {
  const lista = destacadas();
  return `
    <ol class="lista">${lista.map((n, i) => htmlTarjeta(n, i === 0)).join("")}</ol>
    <h2 class="seccion-titulo">Por categoría</h2>
    <nav class="categorias" aria-label="Categorías">${htmlBotonesCategoria()}</nav>
    <a class="boton principal" href="#/listo">Terminé ✓</a>`;
}

function pantallaCategoria(clave) {
  const categoria = CATEGORIAS[clave];
  if (!categoria) return pantallaHoy();
  const lista = deCategoria(clave);
  return `
    <a class="boton volver" href="#/">← Volver a Hoy</a>
    <h2 class="seccion-titulo cat-${clave}">${categoria.icono} ${categoria.nombre}</h2>
    ${lista.length
      ? `<ol class="lista">${lista.map((n) => htmlTarjeta(n)).join("")}</ol>`
      : '<p class="aviso">No hay noticias de esta categoría por ahora.</p>'}
    <a class="boton principal" href="#/listo">Terminé ✓</a>`;
}

function pantallaListo() {
  const leidasHoy = datos.noticias.filter((n) => leidas[n.id]).length;
  const fallidas = datos.fuentes_fallidas || [];
  return `
    <section class="listo">
      <p class="check" aria-hidden="true">✓</p>
      <h2>Estás al día</h2>
      <p>Leíste ${leidasHoy} ${leidasHoy === 1 ? "noticia" : "noticias"}.</p>
      <p>Noticias actualizadas a las ${horaChile(new Date(datos.actualizado))}.</p>
      <p>Próxima actualización cerca de las ${proximaActualizacion()}.</p>
      <a class="boton principal" href="#/">Volver a la portada</a>
      ${fallidas.length ? `<p class="nota">Fuentes con problemas: ${fallidas.map(escapar).join(", ")}</p>` : ""}
    </section>`;
}

function pantallaError() {
  return `
    <p class="aviso">No se pudieron cargar las noticias.<br>Revisa tu conexión e inténtalo otra vez.</p>
    <button class="boton principal" type="button" id="reintentar">Reintentar</button>`;
}

// ---------- Navegación ----------

function mostrar() {
  const cabecera = document.getElementById("cabecera");
  const contenido = document.getElementById("contenido");
  if (!datos) {
    cabecera.innerHTML = '<div class="cabecera-interior"><h1>Al Día</h1></div>';
    contenido.innerHTML = pantallaError();
    return;
  }
  const ruta = location.hash.replace(/^#\/?/, "");
  cabecera.innerHTML = htmlCabecera();
  if (ruta === "listo") contenido.innerHTML = pantallaListo();
  else if (ruta.startsWith("categoria/")) contenido.innerHTML = pantallaCategoria(ruta.split("/")[1]);
  else contenido.innerHTML = pantallaHoy();
}

function cambiarPantalla() {
  mostrar();
  window.scrollTo(0, 0);
  document.getElementById("contenido").focus({ preventScroll: true });
}

/** Al tocar una tarjeta: se abre el original (nueva pestaña) y queda marcada como leída. */
function alTocarTarjeta(evento) {
  const tarjeta = evento.target.closest("a.tarjeta");
  if (!tarjeta) return;
  marcarLeida(tarjeta.dataset.id);
  // Se redibuja un instante después, para no reemplazar el enlace mientras el navegador lo abre.
  setTimeout(mostrar, 0);
}

async function iniciar() {
  cargarLeidas();
  try {
    datos = await cargarNoticias();
    if (datos.schema_version > SCHEMA_MAXIMA) {
      console.warn("noticias.json es más nuevo que esta app; recarga para actualizarla.");
    }
  } catch (error) {
    console.error("Error al cargar noticias:", error);
    datos = null;
  }
  mostrar();
}

document.getElementById("contenido").addEventListener("click", (evento) => {
  if (evento.target.id === "reintentar") iniciar();
  else alTocarTarjeta(evento);
});
document.getElementById("contenido").addEventListener("auxclick", alTocarTarjeta); // clic con rueda
window.addEventListener("hashchange", cambiarPantalla);

// Si la app queda abierta, se refresca al volver a ella (por ejemplo, al día siguiente).
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") iniciar();
});

iniciar();

// Service worker: permite abrir la app sin conexión (ver sw.js)
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("sw.js").catch((error) => console.warn("Sin modo sin conexión:", error));
}

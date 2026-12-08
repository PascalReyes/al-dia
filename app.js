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

// Temas, en el orden de los botones. El color fijo vive en styles.css: .tema-<clave>
const CATEGORIAS = {
  politica_chile: { nombre: "Política Chile" },
  politica_mundo: { nombre: "Política Mundo" },
  economia_chile: { nombre: "Economía Chile" },
  economia_mundo: { nombre: "Economía Mundial" },
  acciones: { nombre: "Acciones" },
  cripto: { nombre: "Cripto" },
  tecnologia: { nombre: "Tecnología" },
  ia: { nombre: "IA" },
  gaming: { nombre: "Gaming" },
  cine: { nombre: "Cine" },
};

let datos = null;      // contenido de noticias.json
let leidas = {};       // { id: fecha en milisegundos }
let recienLeida = "";  // id de la última noticia tocada, para animar su ✓ una sola vez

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

/** Botones de temas: "Todas" y uno por categoría. El elegido queda marcado. */
function htmlTemas(temaActivo) {
  const boton = (clave, nombre, href) => {
    const activo = clave === temaActivo ? ' aria-current="page"' : "";
    const punto = clave === "todas" ? "" : '<span class="punto" aria-hidden="true"></span>';
    return `<a class="tema tema-${clave}" href="${href}"${activo}>${punto}${nombre}</a>`;
  };
  return `
    <nav class="temas" aria-label="Temas">
      ${boton("todas", "Todas", "#/")}
      ${Object.entries(CATEGORIAS).map(([clave, c]) => boton(clave, c.nombre, `#/categoria/${clave}`)).join("")}
    </nav>`;
}

function htmlCabecera(temaActivo) {
  const lista = destacadas();
  const leidasHoy = lista.filter((n) => leidas[n.id]).length;
  const segmentos = lista.map((_, i) => `<span class="segmento${i < leidasHoy ? " hecho" : ""}"></span>`).join("");
  const minutos = Number(datos.minutos_lectura) || 1;
  return `
    <div class="cabecera-interior">
      <div class="fila-titulo">
        <h1>Al Día</h1>
        <span class="contador">${leidasHoy} <span>de ${lista.length}</span></span>
      </div>
      <div class="progreso" role="progressbar" aria-label="Noticias leídas"
           aria-valuemin="0" aria-valuemax="${lista.length}" aria-valuenow="${leidasHoy}">${segmentos}</div>
      <p class="estado"><strong>${escapar(fechaLarga(new Date()))}.</strong>
        Actualizado ${escapar(haceCuanto(datos.actualizado))}, unos ${minutos} min de lectura.</p>
      ${htmlTemas(temaActivo)}
    </div>`;
}

function htmlNoticia(noticia, posicion) {
  const esPrincipal = posicion === 1;
  const nombreTema = CATEGORIAS[noticia.categoria]?.nombre || noticia.categoria;
  const medios = 1 + (noticia.otras_fuentes?.length || 0);
  // Resumen de Claude: se muestra en todas las que lo tengan. Sin resumen, solo la #1
  // muestra la bajada del medio (las demás quedan en titular, para no cargar la lista).
  const texto = noticia.resumen || (esPrincipal ? noticia.bajada : "");
  const leida = Boolean(leidas[noticia.id]);
  const clases = [
    "noticia", `tema-${escapar(noticia.categoria)}`,
    esPrincipal && "principal", leida && "leida", noticia.id === recienLeida && "recien-leida",
  ].filter(Boolean).join(" ");
  return `
    <li>
      <a class="${clases}" href="${escapar(enlaceSeguro(noticia.url))}" target="_blank" rel="noopener"
         data-id="${escapar(noticia.id)}">
        <span class="marca" aria-hidden="true">${leida ? "✓" : posicion}</span>
        <span class="cuerpo">
          <span class="tema-nombre"><span class="punto" aria-hidden="true"></span>${escapar(nombreTema)}</span>
          <h2>${escapar(noticia.titulo)}</h2>
          ${texto ? `<span class="bajada">${escapar(texto)}</span>` : ""}
          <span class="pie">
            <span><span class="fuente">${escapar(noticia.fuente)}</span>, ${escapar(haceCuanto(noticia.publicado))}</span>
            ${medios > 1 ? `<span class="cobertura">${medios} medios</span>` : ""}
            ${leida ? '<span class="solo-lector">Leída</span>' : ""}
          </span>
        </span>
      </a>
    </li>`;
}

function htmlLista(noticias) {
  return `<ol class="lista">${noticias.map((n, i) => htmlNoticia(n, i + 1)).join("")}</ol>`;
}

// ---------- Pantallas ----------

function pantallaHoy() {
  return `
    ${htmlLista(destacadas())}
    <a class="boton" href="#/listo">Terminé por hoy</a>`;
}

function pantallaCategoria(clave) {
  const lista = deCategoria(clave);
  return `
    ${lista.length
      ? htmlLista(lista)
      : '<p class="aviso">Hoy no hay noticias de este tema. Prueba con otro.</p>'}
    <a class="boton" href="#/listo">Terminé por hoy</a>`;
}

function pantallaListo() {
  const leidasHoy = datos.noticias.filter((n) => leidas[n.id]).length;
  const fallidas = datos.fuentes_fallidas || [];
  return `
    <section class="listo">
      <span class="sello" aria-hidden="true">✓</span>
      <h2>Estás al día</h2>
      <p>Leíste ${leidasHoy} ${leidasHoy === 1 ? "noticia" : "noticias"}.</p>
      <p>Las próximas llegan cerca de las ${proximaActualizacion()}.</p>
      <a class="boton" href="#/">Volver a las noticias</a>
      ${fallidas.length ? `<p class="nota">Fuentes con problemas: ${fallidas.map(escapar).join(", ")}</p>` : ""}
    </section>`;
}

function pantallaError() {
  return `
    <p class="aviso">No hay conexión y aún no hay noticias guardadas.<br>Conéctate a internet y toca Reintentar.</p>
    <button class="boton" type="button" id="reintentar">Reintentar</button>`;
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
  const tema = ruta.startsWith("categoria/") ? ruta.split("/")[1] : "";
  if (ruta === "listo") {
    cabecera.innerHTML = htmlCabecera("");
    contenido.innerHTML = pantallaListo();
  } else if (CATEGORIAS[tema]) {
    cabecera.innerHTML = htmlCabecera(tema);
    contenido.innerHTML = pantallaCategoria(tema);
    // Deja visible el tema elegido aunque esté al final de la fila deslizable.
    cabecera.querySelector('.tema[aria-current="page"]')?.scrollIntoView({ block: "nearest", inline: "center" });
  } else {
    cabecera.innerHTML = htmlCabecera("todas");
    contenido.innerHTML = pantallaHoy();
  }
}

function cambiarPantalla() {
  mostrar();
  window.scrollTo(0, 0);
  document.getElementById("contenido").focus({ preventScroll: true });
}

/** Al tocar una noticia: se abre el original (nueva pestaña) y queda marcada como leída. */
function alTocarTarjeta(evento) {
  const tarjeta = evento.target.closest("a.noticia");
  if (!tarjeta) return;
  if (!leidas[tarjeta.dataset.id]) recienLeida = tarjeta.dataset.id;
  marcarLeida(tarjeta.dataset.id);
  // Se redibuja un instante después, para no reemplazar el enlace mientras el navegador lo abre.
  setTimeout(() => { mostrar(); recienLeida = ""; }, 0);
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

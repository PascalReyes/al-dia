# Al Día — Contexto del proyecto

Al Día es una app de celular (PWA) que muestra, en menos de 5 minutos, las noticias más importantes del día. Está pensada para una persona con TDA. Se alimenta de un repositorio en GitHub que se actualiza solo cada hora, sin IA y sin costo.

---

## 1. Visión, usuario y diseño para TDA

Al Día responde una sola pregunta: ¿qué pasó hoy que vale la pena saber? Debe contestarla en menos de 5 minutos y dejar al usuario con la sensación de haber terminado.

### Usuario

- Adulto con TDA que quiere estar informado, pero se pierde en portales con decenas de titulares, avisos y videos que se reproducen solos.
- Vive en Chile: le importa primero lo nacional y luego lo internacional, la economía y la tecnología.
- Lee en el celular, en ratos cortos (mañana, almuerzo, noche).

### Problema que resuelve

- Los portales están diseñados para retener (scroll infinito, "te puede interesar"); la app está diseñada para terminar.
- Cada medio repite la misma noticia con otro titular; la app agrupa los duplicados y muestra una sola vez cada hecho.
- No hay que elegir qué leer primero: la app ordena por importancia.

### Principios de diseño para TDA

| Principio | Cómo se aplica en la app |
| --- | --- |
| Poco y finito | Portada con máximo 10 noticias destacadas; luego 3 por categoría. Sin scroll infinito. |
| Un final claro | Al llegar al final, pantalla "Estás al día ✓" con la hora de la última actualización. |
| Progreso visible | Barra superior "4 de 10 leídas"; las tarjetas abiertas quedan atenuadas. |
| Una idea por tarjeta | Titular (máx. 2 líneas), bajada (máx. 2 líneas), fuente, hace cuánto y en cuántos medios aparece. |
| Jerarquía fuerte | La noticia #1 más grande; categorías con color e ícono fijos, siempre los mismos. |
| Cero distracciones | Sin imágenes grandes, sin videos, sin animaciones que se muevan solas, sin avisos. |
| Tiempo estimado | Cabecera: "Lectura de hoy: ~4 min". |
| Nada de alertas por defecto | Sin notificaciones push en el MVP; en el futuro, como máximo un resumen diario opcional. |
| Cómodo de leer | Texto base de 17 px o más, alto contraste, modo oscuro automático y botones de al menos 44 px. |
| Respeta "reducir movimiento" | Sin transiciones si el sistema lo pide. |

### Pantallas del MVP

1. **Hoy** (portada): cabecera con fecha, hora de actualización y tiempo de lectura; las 10 destacadas; acceso a categorías.
2. **Categoría**: las 3–5 principales de Política Chile, Política Mundo, Economía Chile, Economía Mundial, Acciones, Cripto, Tecnología, IA, Gaming o Cine.
3. **Estás al día**: cierre con resumen ("Leíste 7 noticias") y hora de la próxima actualización.

Tocar una tarjeta abre el artículo original en el navegador y la marca como leída (se guarda en el celular).

---

## 2. Arquitectura técnica

Todo corre gratis en GitHub: una tarea programada genera un archivo JSON y la app instalada en el celular solo lo lee. No hay servidor, base de datos ni IA.

### Flujo de datos

```text
Fuentes RSS (8–12 medios)
   → GitHub Actions (se ejecuta cada hora)
   → scripts/fetch_news.py (descarga, agrupa y ordena)
   → data/noticias.json (commit al repositorio)
   → GitHub Pages (publica la app y el JSON)
   → App en el celular (PWA, funciona sin conexión)
```

El PC puede estar apagado: GitHub ejecuta la tarea en sus servidores. Si una hora falla, la app sigue mostrando la versión anterior.

### Stack

| Pieza | Tecnología | Motivo |
| --- | --- | --- |
| Recolección | Python 3.12 + feedparser | Lee RSS de forma robusta; sin costo |
| Programación | GitHub Actions, cron `7 * * * *` (minuto 7 de cada hora) | Evita la congestión del minuto 0 |
| Publicación | GitHub Pages desde la rama main | Gratis con el repositorio público |
| App | HTML + CSS + JS puro, PWA | Se instala desde el navegador, sin tiendas ni build |
| Lecturas del usuario | localStorage del celular | Privado; no sale del teléfono |

### Estructura del repositorio

```text
al-dia/
├── .github/workflows/actualizar.yml   # cron cada hora + commit si hay cambios
├── scripts/
│   ├── fetch_news.py                  # punto de entrada
│   ├── ranking.py                     # agrupar duplicados y puntuar
│   └── fuentes.yml                    # lista de medios y su categoría
├── tests/test_ranking.py
├── data/noticias.json                 # contrato con la app
├── index.html  app.js  styles.css
├── manifest.json  sw.js  icons/
├── requirements.txt
└── README.md
```

### Formato de datos: data/noticias.json

```json
{
  "schema_version": 2,
  "actualizado": "2026-12-07T21:07:00-03:00",
  "minutos_lectura": 4,
  "fuentes_fallidas": ["Medio X"],
  "noticias": [
    {
      "id": "a1b2c3",
      "titulo": "Titular de máximo 2 líneas",
      "bajada": "Resumen del medio, máximo 200 caracteres.",
      "resumen": "Resumen de Claude, máximo 200 caracteres; vacío si no hay.",
      "url": "https://medio.cl/articulo",
      "fuente": "BioBioChile",
      "otras_fuentes": ["Emol", "La Tercera"],
      "categoria": "chile",
      "publicado": "2026-12-07T19:40:00-03:00",
      "puntaje": 87,
      "destacada": true
    }
  ]
}
```

Reglas del workflow: permiso `contents: write`, `concurrency` para que no corran dos a la vez, timeout de 10 minutos y commit solo si el JSON cambió, para no llenar el historial de commits vacíos.

---

## 3. Fuentes, importancia y reglas de contenido

Una noticia es importante cuando varios medios la publican a la vez, es reciente y aparece arriba en sus portadas. Con eso basta para ordenar sin IA.

### Fuentes iniciales

La lista vive en `scripts/fuentes.yml`, para agregar o quitar medios sin tocar código. Las URL de RSS se verifican en la Fase 1: algunos medios cambian o cierran sus feeds.

| Categoría | Medios (verificados el 2026-12-07) |
| --- | --- |
| Política Chile | La Tercera (Política), Cooperativa (solo política y gobierno), Ex-Ante (solo política) |
| Política Mundo | BBC Mundo, El País América, DW Español, France 24 Español |
| Economía Chile | Diario Financiero (sin internacional), La Tercera Pulso, Cooperativa Economía, Ex-Ante Negocios |
| Economía Mundial | Diario Financiero Internacional, DW Economía, El País Economía, Bloomberg Línea |
| Acciones | Diario Financiero (Bolsa y monedas), Investing.com, Cinco Días, Expansión (sin cripto), Bloomberg Línea Mercados |
| Cripto | CriptoNoticias, BeInCrypto, Bit2Me News |
| Tecnología | Xataka, Genbeta, Hipertextual |
| IA | Xataka (etiqueta IA), Genbeta IA, Hipertextual IA, WWWhat's new (solo IA) |
| Gaming | 3DJuegos, Vida Extra, Eurogamer España |
| Cine | SensaCine, Espinof, Fotogramas (la farándula, sección "Gente", sigue fuera) |

Si un feed mezcla temas, `fuentes.yml` lo filtra con `solo_secciones`, `sin_secciones` o `sin_palabras`. Cine usa `permitir_secciones` para aceptar las secciones de cine que los demás temas excluyen. Una noticia que aparece en varias categorías queda en la que más se repite en su grupo.

### Algoritmo de importancia

1. **Recolectar:** leer cada feed (timeout de 10 s por fuente) y quedarse con lo publicado en las últimas 24 horas.
2. **Limpiar:** quitar HTML, normalizar el texto (minúsculas, sin tildes ni palabras vacías) y descartar opinión, contenido patrocinado, horóscopos y concursos.
3. **Agrupar duplicados:** dos titulares son el mismo hecho si la similitud de sus palabras (Jaccard) es de 0,5 o más. Del grupo se muestra el titular del medio que lo publicó primero.
4. **Puntuar de 0 a 100:**
    - Cobertura, 40 puntos: cantidad de medios distintos en el grupo (tope de 5).
    - Recencia, 25 puntos: baja a la mitad cada 6 horas.
    - Posición en portada, 20 puntos: estar entre los primeros 5 ítems del feed.
    - Categoría, 15 puntos: Política Chile 1,0; Política Mundo 0,9; Economía Chile 0,85; Economía Mundial 0,75; Acciones 0,7; IA 0,7; Tecnología 0,6; Cripto 0,55; Gaming 0,5; Cine 0,45.
5. **Elegir:** 10 destacadas con un máximo de 4 de la misma categoría, para que haya variedad. Luego las 3–5 mejores por categoría.

Los pesos viven en `fuentes.yml` y se ajustan tras 1–2 semanas de uso real. Los tests de `test_ranking.py` fijan casos conocidos: un mismo hecho en 3 medios debe superar a uno exclusivo.

### Reglas de contenido

- Solo titular, bajada de hasta 200 caracteres, nombre del medio, fecha y enlace al original. Nunca el texto completo del artículo.
- Siempre se nombra la fuente y se enlaza al medio, que es quien recibe la visita.
- Sin imágenes de los medios en el MVP: evita problemas de derechos y mantiene la pantalla limpia.
- Si una fuente falla 3 horas seguidas, aparece en `fuentes_fallidas` para revisarla.

---

## 4. Hoja de ruta

Son cinco fases cortas; cada una termina con algo que funciona y se puede probar. No se pasa a la siguiente sin cumplir su criterio de terminado.

### Fase 0 — Preparación (30 min)

- [ ] Crear el repositorio público `al-dia` en GitHub.
- [ ] Activar GitHub Pages (Settings → Pages → rama main, carpeta raíz).
- [ ] Subir este documento al Conocimiento del proyecto.

**Terminado cuando:** la URL de Pages muestra un "Hola".

### Fase 1 — Datos

- [ ] Verificar las URL de RSS de cada medio y escribir `fuentes.yml`.
- [ ] Escribir `fetch_news.py` y `ranking.py`, con tests.
- [ ] Ejecutarlo a mano y revisar que el top 10 tenga sentido.

**Terminado cuando:** `data/noticias.json` tiene 10 destacadas razonables y los tests pasan.

### Fase 2 — Automatización

- [ ] Crear `actualizar.yml` con el cron cada hora y el botón de ejecución manual.
- [ ] Comprobar 3 ejecuciones seguidas sin errores.

**Terminado cuando:** el JSON se actualiza solo durante un día completo.

### Fase 2.5 — Resúmenes con Claude (capa opcional)

- [ ] Tarea programada de Claude en la nube (plan del usuario, sin API pagada) que lee el artículo original de las destacadas y escribe `data/resumenes.json` (máx. 200 caracteres por noticia).
- [ ] `fetch_news.py` incorpora los resúmenes al campo `resumen` de `noticias.json` (`schema_version` 2).

**Terminado cuando:** las destacadas tienen resumen y, si la tarea falla, la app muestra la bajada.

Instrucciones de la tarea: `docs/tarea_resumenes.md`. Resume todas las noticias del JSON (máximo 25 por hora, primero las destacadas). Al subir `resumenes.json`, el workflow corre `fetch_news.py --solo-resumenes` y el resumen aparece en minutos. La app muestra el resumen en todas las tarjetas que lo tengan.

### Fase 3 — App MVP

- [ ] Pantallas Hoy, Categoría y Estás al día, con los principios para TDA.
- [ ] Manifest, íconos y service worker (funciona sin conexión).
- [ ] Instalar en el celular y usarla una semana.

**Terminado cuando:** la app queda instalada y se lee en menos de 5 minutos.

### Fase 4 — Mejoras (después de una semana de uso)

- [ ] Ajustar los pesos del ranking según lo que faltó o sobró.
- [ ] Elegir qué categorías ver.
- [ ] Evaluar un resumen diario opcional por notificación.

---

## 5. Riesgos y decisiones abiertas

| Riesgo | Efecto | Mitigación |
| --- | --- | --- |
| Un medio cambia o cierra su RSS | Menos cobertura | Lista en `fuentes_fallidas`; reemplazar en `fuentes.yml` |
| GitHub retrasa el cron unos minutos | Actualización tardía | Aceptable para noticias; la hora real se muestra en la app |
| GitHub desactiva tareas programadas en repos públicos sin actividad por 60 días | Se detiene la actualización | Revisar en la Fase 2 si los commits del bot cuentan como actividad; si no, reactivar desde la pestaña Actions |
| El ranking sin IA elige mal | Portada poco útil | Ajustar pesos y la lista de exclusiones tras una semana |
| El celular guarda una versión vieja en caché | No se ven noticias nuevas | Service worker con estrategia "red primero" para el JSON |

### Decisiones abiertas

- [ ] Nombre definitivo de la app (provisional: Al Día).
- [ ] ¿Incluir Deportes como categoría opcional?
- [ ] ¿Portada de 10 o de 7 noticias?

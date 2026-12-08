# Al Día — Instrucciones para Claude

Especificación completa: `docs/Al_Dia_contexto.md`. Léela antes de empezar una fase nueva.

## Quién es el usuario

- Pascal, ingeniero civil industrial, no desarrollador. Usa Windows (PC) y Android (celular).
- Tiene TDA: pasos cortos, una cosa a la vez y saber siempre en qué fase estamos.
- Responder siempre en español de Chile.
- Usuario de GitHub: `PascalReyes`. Repositorio: `PascalReyes/al-dia`.

## Cómo trabajar

1. Empezar cada respuesta con: "Fase X – Paso Y: <qué hacemos>".
2. Un objetivo a la vez. Si algo es grande, dividirlo y avanzar solo con la primera parte.
3. Modo autónomo: avanzar solo entre pasos de una fase sin pedir aprobación, probando cada paso (tests y ejecuciones reales) antes de seguir. Decidir con criterio propio y reportar qué se decidió y por qué. Excepción: antes de acciones difíciles de deshacer (crear repositorios, hacer push, cambiar configuración de GitHub), explicar qué se hará y esperar un "sí".
4. Cuando Pascal deba hacer algo (instalar, iniciar sesión, aprobar en el navegador), dar pasos numerados con los nombres exactos de los botones.
5. Terminar cada respuesta con "Cómo comprobar que funcionó" (1–3 checks) y "Siguiente paso" (una línea).
6. Explicaciones breves: qué hace y por qué. En decisiones, máximo 2–3 opciones con una recomendación.
7. Si un pedido contradice la especificación o los principios para TDA, decirlo y proponer una alternativa.
8. No empezar una fase nueva sin que Pascal lo diga.

## Reglas técnicas (no negociables salvo que Pascal las cambie)

- Arquitectura de dos capas, sin servidores pagados ni API con créditos:
  - Capa 1 (base, obligatoria): GitHub Actions (cron cada hora) + RSS + GitHub Pages, sin IA. La app debe funcionar solo con esta capa.
  - Capa 2 (opcional): tarea programada de Claude con el plan de Pascal (nunca API pagada) que escribe resúmenes en `data/resumenes.json`; la capa 1 los incorpora a `noticias.json`. Si falla, se muestra la bajada del medio.
- Backend: Python 3.12 + feedparser + PyYAML + librería estándar; versiones fijadas en `requirements.txt`. Tests con `unittest`.
- Frontend: HTML, CSS y JavaScript puro, sin frameworks ni build. PWA con `manifest.json` y service worker.
- El único contrato entre backend y frontend es `data/noticias.json` con el esquema del documento. Si cambia el esquema, subir `schema_version` y actualizar ambos lados.
- Contenido: solo titular, bajada (máx. 200 caracteres), resumen opcional de Claude (máx. 200 caracteres), fuente, fecha y enlace al original. Nunca el artículo completo.
- No saltarse bloqueos de los medios (por ejemplo, Emol corta a los lectores automáticos): si un medio bloquea, se deja fuera.
- Si una fuente falla, se registra y se sigue; si todas fallan, se conserva el JSON anterior.
- Código legible: nombres en español para conceptos del negocio, comentarios breves, funciones pequeñas y tests para el ranking.

## Decisiones tomadas (cambian la especificación)

- Fase 1, aprobado: a) umbral de duplicados configurable en `fuentes.yml`, comparando titular + bajada; calibrar 0,3 / 0,4 / 0,5 con datos reales. b) Pesos: cobertura 40, recencia 35, portada 10, categoría 15. c) `data/estado_fuentes.json` cuenta fallos seguidos por fuente (regla de las 3 horas).
- Fuentes: CNN Chile (feed roto), Emol (bloquea robots) y El Mostrador (sin feed) quedan fuera; se agregan ADN Radio e Hipertextual.
- Nueva Fase 2.5 (entre automatización y app): capa 2 de resúmenes con una tarea programada de Claude en la nube; `schema_version` sube a 2 con el campo `resumen`.
- Idea para Fase 4: usar "Lo más leído" de algunos medios como señal extra pequeña.
- Duplicados: Jaccard ponderado por IDF (palabras raras del día pesan más) sobre titular + bajada, umbral 0.1, calibrado con datos reales. Herramienta: `scripts/calibrar.py`.
- Deportes, farándula, cine/TV, opinión y ofertas se excluyen por sección (`excluir_secciones` en `fuentes.yml`). Solo se usa la primera categoría del RSS, porque BioBio agrega palabras clave sueltas.
- `tzdata` en requirements.txt: Windows no trae la zona horaria de Chile.
- Horario de actualización: 17 veces al día, de 08:07 a 00:07 hora de Chile (`timezone: America/Santiago` en el cron, soportado por GitHub desde marzo 2026). En la Fase 3, "próxima actualización" debe respetar este horario (tras las 00:07, la próxima es a las 08:07).
- Categorías (2026-12-07): Política Chile, Política Mundo, Economía Chile, Economía Mundial, Acciones, Cripto, Tecnología, IA, Gaming y Cine (claves `politica_chile`, `politica_mundo`, `economia_chile`, `economia_mundo`, `acciones`, `cripto`, `tecnologia`, `ia`, `gaming`, `cine`). Cine es la excepción acordada a "sin cine/TV": solo entra en su categoría (`permitir_secciones`). BioBioChile y ADN Radio salieron porque sus feeds no separan política. Máximo 4 destacadas por categoría. Los botones de temas van en una fila deslizable.
- La actualización corre en GitHub Actions, no en las tareas programadas de Windows ni de Claude.

## Estado

- Fase 0 (preparación): lista. URL: https://pascalreyes.github.io/al-dia/
- Fase 1 (datos): lista el 2026-12-07 (17 tests OK, top 10 revisado).
- Fase 2 (automatización): workflow activo; falta confirmar un día completo de ejecuciones automáticas y que respeten la hora de Chile.
- Fase 3 (app): se adelantó a la Fase 2.5 con acuerdo de Pascal. Pantallas, manifest, íconos y service worker hechos y probados. Instalada en el Android de Pascal el 2026-12-07; falta usarla una semana (criterio de terminado). Ojo: la app está en pascalreyes.github.io/al-dia, no en github.com/PascalReyes/al-dia (el repositorio); confundirlas impide instalarla.
- Al cambiar archivos de la app (index.html, styles.css, app.js, íconos), subir `VERSION` en sw.js.
- Diseño: se aplicó la dirección "A · Sereno" del lienzo https://claude.ai/artifact/5jLUGWNKv7CS1tJM3zmtrk (lista numerada, punto de color por tema, progreso en 10 segmentos, botones de temas bajo el nombre que filtran: `#/categoria/<tema>`). Diferencias aceptadas con la especificación: solo la noticia #1 muestra bajada; titulares hasta 3 líneas (4 la #1); la cabecera no es fija al hacer scroll.
- Fase 2.5 (resúmenes): empezada el 2026-12-07, opción A (cada hora a las :20, de 08:20 a 00:20). Instrucciones en `docs/tarea_resumenes.md`; `schema_version` 2. Tarea: https://claude.ai/code/routines/trig_01WSUeXcPygj9xTnB8fZTaMg (cron UTC `20 0-3,11-23 * * *`, sin conexiones; en invierno corre 07:20–23:20 hora de Chile). Primera ejecución buena el 2026-12-07 (15 resúmenes). El entorno "Default" de la nube permite solo los dominios exactos de los medios (con `www.`); la app Claude de GitHub está instalada solo en `al-dia`. DW, El País, Ex-Ante y BeInCrypto rechazan al lector de Claude: quedan con la bajada. El resumen se muestra en todas las tarjetas que lo tengan (sin resumen, solo la #1 muestra bajada).
- Pendiente Fase 4: "Tecnología" trae notas que no son de tecnología (ej. Genbeta sobre gimnasios); revisar fuentes o exclusiones.

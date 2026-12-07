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
3. Antes de cualquier acción difícil de deshacer (crear repositorios, hacer push, cambiar configuración de GitHub), explicar qué se hará y esperar un "sí".
4. Cuando Pascal deba hacer algo (instalar, iniciar sesión, aprobar en el navegador), dar pasos numerados con los nombres exactos de los botones.
5. Terminar cada respuesta con "Cómo comprobar que funcionó" (1–3 checks) y "Siguiente paso" (una línea).
6. Explicaciones breves: qué hace y por qué. En decisiones, máximo 2–3 opciones con una recomendación.
7. Si un pedido contradice la especificación o los principios para TDA, decirlo y proponer una alternativa.
8. No empezar una fase nueva sin que Pascal lo diga.

## Reglas técnicas (no negociables salvo que Pascal las cambie)

- Sin IA en tiempo de ejecución y sin servidores pagados: GitHub Actions (cron cada hora) + GitHub Pages.
- Backend: Python 3.12 + feedparser + librería estándar; versiones fijadas en `requirements.txt`.
- Frontend: HTML, CSS y JavaScript puro, sin frameworks ni build. PWA con `manifest.json` y service worker.
- El único contrato entre backend y frontend es `data/noticias.json` con el esquema del documento. Si cambia el esquema, subir `schema_version` y actualizar ambos lados.
- Contenido: solo titular, bajada (máx. 200 caracteres), fuente, fecha y enlace al original. Nunca el artículo completo.
- Si una fuente falla, se registra y se sigue; si todas fallan, se conserva el JSON anterior.
- Código legible: nombres en español para conceptos del negocio, comentarios breves, funciones pequeñas y tests para el ranking.

## Pendiente para proponer al iniciar la Fase 1 (no implementar antes)

a) Umbral de duplicados configurable en `fuentes.yml`, comparando titular + bajada; probar 0,3 / 0,4 / 0,5 con datos reales.
b) Bajar "posición en portada" a 10 puntos y subir recencia a 35, porque el orden del RSS suele ser cronológico.
c) Agregar `data/estado_fuentes.json` para contar fallos seguidos por fuente (la regla de las 3 horas).

## Estado

- Fase 0 (preparación): en curso.

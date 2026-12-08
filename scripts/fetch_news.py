"""Punto de entrada de Al Día: descarga los feeds y genera data/noticias.json.

Uso (desde la raíz del repositorio):
    python scripts/fetch_news.py                  # usa el umbral de fuentes.yml
    python scripts/fetch_news.py --umbral 0.3     # prueba otro umbral de duplicados
    python scripts/fetch_news.py --solo-resumenes # no descarga: solo agrega resúmenes nuevos

Resúmenes (capa 2, opcional): una tarea programada de Claude escribe
data/resumenes.json; aquí se copian al campo "resumen" de cada noticia. Si el archivo
no existe o está dañado, "resumen" queda vacío y la app muestra la bajada del medio.

Reglas:
- Si una fuente falla, se registra y se sigue con las demás.
- Si todas fallan, se conserva el noticias.json anterior.
- Una fuente aparece en "fuentes_fallidas" tras N horas seguidas fallando
  (contador guardado en data/estado_fuentes.json).
"""
import argparse
import html
import json
import math
import os
import re
import sys
import urllib.request
from calendar import timegm
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import feedparser
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ranking  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
RUTA_CONFIG = RAIZ / "scripts" / "fuentes.yml"
RUTA_NOTICIAS = RAIZ / "data" / "noticias.json"
RUTA_ESTADO = RAIZ / "data" / "estado_fuentes.json"
RUTA_RESUMENES = RAIZ / "data" / "resumenes.json"

SCHEMA_VERSION = 2  # 2: agrega "resumen" (Fase 2.5)
ZONA_CHILE = ZoneInfo("America/Santiago")
AGENTE = "AlDia/0.1 (lector RSS; +https://github.com/PascalReyes/al-dia)"
LARGO_BAJADA = 200
PALABRAS_POR_MINUTO = 200


# ---------- Archivos ----------

def leer_yaml(ruta):
    with open(ruta, encoding="utf-8") as f:
        return yaml.safe_load(f)


def leer_json(ruta, por_defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return por_defecto


def guardar_json(ruta, datos):
    """Escribe primero un archivo temporal y luego lo reemplaza: nunca queda a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    with open(temporal, "w", encoding="utf-8", newline="\n") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(temporal, ruta)


# ---------- Texto ----------

def limpiar_html(texto):
    """Quita etiquetas HTML, entidades (&amp;) y espacios de más."""
    sin_etiquetas = re.sub(r"<[^>]+>", " ", texto or "")
    return re.sub(r"\s+", " ", html.unescape(sin_etiquetas)).strip()


def recortar(texto, largo=LARGO_BAJADA):
    """Recorta en el último espacio antes del límite y agrega '…'."""
    if len(texto) <= largo:
        return texto
    corte = texto[: largo - 1].rsplit(" ", 1)[0].rstrip(" ,.;:")
    return corte + "…"


# ---------- Descarga ----------

def etiqueta(fuente):
    """Nombre único de cada feed (La Tercera tiene dos)."""
    return f"{fuente['nombre']} ({fuente['categoria']})"


def descargar(url, timeout):
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(pedido, timeout=timeout) as respuesta:
        return respuesta.read()


def fecha_de(entrada):
    """Fecha de publicación en hora de Chile, o None si el feed no la trae."""
    tupla = entrada.get("published_parsed") or entrada.get("updated_parsed")
    if not tupla:
        return None
    return datetime.fromtimestamp(timegm(tupla), tz=timezone.utc).astimezone(ZONA_CHILE)


def secciones_de(entrada, url):
    """Primera categoría del RSS + carpetas del enlace (sin el nombre del artículo).

    Solo la primera categoría: algunos medios (BioBio) agregan después palabras clave
    sueltas, como "Fundación Fútbol Más" en una noticia de política.
    """
    categorias = [t.get("term", "") for t in entrada.get("tags", [])[:1]]
    carpetas = [c for c in urlparse(url).path.split("/")[:-1] if c and not c.isdigit()]
    return [s for s in categorias + carpetas if s]


def es_de_esta_fuente(articulo, fuente):
    """Filtro propio de cada feed (opcional en fuentes.yml), para medios que mezclan temas:
    - solo_secciones: se queda solo con lo que tenga una de estas secciones.
    - sin_secciones: descarta lo que tenga una de estas secciones.
    - sin_palabras: descarta lo que tenga una de estas palabras en el titular o enlace."""
    solo = fuente.get("solo_secciones")
    if solo and not ranking.tiene_seccion(articulo, solo):
        return False
    return not ranking.es_excluida(articulo, fuente.get("sin_palabras", ()),
                                   fuente.get("sin_secciones", ()))


def leer_fuente(fuente, timeout, desde):
    """Devuelve los artículos recientes de un feed. Lanza excepción si falla."""
    feed = feedparser.parse(descargar(fuente["url"], timeout))
    if not feed.entries:
        raise ValueError(f"feed sin noticias ({feed.get('bozo_exception', 'vacío')})")

    articulos = []
    for posicion, entrada in enumerate(feed.entries):
        publicado = fecha_de(entrada)
        titulo = limpiar_html(entrada.get("title"))
        url = entrada.get("link")
        if not (publicado and titulo and url) or publicado < desde:
            continue
        articulo = {
            "titulo": titulo,
            "bajada": recortar(limpiar_html(entrada.get("summary"))),
            "url": url,
            "fuente": fuente["nombre"],
            "categoria": fuente["categoria"],
            "publicado": publicado,
            "posicion": posicion,
            "secciones": secciones_de(entrada, url),  # solo para filtrar; no va al JSON
            "secciones_permitidas": fuente.get("permitir_secciones", []),
        }
        if es_de_esta_fuente(articulo, fuente):
            articulos.append(articulo)
    return articulos


def leer_todas(fuentes, timeout, desde):
    """Lee cada fuente; las que fallan se anotan y no detienen el proceso."""
    articulos, fallidas = [], []
    for fuente in fuentes:
        try:
            nuevos = leer_fuente(fuente, timeout, desde)
            articulos.extend(nuevos)
            print(f"OK     {etiqueta(fuente):28} {len(nuevos):3} noticias recientes")
        except Exception as error:  # cualquier problema de red o formato
            fallidas.append(etiqueta(fuente))
            print(f"FALLA  {etiqueta(fuente):28} {type(error).__name__}: {str(error)[:80]}")
    return quitar_repetidos(articulos), fallidas


def quitar_repetidos(articulos):
    """Un mismo enlace puede venir en dos feeds del mismo medio (Xataka general y
    Xataka IA), a veces con distinto "?parámetro". Se queda el del último feed de
    fuentes.yml, que es el más específico."""
    por_url = {a["url"].split("?")[0].split("#")[0]: a for a in articulos}
    return list(por_url.values())


# ---------- Estado de fuentes (regla de las N horas) ----------

def actualizar_estado(estado, fuentes, fallidas_ahora, ahora):
    """Suma 1 a las que fallaron y deja en 0 las que respondieron."""
    fallos = estado.get("fallos_seguidos", {})
    ultimo_ok = estado.get("ultimo_ok", {})
    for fuente in fuentes:
        nombre = etiqueta(fuente)
        if nombre in fallidas_ahora:
            fallos[nombre] = fallos.get(nombre, 0) + 1
        else:
            fallos[nombre] = 0
            ultimo_ok[nombre] = ahora.isoformat(timespec="seconds")
    vigentes = {etiqueta(f) for f in fuentes}  # olvida fuentes que ya no están en fuentes.yml
    return {
        "fallos_seguidos": {k: v for k, v in sorted(fallos.items()) if k in vigentes},
        "ultimo_ok": {k: v for k, v in sorted(ultimo_ok.items()) if k in vigentes},
    }


def fuentes_para_revisar(estado, minimo):
    return sorted(n for n, veces in estado["fallos_seguidos"].items() if veces >= minimo)


# ---------- Resultado ----------

def minutos_lectura(noticias):
    """Palabras de titular + bajada de las destacadas, más ~12 s por tarjeta."""
    destacadas = [n for n in noticias if n["destacada"]]
    palabras = sum(len(f"{n['titulo']} {n['bajada']}".split()) for n in destacadas)
    return max(1, math.ceil(palabras / PALABRAS_POR_MINUTO + len(destacadas) * 0.2))


# ---------- Resúmenes de Claude (capa 2) ----------

def incorporar_resumenes(noticias, archivo_resumenes):
    """Copia a cada noticia su resumen, si existe. Tolera un archivo vacío o dañado."""
    resumenes = archivo_resumenes.get("resumenes") if isinstance(archivo_resumenes, dict) else None
    if not isinstance(resumenes, dict):
        resumenes = {}
    for noticia in noticias:
        dato = resumenes.get(noticia["id"])
        texto = dato.get("resumen") if isinstance(dato, dict) else None
        noticia["resumen"] = recortar(limpiar_html(texto)) if isinstance(texto, str) else ""
    return noticias


def solo_resumenes():
    """Agrega los resúmenes al noticias.json actual, sin descargar feeds."""
    datos = leer_json(RUTA_NOTICIAS, None)
    if not datos or not datos.get("noticias"):
        print("No hay noticias.json: no se hace nada.")
        return 0
    incorporar_resumenes(datos["noticias"], leer_json(RUTA_RESUMENES, {}))
    datos["schema_version"] = SCHEMA_VERSION
    guardar_json(RUTA_NOTICIAS, datos)
    con_resumen = sum(bool(n["resumen"]) for n in datos["noticias"])
    print(f"{con_resumen} de {len(datos['noticias'])} noticias con resumen.")
    return 0


def armar_salida(noticias, fallidas, ahora):
    return {
        "schema_version": SCHEMA_VERSION,
        "actualizado": ahora.isoformat(timespec="seconds"),
        "minutos_lectura": minutos_lectura(noticias),
        "fuentes_fallidas": fallidas,
        "noticias": noticias,
    }


def main(umbral=None):
    config = leer_yaml(RUTA_CONFIG)
    reglas = dict(config["ranking"])
    if umbral is not None:
        reglas["umbral_duplicados"] = umbral

    ahora = datetime.now(ZONA_CHILE).replace(microsecond=0)
    desde = ahora - timedelta(hours=reglas["horas_ventana"])

    articulos, fallidas_ahora = leer_todas(config["fuentes"], reglas["timeout_segundos"], desde)

    estado = actualizar_estado(leer_json(RUTA_ESTADO, {}), config["fuentes"], fallidas_ahora, ahora)
    guardar_json(RUTA_ESTADO, estado)

    if len(fallidas_ahora) == len(config["fuentes"]):
        print("Todas las fuentes fallaron: se conserva el noticias.json anterior.")
        return 1

    noticias = ranking.rankear(articulos, ahora, reglas, config.get("excluir", []),
                               config.get("excluir_secciones", []))
    incorporar_resumenes(noticias, leer_json(RUTA_RESUMENES, {}))
    salida = armar_salida(noticias, fuentes_para_revisar(estado, reglas["fallos_para_alertar"]), ahora)
    guardar_json(RUTA_NOTICIAS, salida)

    destacadas = sum(n["destacada"] for n in noticias)
    print(f"\n{len(articulos)} artículos -> {len(noticias)} noticias ({destacadas} destacadas), "
          f"umbral {reglas['umbral_duplicados']}, lectura ~{salida['minutos_lectura']} min")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Genera data/noticias.json")
    parser.add_argument("--umbral", type=float, help="umbral de duplicados (por defecto, el de fuentes.yml)")
    parser.add_argument("--solo-resumenes", action="store_true",
                        help="no descarga feeds: solo agrega data/resumenes.json a noticias.json")
    argumentos = parser.parse_args()
    sys.exit(solo_resumenes() if argumentos.solo_resumenes else main(argumentos.umbral))

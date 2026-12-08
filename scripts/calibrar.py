"""Herramienta para ajustar el ranking con datos reales (no la usa la app).

Descarga los feeds UNA vez, guarda una copia local y compara varios umbrales
de duplicados sobre los mismos datos.

Uso (desde la raíz del repositorio):
    python scripts/calibrar.py                      # descarga y compara 0.2 a 0.5
    python scripts/calibrar.py --cache              # reutiliza la última descarga
    python scripts/calibrar.py --umbrales 0.3 0.35  # umbrales a comparar
    python scripts/calibrar.py --secciones          # secciones de URL por medio
"""
import argparse
import json
import pickle
import sys
from collections import Counter
from datetime import datetime, timedelta
from itertools import combinations
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_news  # noqa: E402
import ranking  # noqa: E402

RUTA_CACHE = fetch_news.RAIZ / ".cache" / "articulos.pkl"


def obtener_articulos(usar_cache):
    if usar_cache and RUTA_CACHE.exists():
        with open(RUTA_CACHE, "rb") as f:
            return pickle.load(f)
    config = fetch_news.leer_yaml(fetch_news.RUTA_CONFIG)
    ahora = datetime.now(fetch_news.ZONA_CHILE).replace(microsecond=0)
    desde = ahora - timedelta(hours=config["ranking"]["horas_ventana"])
    articulos, _ = fetch_news.leer_todas(config["fuentes"], config["ranking"]["timeout_segundos"], desde)
    RUTA_CACHE.parent.mkdir(exist_ok=True)
    with open(RUTA_CACHE, "wb") as f:
        pickle.dump((articulos, ahora), f)
    return articulos, ahora


def mostrar_secciones(articulos):
    """Primera carpeta de la URL por medio, para decidir qué secciones excluir."""
    por_medio = {}
    for a in articulos:
        partes = [p for p in urlparse(a["url"]).path.split("/") if p]
        seccion = "/".join(partes[:2]) if partes[:1] == ["noticias"] else (partes[0] if partes else "")
        por_medio.setdefault(a["fuente"], Counter())[seccion] += 1
    for medio, cuenta in sorted(por_medio.items()):
        print(f"{medio}: {dict(cuenta.most_common(12))}")


def pares_en_rango(articulos, minimo, maximo, limite=8):
    """Pares de medios distintos con similitud en [minimo, maximo): sirven para ver errores."""
    palabras = [(a, ranking.palabras_de(a)) for a in articulos]
    idf = ranking.calcular_idf([p for _, p in palabras])
    pares = []
    for (a, pa), (b, pb) in combinations(palabras, 2):
        if a["fuente"] == b["fuente"]:
            continue
        s = ranking.similitud(pa, pb, idf)
        if minimo <= s < maximo:
            pares.append((s, a["titulo"], b["titulo"]))
    pares.sort(reverse=True)
    return pares[:limite]


def resumen_umbral(articulos, ahora, reglas, excluir, secciones, umbral):
    reglas = dict(reglas, umbral_duplicados=umbral)
    validos = [a for a in articulos if not ranking.es_excluida(a, excluir, secciones)]
    grupos = ranking.agrupar_duplicados(validos, umbral)
    multi = [g for g in grupos if len(ranking.medios_distintos(g)) >= 2]
    noticias = ranking.rankear(articulos, ahora, reglas, excluir, secciones)
    print(f"\n{len(articulos) - len(validos)} artículos excluidos")
    print(f"\n=== Umbral {umbral}: {len(grupos)} grupos, {len(multi)} con 2+ medios, "
          f"máx {max((len(ranking.medios_distintos(g)) for g in grupos), default=0)} medios ===")
    for n in [n for n in noticias if n["destacada"]]:
        print(f"  {n['puntaje']:3} {n['categoria'][:5]:5} {1 + len(n['otras_fuentes'])} medios  {n['titulo'][:90]}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", action="store_true")
    parser.add_argument("--secciones", action="store_true")
    parser.add_argument("--umbrales", type=float, nargs="+", default=[0.2, 0.3, 0.4, 0.5])
    parser.add_argument("--pares", type=float, nargs=2, metavar=("MIN", "MAX"))
    args = parser.parse_args()

    articulos, ahora = obtener_articulos(args.cache)
    config = fetch_news.leer_yaml(fetch_news.RUTA_CONFIG)
    print(f"{len(articulos)} artículos, descargados {ahora:%Y-%m-%d %H:%M}")

    if args.secciones:
        mostrar_secciones(articulos)
        return
    if args.pares:
        excluir, secciones = config.get("excluir", []), config.get("excluir_secciones", [])
        validos = [a for a in articulos if not ranking.es_excluida(a, excluir, secciones)]
        for s, t1, t2 in pares_en_rango(validos, *args.pares, limite=15):
            print(f"{s:.2f}  {t1[:70]}\n      {t2[:70]}")
        return
    for umbral in args.umbrales:
        resumen_umbral(articulos, ahora, config["ranking"], config.get("excluir", []),
                       config.get("excluir_secciones", []), umbral)


if __name__ == "__main__":
    main()

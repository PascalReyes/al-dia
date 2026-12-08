"""Ranking de Al Día: agrupa noticias duplicadas y las ordena por importancia.

Entrada: lista de "artículos" ya limpios (uno por ítem de RSS), cada uno un dict con
    titulo, bajada, url, fuente, categoria, publicado (datetime con zona horaria),
    posicion (0 = primer ítem del feed).
Salida: lista de "noticias" con el formato de data/noticias.json.

Aquí no hay red ni archivos: solo funciones puras, fáciles de probar.
"""
import hashlib
import math
import re
import unicodedata
from collections import Counter

# Palabras vacías: no ayudan a saber si dos titulares hablan de lo mismo.
PALABRAS_VACIAS = set("""
a al algo ante antes aqui asi aun bajo cada como con contra cual cuando de del desde
donde dos durante e el ella ellas ellos en entre era es esa ese eso esta este esto
estos estas fue fueron ha han hasta hay la las le les lo los mas me mi mientras muy
nada ni no nos o otra otro otros para pero poco por porque que quien se sea segun
ser si sin sobre son su sus tambien tan te tiene tras tu un una uno unos unas usted
y ya yo
""".split())


# ---------- Texto ----------

def quitar_tildes(texto):
    """'Canción' -> 'Cancion'."""
    descompuesto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")


def normalizar(texto):
    """Convierte un texto en su conjunto de palabras significativas."""
    texto = quitar_tildes(texto.lower())
    palabras = re.findall(r"[a-z0-9]+", texto)
    return {p for p in palabras if p not in PALABRAS_VACIAS and len(p) > 1}


def contiene_frase(texto, frase):
    """True si la frase aparece como palabras completas ('club' no calza con 'clubes')."""
    return re.search(rf"\b{re.escape(frase)}\b", texto) is not None


def es_excluida(articulo, palabras_excluidas, secciones_excluidas=()):
    """True si es opinión, patrocinado, horóscopo, concurso, o de una sección excluida.

    - palabras_excluidas se buscan en el titular y el enlace.
    - secciones_excluidas se buscan en las secciones del artículo (categorías del RSS
      y carpetas del enlace), por ejemplo 'deportes' o 'espectaculos'.
    - secciones_permitidas (opcional, en el artículo) se salvan de esa exclusión:
      así la categoría Cine acepta 'cine' aunque el resto de los temas lo excluya.
    """
    texto = quitar_tildes(f"{articulo['titulo']} {articulo['url']}".lower())
    if any(quitar_tildes(p.lower()) in texto for p in palabras_excluidas):
        return True
    permitidas = {quitar_tildes(s.lower()) for s in articulo.get("secciones_permitidas", ())}
    return tiene_seccion(articulo, [s for s in secciones_excluidas
                                    if quitar_tildes(s.lower()) not in permitidas])


def tiene_seccion(articulo, secciones_buscadas):
    """True si alguna sección del artículo (categoría del RSS o carpeta del enlace)
    contiene una de las secciones buscadas como palabras completas."""
    secciones = quitar_tildes(" | ".join(articulo.get("secciones", ())).lower())
    secciones = re.sub(r"[-_]", " ", secciones)
    return any(contiene_frase(secciones, quitar_tildes(s.lower())) for s in secciones_buscadas)


# ---------- Duplicados ----------

def calcular_idf(conjuntos):
    """Peso de cada palabra según qué tan rara es hoy (IDF).

    'Poduje' (sale en pocos artículos) pesa mucho; 'gobierno' (sale en muchos) pesa poco.
    Se usa log(1 + N/n) para que ninguna palabra pese cero.
    """
    total = len(conjuntos)
    apariciones = Counter(p for conjunto in conjuntos for p in conjunto)
    return {p: math.log(1 + total / n) for p, n in apariciones.items()}


def similitud(palabras_a, palabras_b, idf=None):
    """Índice de Jaccard (0 a 1): peso de palabras en común / peso de todas.

    Sin idf, cada palabra pesa 1 (Jaccard simple).
    """
    peso = (lambda p: idf.get(p, 1.0)) if idf else (lambda p: 1.0)
    union = sum(peso(p) for p in palabras_a | palabras_b)
    if not union:
        return 0.0
    return sum(peso(p) for p in palabras_a & palabras_b) / union


def palabras_de(articulo):
    """Palabras que se comparan: titular + bajada."""
    return normalizar(f"{articulo['titulo']} {articulo.get('bajada', '')}")


def agrupar_duplicados(articulos, umbral):
    """Junta los artículos que hablan del mismo hecho.

    Un artículo entra a un grupo si se parece lo suficiente a cualquiera de sus
    miembros. Se recorren del más antiguo al más nuevo. Las palabras se ponderan
    por su rareza en el conjunto del día (IDF).
    """
    ordenados = sorted(articulos, key=lambda a: a["publicado"])
    todas_palabras = [palabras_de(a) for a in ordenados]
    idf = calcular_idf(todas_palabras)

    grupos = []  # cada grupo: lista de (articulo, palabras)
    for articulo, palabras in zip(ordenados, todas_palabras):
        destino = None
        for grupo in grupos:
            if any(similitud(palabras, otras, idf) >= umbral for _, otras in grupo):
                destino = grupo
                break
        if destino is None:
            grupos.append([(articulo, palabras)])
        else:
            destino.append((articulo, palabras))
    return [[articulo for articulo, _ in grupo] for grupo in grupos]


# ---------- Puntaje ----------

def medios_distintos(grupo):
    """Nombres de medios en el grupo, sin repetir, en orden de publicación."""
    vistos = []
    for articulo in sorted(grupo, key=lambda a: a["publicado"]):
        if articulo["fuente"] not in vistos:
            vistos.append(articulo["fuente"])
    return vistos


def representante(grupo):
    """El artículo que se muestra: el del medio que lo publicó primero."""
    return min(grupo, key=lambda a: a["publicado"])


def categoria_del_grupo(grupo):
    """La categoría que más se repite en el grupo; si hay empate, la del representante.

    Ejemplo: la fusión SpaceX-Tesla sale en feeds de Mundo y de Economía Mundial;
    gana Economía Mundial si la publican más medios ahí."""
    conteo = Counter(a["categoria"] for a in grupo)
    preferida = representante(grupo)["categoria"]
    return max(conteo, key=lambda c: (conteo[c], c == preferida))


def puntos_cobertura(grupo, config):
    tope = config["tope_cobertura"]
    return config["pesos"]["cobertura"] * min(len(medios_distintos(grupo)), tope) / tope


def puntos_recencia(grupo, ahora, config):
    """Usa la publicación más nueva del grupo: si sigue saliendo, sigue viva."""
    mas_nueva = max(a["publicado"] for a in grupo)
    horas = max(0.0, (ahora - mas_nueva).total_seconds() / 3600)
    return config["pesos"]["recencia"] * 0.5 ** (horas / config["vida_media_recencia_horas"])


def puntos_portada(grupo, config):
    en_portada = any(a["posicion"] < config["items_portada"] for a in grupo)
    return config["pesos"]["portada"] if en_portada else 0.0


def puntos_categoria(grupo, config):
    categoria = categoria_del_grupo(grupo)
    return config["pesos"]["categoria"] * config["factor_categoria"].get(categoria, 0.0)


def puntuar(grupo, ahora, config):
    """Puntaje de 0 a 100 de un grupo de artículos."""
    total = (puntos_cobertura(grupo, config)
             + puntos_recencia(grupo, ahora, config)
             + puntos_portada(grupo, config)
             + puntos_categoria(grupo, config))
    return round(min(100.0, max(0.0, total)))


# ---------- Armado de noticias ----------

def crear_id(url):
    """Identificador corto y estable a partir del enlace."""
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]


def construir_noticia(grupo, puntaje):
    """Convierte un grupo en una noticia con el formato del contrato."""
    principal = representante(grupo)
    return {
        "id": crear_id(principal["url"]),
        "titulo": principal["titulo"],
        "bajada": principal.get("bajada", ""),
        "url": principal["url"],
        "fuente": principal["fuente"],
        "otras_fuentes": [m for m in medios_distintos(grupo) if m != principal["fuente"]],
        "categoria": categoria_del_grupo(grupo),
        "publicado": principal["publicado"].isoformat(timespec="seconds"),
        "puntaje": puntaje,
        "destacada": False,
    }


def elegir(noticias, config):
    """Marca las destacadas y deja solo las que la app mostrará.

    - Destacadas: las mejores, con un máximo por categoría para que haya variedad.
    - Además, las mejores de cada categoría para su pantalla.
    """
    ordenadas = sorted(noticias, key=lambda n: n["puntaje"], reverse=True)

    destacadas_por_categoria = {}
    total_destacadas = 0
    for noticia in ordenadas:
        if total_destacadas >= config["destacadas"]:
            break
        cuenta = destacadas_por_categoria.get(noticia["categoria"], 0)
        if cuenta < config["max_destacadas_por_categoria"]:
            noticia["destacada"] = True
            destacadas_por_categoria[noticia["categoria"]] = cuenta + 1
            total_destacadas += 1

    elegidas = []
    por_categoria = {}
    for noticia in ordenadas:
        cuenta = por_categoria.get(noticia["categoria"], 0)
        if noticia["destacada"] or cuenta < config["por_categoria"]:
            elegidas.append(noticia)
            por_categoria[noticia["categoria"]] = cuenta + 1
    return elegidas


def rankear(articulos, ahora, config, palabras_excluidas=(), secciones_excluidas=()):
    """Proceso completo: filtrar, agrupar, puntuar y elegir."""
    validos = [a for a in articulos if not es_excluida(a, palabras_excluidas, secciones_excluidas)]
    grupos = agrupar_duplicados(validos, config["umbral_duplicados"])
    noticias = [construir_noticia(g, puntuar(g, ahora, config)) for g in grupos]
    return elegir(noticias, config)

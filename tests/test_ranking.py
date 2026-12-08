"""Tests del ranking. Ejecutar desde la raíz del repositorio:

    python -m unittest discover -s tests -v
"""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import yaml  # noqa: E402
import ranking  # noqa: E402

CHILE = timezone(timedelta(hours=-3))
AHORA = datetime(2026, 12, 7, 21, 0, tzinfo=CHILE)

# Configuración fija para los tests: si alguien cambia fuentes.yml, estos no se rompen.
CONFIG = {
    "umbral_duplicados": 0.1,
    "pesos": {"cobertura": 40, "recencia": 35, "portada": 10, "categoria": 15},
    "tope_cobertura": 5,
    "vida_media_recencia_horas": 6,
    "items_portada": 5,
    "factor_categoria": {"politica_chile": 1.0, "politica_mundo": 0.9, "economia_chile": 0.85,
                         "economia_mundo": 0.75, "ia": 0.7, "tecnologia": 0.6, "gaming": 0.5},
    "destacadas": 10,
    "max_destacadas_por_categoria": 5,
    "por_categoria": 5,
}


def articulo(titulo, fuente, horas_atras=1, categoria="politica_chile", posicion=0, bajada="", url=None):
    """Atajo para crear artículos de prueba."""
    return {
        "titulo": titulo,
        "bajada": bajada,
        "url": url or f"https://{fuente.lower().replace(' ', '')}.cl/{abs(hash(titulo))}",
        "fuente": fuente,
        "categoria": categoria,
        "publicado": AHORA - timedelta(hours=horas_atras),
        "posicion": posicion,
    }


class TestTexto(unittest.TestCase):
    def test_normalizar_quita_tildes_mayusculas_y_palabras_vacias(self):
        self.assertEqual(ranking.normalizar("El Senado aprobó la Reforma de Pensiones"),
                         {"senado", "aprobo", "reforma", "pensiones"})

    def test_excluye_opinion_y_horoscopo(self):
        self.assertTrue(ranking.es_excluida(articulo("Opinión: el país que queremos", "Emol"), ["opinión"]))
        self.assertTrue(ranking.es_excluida(articulo("Tu horóscopo de hoy", "ADN"), ["horoscopo"]))
        self.assertFalse(ranking.es_excluida(articulo("Sismo en el norte", "ADN"), ["opinión"]))

    def test_excluye_por_seccion_con_palabras_completas(self):
        deporte = dict(articulo("Colo Colo gana", "ADN"), secciones=["CSD Colo Colo"])
        farandula = dict(articulo("Boda famosa", "BioBio"), secciones=["Dopamina", "noticias", "dopamina"])
        politica = dict(articulo("Nuevo ministro", "BioBio"), secciones=["Chile", "noticias", "nacional"])
        clubes = dict(articulo("Ley de clubes", "BioBio"), secciones=["clubes-deportivos-amateur"])
        secciones = ["club", "colo colo", "dopamina"]
        self.assertTrue(ranking.es_excluida(deporte, [], secciones))
        self.assertTrue(ranking.es_excluida(farandula, [], secciones))
        self.assertFalse(ranking.es_excluida(politica, [], secciones))
        self.assertFalse(ranking.es_excluida(clubes, [], secciones))  # 'club' no calza con 'clubes'


class TestDuplicados(unittest.TestCase):
    def test_similitud_extremos(self):
        self.assertEqual(ranking.similitud({"a", "b"}, {"a", "b"}), 1.0)
        self.assertEqual(ranking.similitud({"a"}, {"b"}), 0.0)
        self.assertEqual(ranking.similitud(set(), {"b"}), 0.0)

    def test_mismo_hecho_en_tres_medios_es_un_grupo(self):
        articulos = [
            articulo("Senado aprueba reforma de pensiones", "BioBioChile"),
            articulo("Senado aprueba la reforma de pensiones en general", "Cooperativa"),
            articulo("Reforma de pensiones: Senado aprueba proyecto", "La Tercera"),
            articulo("Xataka analiza el nuevo teléfono plegable", "Xataka", categoria="tecnologia"),
        ]
        grupos = ranking.agrupar_duplicados(articulos, CONFIG["umbral_duplicados"])
        self.assertEqual(sorted(len(g) for g in grupos), [1, 3])

    def test_dos_textos_identicos_siempre_se_agrupan(self):
        """Aunque todas las palabras sean comunes, el IDF nunca las deja en cero."""
        articulos = [articulo("Sube el dólar", "La Tercera"), articulo("Sube el dólar", "Diario Financiero")]
        self.assertEqual(len(ranking.agrupar_duplicados(articulos, CONFIG["umbral_duplicados"])), 1)

    def test_palabra_rara_pesa_mas_que_palabra_comun(self):
        """Compartir 'poduje' (raro) acerca más que compartir 'gobierno' (común)."""
        conjuntos = [{"gobierno", "poduje", "salida"}, {"gobierno", "poduje", "sucesor"},
                     {"gobierno", "presupuesto"}, {"gobierno", "pensiones"}, {"gobierno", "tarifas"}]
        idf = ranking.calcular_idf(conjuntos)
        self.assertGreater(idf["poduje"], idf["gobierno"])
        con_rara = ranking.similitud({"poduje", "salida"}, {"poduje", "sucesor"}, idf)
        con_comun = ranking.similitud({"gobierno", "salida"}, {"gobierno", "sucesor"}, idf)
        self.assertGreater(con_rara, con_comun)

    def test_temas_distintos_no_se_agrupan(self):
        articulos = [
            articulo("SpaceX y Tesla cancelan su fusión", "El País América", categoria="politica_mundo"),
            articulo("Aguas Andinas suspende captación del río Mapocho", "La Tercera"),
            articulo("Senado aprueba reforma de pensiones", "BioBioChile"),
        ]
        self.assertEqual(len(ranking.agrupar_duplicados(articulos, CONFIG["umbral_duplicados"])), 3)


class TestPuntaje(unittest.TestCase):
    def test_hecho_en_tres_medios_supera_a_uno_exclusivo(self):
        """Caso clave de la especificación."""
        grupo_tres = [articulo("Hecho A", m) for m in ("BioBioChile", "Cooperativa", "La Tercera")]
        grupo_uno = [articulo("Hecho B", "ADN Radio")]
        self.assertGreater(ranking.puntuar(grupo_tres, AHORA, CONFIG),
                           ranking.puntuar(grupo_uno, AHORA, CONFIG))

    def test_caso_clave_tambien_con_la_configuracion_real(self):
        """Si se ajustan los pesos en fuentes.yml, la regla debe seguir cumpliéndose."""
        with open(RAIZ / "scripts" / "fuentes.yml", encoding="utf-8") as f:
            config_real = yaml.safe_load(f)["ranking"]
        grupo_tres = [articulo("Hecho A", m) for m in ("BioBioChile", "Cooperativa", "La Tercera")]
        grupo_uno = [articulo("Hecho B", "ADN Radio")]
        self.assertGreater(ranking.puntuar(grupo_tres, AHORA, config_real),
                           ranking.puntuar(grupo_uno, AHORA, config_real))

    def test_el_mismo_medio_dos_veces_cuenta_como_uno(self):
        grupo = [articulo("Dólar sube", "La Tercera", categoria="economia_chile"),
                 articulo("Dólar sube", "La Tercera", categoria="politica_chile")]
        self.assertEqual(ranking.puntos_cobertura(grupo, CONFIG), 8)

    def test_recencia_baja_a_la_mitad_cada_6_horas(self):
        recien = ranking.puntos_recencia([articulo("X", "A", horas_atras=0)], AHORA, CONFIG)
        seis_horas = ranking.puntos_recencia([articulo("X", "A", horas_atras=6)], AHORA, CONFIG)
        self.assertAlmostEqual(recien, 35)
        self.assertAlmostEqual(seis_horas, 17.5)

    def test_puntaje_entre_0_y_100(self):
        grupo = [articulo("X", m, horas_atras=-1) for m in "ABCDEFG"]  # incluso con fecha futura
        self.assertEqual(ranking.puntuar(grupo, AHORA, CONFIG), 100)

    def test_portada_solo_primeros_5(self):
        self.assertEqual(ranking.puntos_portada([articulo("X", "A", posicion=4)], CONFIG), 10)
        self.assertEqual(ranking.puntos_portada([articulo("X", "A", posicion=5)], CONFIG), 0)


class TestNoticia(unittest.TestCase):
    def test_muestra_al_medio_que_publico_primero(self):
        grupo = [articulo("Versión tardía", "Cooperativa", horas_atras=1),
                 articulo("Versión temprana", "BioBioChile", horas_atras=3),
                 articulo("Otra", "La Tercera", horas_atras=2)]
        noticia = ranking.construir_noticia(grupo, 80)
        self.assertEqual(noticia["fuente"], "BioBioChile")
        self.assertEqual(noticia["titulo"], "Versión temprana")
        self.assertEqual(noticia["otras_fuentes"], ["La Tercera", "Cooperativa"])
        self.assertEqual(noticia["publicado"], "2026-12-07T18:00:00-03:00")


class TestElegir(unittest.TestCase):
    def test_diez_destacadas_y_maximo_cinco_por_categoria(self):
        noticias = []
        for i in range(8):
            noticias.append({"id": f"c{i}", "categoria": "politica_chile", "puntaje": 90 - i, "destacada": False})
        for i in range(8):
            noticias.append({"id": f"m{i}", "categoria": "politica_mundo", "puntaje": 50 - i, "destacada": False})
        elegidas = ranking.elegir(noticias, CONFIG)
        destacadas = [n for n in elegidas if n["destacada"]]
        self.assertEqual(len(destacadas), 10)
        self.assertEqual(sum(n["categoria"] == "politica_chile" for n in destacadas), 5)
        self.assertEqual(sum(n["categoria"] == "politica_mundo" for n in destacadas), 5)

    def test_proceso_completo_descarta_excluidas(self):
        articulos = [articulo("Columna de opinión sobre el Senado", "Emol"),
                     articulo("Sismo de magnitud 6 en Antofagasta", "BioBioChile")]
        noticias = ranking.rankear(articulos, AHORA, CONFIG, ["opinión"])
        self.assertEqual([n["fuente"] for n in noticias], ["BioBioChile"])


    def test_categoria_del_grupo_es_la_mas_repetida(self):
        grupo = [articulo("SpaceX y Tesla", "France 24", horas_atras=3, categoria="politica_mundo"),
                 articulo("SpaceX y Tesla", "El País", categoria="economia_mundo"),
                 articulo("SpaceX y Tesla", "Bloomberg Línea", categoria="economia_mundo")]
        self.assertEqual(ranking.categoria_del_grupo(grupo), "economia_mundo")

    def test_categoria_del_grupo_en_empate_gana_la_del_representante(self):
        grupo = [articulo("Hecho", "La Tercera", horas_atras=3, categoria="politica_chile"),
                 articulo("Hecho", "DF", categoria="economia_chile")]
        self.assertEqual(ranking.categoria_del_grupo(grupo), "politica_chile")

    def test_tiene_seccion_busca_palabras_completas(self):
        nota = articulo("Senado aprueba", "Cooperativa")
        nota["secciones"] = ["País", "noticias", "pais", "politica", "senado"]
        self.assertTrue(ranking.tiene_seccion(nota, ["política"]))
        self.assertFalse(ranking.tiene_seccion(nota, ["economia"]))

    def test_secciones_permitidas_salvan_al_cine_de_la_exclusion(self):
        estreno = articulo("Estreno de la semana", "SensaCine")
        estreno["secciones"] = ["Estrenos", "cine"]
        self.assertTrue(ranking.es_excluida(estreno, [], ["cine", "gente"]))
        estreno["secciones_permitidas"] = ["cine"]
        self.assertFalse(ranking.es_excluida(estreno, [], ["cine", "gente"]))
        estreno["secciones"] = ["Gente"]  # la farándula sigue fuera
        self.assertTrue(ranking.es_excluida(estreno, [], ["cine", "gente"]))


if __name__ == "__main__":
    unittest.main()

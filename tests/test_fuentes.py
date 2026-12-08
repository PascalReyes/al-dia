"""Tests de los filtros por feed de fetch_news (sin red)."""
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import fetch_news  # noqa: E402


def nota(url, secciones, categoria="tecnologia"):
    return {"url": url, "secciones": secciones, "categoria": categoria, "titulo": "X"}


class TestFiltrosPorFeed(unittest.TestCase):
    def test_solo_secciones_deja_pasar_solo_esas(self):
        fuente = {"solo_secciones": ["politica", "gobierno"]}
        self.assertTrue(fetch_news.es_de_esta_fuente(nota("u", ["pais", "gobierno", "gabinete"]), fuente))
        self.assertFalse(fetch_news.es_de_esta_fuente(nota("u", ["pais", "policial"]), fuente))

    def test_sin_secciones_descarta_esas(self):
        fuente = {"sin_secciones": ["internacional", "df sud"]}
        self.assertFalse(fetch_news.es_de_esta_fuente(nota("u", ["Internacional", "economia"]), fuente))
        self.assertFalse(fetch_news.es_de_esta_fuente(nota("u", ["DF SUD", "df-sud"]), fuente))
        self.assertTrue(fetch_news.es_de_esta_fuente(nota("u", ["Empresas", "mineria"]), fuente))

    def test_sin_palabras_descarta_por_titular(self):
        fuente = {"sin_palabras": ["bitcoin"]}
        cripto = dict(nota("u", ["Mercados"]), titulo="El bitcoin rebota un 10%")
        self.assertFalse(fetch_news.es_de_esta_fuente(cripto, fuente))
        self.assertTrue(fetch_news.es_de_esta_fuente(nota("u", ["Mercados"]), fuente))

    def test_sin_filtros_pasa_todo(self):
        self.assertTrue(fetch_news.es_de_esta_fuente(nota("u", ["lo que sea"]), {}))

    def test_enlace_repetido_queda_el_feed_mas_especifico(self):
        general = nota("https://xataka.com/a?utm=1", [], "tecnologia")
        especifico = nota("https://xataka.com/a", [], "ia")
        self.assertEqual(fetch_news.quitar_repetidos([general, especifico]), [especifico])


if __name__ == "__main__":
    unittest.main()

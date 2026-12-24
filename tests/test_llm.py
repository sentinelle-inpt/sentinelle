"""Tests de radar/ia/llm.py avec client Gemini mocké."""
from __future__ import annotations

import json
import unittest

from radar.ia.llm import ClientGemini, definir_profil, convertir_nombre, normaliser_valeurs, analyser, expliquer_alerte


class ClientMock:
    def __init__(self, texte=None):
        self.texte = texte
        self.appels = []

    def generer(self, prompt):
        self.appels.append(prompt)
        return self.texte or ""


class TestDefinirProfil(unittest.TestCase):
    def test_avec_ia(self):
        client = ClientMock('{"secteur": "telecom", "entite": "forfait", "indicateurs": [{"nom": "prix", "unite": "EUR", "sens": "baisse"}], "dimensions": ["concurrent"], "indicateur_alerte": "prix"}')
        profile = definir_profil(client, "forfaits", "comparer", ["mobile"])
        self.assertEqual(profile["secteur"], "telecom")
        self.assertEqual(profile["entite"], "forfait")
        self.assertEqual(profile["indicateur_alerte"], "prix")

    def test_sans_ia_fallback(self):
        client = ClientMock(None)
        profile = definir_profil(client, "forfaits", "comparer", ["prix mobile", "data"])
        self.assertEqual(profile["entite"], "ligne")
        self.assertTrue(any(i["nom"] in ("prix mobile", "data") for i in profile["indicateurs"]))
        self.assertIsNotNone(profile["indicateur_alerte"])


class TestConvertirNombre(unittest.TestCase):
    def test_nombre_pur(self):
        self.assertEqual(convertir_nombre("12,5"), 12.5)
        self.assertEqual(convertir_nombre(10), 10.0)

    def test_unites(self):
        self.assertEqual(convertir_nombre("1,5 M"), 1_500_000.0)
        self.assertEqual(convertir_nombre("2 k"), 2_000.0)
        self.assertEqual(convertir_nombre("50 %"), 0.5)
        self.assertEqual(convertir_nombre("2h30"), 150.0)

    def test_devise(self):
        self.assertEqual(convertir_nombre("1 200 €"), 1200.0)

    def test_inconnu(self):
        self.assertIsNone(convertir_nombre("NC"))
        self.assertIsNone(convertir_nombre(""))


class TestNormaliserValeurs(unittest.TestCase):
    def test_regles_seulement(self):
        profile = {"indicateurs": [{"nom": "prix", "unite": "EUR", "sens": "baisse"}]}
        out = normaliser_valeurs(profile, {"prix": "10 €"}, None)
        self.assertEqual(out["prix"], 10.0)

    def test_appel_ia_pour_non_parse(self):
        class C:
            def generer(self, prompt):
                return '{"prix": 99}'
        profile = {"indicateurs": [{"nom": "prix", "unite": "EUR", "sens": "baisse"}]}
        out = normaliser_valeurs(profile, {"prix": "quatre-vingt-dix-neuf"}, C())
        self.assertEqual(out["prix"], 99.0)


class TestAnalyser(unittest.TestCase):
    def test_comparaison(self):
        profile = {"indicateurs": [{"nom": "prix", "unite": "EUR", "sens": "baisse"}]}
        faits = [
            {"source": "A", "prix": 10.0},
            {"source": "B", "prix": 20.0},
            {"source": "C", "prix": 30.0},
        ]
        res = analyser(profile, faits, None)
        self.assertEqual(res["comparaison"]["prix"]["min"], 10.0)
        self.assertEqual(res["comparaison"]["prix"]["max"], 30.0)


class TestExpliquerAlerte(unittest.TestCase):
    def test_sans_passage(self):
        client = ClientMock("explication IA")
        def retrouver(q, s): return []
        a = {"indicateur": "prix", "sources": []}
        self.assertEqual(expliquer_alerte(a, client, retrouver), "explication IA")

    def test_fallback_citation(self):
        class C:
            def generer(self, prompt):
                raise RuntimeError("panne IA")
        def retrouver(q, s): return ["le prix est élevé chez X"]
        a = {"indicateur": "prix", "sources": ["x"]}
        self.assertEqual(expliquer_alerte(a, C(), retrouver), "Alerte sur prix: « le prix est élevé chez X »")


if __name__ == "__main__":
    unittest.main()

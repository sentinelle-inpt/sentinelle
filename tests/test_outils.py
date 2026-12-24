"""Tests de app/outils.py."""
from __future__ import annotations

import unittest

from app.outils import (
    indicateur_cle,
    indicateur_cle_avec_fallback,
    unite_de,
    sens_de,
    evolution,
    est_alerte,
    moyenne_par_site,
)

PROFILE = {
    "secteur": "telecom",
    "entite": "forfait",
    "indicateurs": [
        {"nom": "prix", "unite": "EUR", "sens": "baisse"},
        {"nom": "data", "unite": "Go", "sens": "hausse"},
    ],
    "indicateur_alerte": "prix",
    "dimensions": ["concurrent"],
}


class TestOutils(unittest.TestCase):
    def test_indicateur_cle(self):
        self.assertEqual(indicateur_cle(PROFILE), "prix")

    def test_unite_et_sens(self):
        self.assertEqual(unite_de(PROFILE, "prix"), "EUR")
        self.assertEqual(sens_de(PROFILE, "prix"), "baisse")
        self.assertEqual(sens_de(PROFILE, "data"), "hausse")

    def test_evolution_favorable_baisse(self):
        r = evolution(80, 100, sens="baisse")
        self.assertEqual(r["direction"], "baisse")
        self.assertTrue(r["favorable"])
        r = evolution(120, 100, sens="baisse")
        self.assertFalse(r["favorable"])

    def test_est_alerte(self):
        self.assertTrue(est_alerte(150, 100, sens="hausse"))
        self.assertFalse(est_alerte(110, 100, sens="hausse"))

    def test_fallback(self):
        profile_sans_alerte = dict(PROFILE)
        profile_sans_alerte.pop("indicateur_alerte")
        self.assertEqual(indicateur_cle_avec_fallback(profile_sans_alerte), "prix")

    def test_moyenne_par_site(self):
        faits = [
            {"site": "A", "prix": 10.0},
            {"site": "A", "prix": 20.0},
            {"site": "B", "prix": 30.0},
        ]
        self.assertEqual(moyenne_par_site(faits, "prix"), {"A": 15.0, "B": 30.0})


if __name__ == "__main__":
    unittest.main()

"""Tests de radar/stockage/database.py (DuckDB en mémoire)."""
from __future__ import annotations

import json
import unittest

try:
    import duckdb  # noqa: F401
    HAS_DUCKDB = True
except Exception:  # pragma: no cover
    HAS_DUCKDB = False

try:
    from radar.stockage.database import get_conn, ensure_schema, save_profil, save_analyse, get_session
except Exception:  # pragma: no cover
    HAS_DUCKDB = False


@unittest.skipIf(not HAS_DUCKDB, "duckdb non installé")
class TestDatabase(unittest.TestCase):
    def setUp(self):
        if not HAS_DUCKDB:
            self.skipTest("duckdb non installé")
        self.conn = get_conn(":memory:")
        ensure_schema(self.conn)

    def test_colonnes_json_ajoutees(self):
        self.conn.execute("INSERT INTO sessions_scraping (id, sujet) VALUES (1, 'telecom')")
        cols = {r[0] for r in self.conn.execute("SELECT column_name FROM information_schema.columns WHERE table_name='sessions_scraping'").fetchall()}
        self.assertIn("profil_json", cols)
        self.assertIn("analyse_json", cols)

    def test_save_profil_et_analyse(self):
        profil = {"secteur": "telecom", "entite": "forfait", "indicateurs": [], "indicateur_alerte": None}
        save_profil(self.conn, 1, profil)
        analyse = {"comparaison": {}, "outliers": [], "swot": None}
        save_analyse(self.conn, 1, analyse)
        s = get_session(self.conn, 1)
        self.assertIsNotNone(s)
        self.assertEqual(s["profil_json"]["secteur"], "telecom")
        self.assertEqual(s["analyse_json"]["swot"], None)
        self.assertEqual(json.loads(json.dumps(s["profil_json"])), profil)


if __name__ == "__main__":
    unittest.main()

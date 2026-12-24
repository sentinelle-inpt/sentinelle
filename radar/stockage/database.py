"""Stockage : sessions_scraping avec colonnes JSON profil et analyse."""
from __future__ import annotations

import json
from typing import Any

try:  # pragma: no cover - duckdb optional à l'import
    import duckdb
except Exception:  # pragma: no cover
    duckdb = None  # type: ignore


def get_conn(chemin: str = ":memory:") -> Any:
    if duckdb is None:  # pragma: no cover
        raise RuntimeError("duckdb n'est pas installé")
    return duckdb.connect(chemin)


def ensure_schema(conn: Any) -> None:
    """Crée sessions_scraping et ajoute les colonnes JSON si absentes."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions_scraping (
            id INTEGER PRIMARY KEY,
            sujet VARCHAR,
            objectif VARCHAR,
            mots_clés VARCHAR[],
            created_at TIMESTAMP DEFAULT now()
        )
        """
    )
    colonnes = {row[0] for row in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_name='sessions_scraping'").fetchall()}
    if "profil_json" not in colonnes:
        conn.execute("ALTER TABLE sessions_scraping ADD COLUMN profil_json JSON")
    if "analyse_json" not in colonnes:
        conn.execute("ALTER TABLE sessions_scraping ADD COLUMN analyse_json JSON")


def save_profil(conn: Any, session_id: int, profil: dict) -> None:
    conn.execute(
        "UPDATE sessions_scraping SET profil_json = ? WHERE id = ?",
        [json.dumps(profil, ensure_ascii=False), session_id],
    )


def save_analyse(conn: Any, session_id: int, analyse: dict) -> None:
    conn.execute(
        "UPDATE sessions_scraping SET analyse_json = ? WHERE id = ?",
        [json.dumps(analyse, ensure_ascii=False), session_id],
    )


def get_session(conn: Any, session_id: int) -> dict | None:
    row = conn.execute(
        "SELECT id, sujet, objectif, profil_json, analyse_json FROM sessions_scraping WHERE id = ?",
        [session_id],
    ).fetchone()
    if not row:
        return None
    return {
        "id": row[0],
        "sujet": row[1],
        "objectif": row[2],
        "profil_json": json.loads(row[3]) if row[3] else None,
        "analyse_json": json.loads(row[4]) if row[4] else None,
    }

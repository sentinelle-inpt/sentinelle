"""Tableaux : agrégation des faits bruts en faits calculés."""
from __future__ import annotations


def rassembler(tableaux: list[dict]) -> list[dict]:
    """Aplatit les tableaux collectés en une liste de faits (lignes normalisées)."""
    faits: list[dict] = []
    for t in tableaux:
        source = t.get("source", "inconnu")
        for ligne in t.get("lignes", []):
            f = dict(ligne)
            f["source"] = source
            faits.append(f)
    return faits

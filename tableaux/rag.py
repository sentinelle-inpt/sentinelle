"""Tableaux : recherche de passages sources (RAG légère)."""
from __future__ import annotations


def retrouver(query: str, sources: list[str] | None = None) -> list[str]:
    """Retourne les passages textuels pertinents pour une requête donnée.

    Implémentation minimale (correspondance de mots-clés) à remplacer par un
    index vectoriel si nécessaire. Ne retourne jamais de passage inventé.
    """
    passages: list[str] = []
    pool = sources or []
    mots = [m for m in query.lower().split() if len(m) > 2]
    for p in pool:
        pl = p.lower()
        if any(m in pl for m in mots):
            passages.append(p)
    return passages[:5]

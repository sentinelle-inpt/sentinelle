"""Tableaux : détection des chiffres non vérifiés."""
from __future__ import annotations


def chiffres_non_verifies(faits: list[dict]) -> list[dict]:
    """Liste des faits dont un chiffre manque ou est marqué à vérifier."""
    non_verifies: list[dict] = []
    for f in faits:
        for cle, v in f.items():
            if v is None or v == "à vérifier" or v == "":
                non_verifies.append({"fait": f, "champ": cle, "valeur": v})
    return non_verifies

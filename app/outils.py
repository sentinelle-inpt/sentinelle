"""Helpers de métriques génériques pilotés par le profil d'étude.

Remplace les anciens helpers centrés sur le prix (colonne_prix, Prix moyen...).
Tous les calculs s'appuient sur indicateur_cle / indicateur_alerte du profil ;
l'ancienne heuristique prix est conservée comme fallback.
"""
from __future__ import annotations

from typing import Any


def indicateur_cle(profile: dict) -> str:
    """Nom de l'indicateur clé : indicateur_alerte, sinon le premier indicateur."""
    if profile.get("indicateur_alerte"):
        return profile["indicateur_alerte"]
    indicateurs = profile.get("indicateurs", [])
    if indicateurs:
        return indicateurs[0].get("nom", "")
    return ""


def unite_de(profile: dict, nom: str) -> str:
    for i in profile.get("indicateurs", []):
        if i.get("nom") == nom:
            return i.get("unite", "")
    return ""


def sens_de(profile: dict, nom: str) -> str:
    for i in profile.get("indicateurs", []):
        if i.get("nom") == nom:
            return i.get("sens", "hausse")
    return "hausse"


def _fallback_indicateur(profile: dict) -> str:
    """Ancienne heuristique : toute colonne contenant prix/cout/tarif."""
    for i in profile.get("indicateurs", []):
        cl = i.get("nom", "").lower()
        if any(m in cl for m in ("prix", "cout", "tarif", "frais", "montant")):
            return i.get("nom", "")
    return indicateur_cle(profile)


def indicateur_cle_avec_fallback(profile: dict) -> str:
    cle = indicateur_cle(profile)
    return cle or _fallback_indicateur(profile)


def evolution(actuel: float | None, precedent: float | None, sens: str = "hausse") -> dict:
    """Évolution entre deux valeurs. Retourne variation %, sens et si c'est favorable."""
    if actuel is None or precedent is None or precedent == 0:
        return {"variation": None, "direction": "inconnu", "favorable": None}
    variation = (actuel - precedent) / abs(precedent) * 100
    if sens == "hausse":
        favorable = variation >= 0
        direction = "hausse" if variation > 0 else ("baisse" if variation < 0 else "stable")
    else:
        favorable = variation <= 0
        direction = "baisse" if variation < 0 else ("hausse" if variation > 0 else "stable")
    return {"variation": round(variation, 2), "direction": direction, "favorable": favorable}


def est_alerte(valeur: float | None, reference: float | None, sens: str = "hausse") -> bool:
    if valeur is None or reference is None:
        return False
    if sens == "hausse":
        return valeur > reference * 1.2
    return valeur < reference * 0.8


def moyenne_par_site(tableaux: list[dict], indicateur: str) -> dict[str, float]:
    """Moyenne d'un indicateur groupée par site (clé 'site' dans chaque ligne)."""
    sommes: dict[str, float] = {}
    counts: dict[str, int] = {}
    for ligne in tableaux:
        site = ligne.get("site", "inconnu")
        v = ligne.get(indicateur)
        if isinstance(v, (int, float)):
            sommes[site] = sommes.get(site, 0) + float(v)
            counts[site] = counts.get(site, 0) + 1
    return {s: round(sommes[s] / counts[s], 4) for s in sommes}

"""Point d'entrée du radar : profil, collecte, normalisation, analyse, alertes."""
from __future__ import annotations

import argparse
import json
from typing import Any

from radar.ia.llm import ClientGemini, definir_profil, normaliser_valeurs, analyser, expliquer_alerte
from radar.stockage.database import ensure_schema, get_conn, save_profil, save_analyse


def collecter_sources(sujet: str, mots_cles: list[str]) -> list[dict]:
    """Placeholder de collecte : à brancher sur les connecteurs existants."""
    return []


def rassembler_faits(bruts: list[dict], profile: dict) -> list[dict]:
    """Construit les faits (normalisés) à partir des bruts."""
    return []


def alerte_sur(profile: dict, faits: list[dict]) -> list[dict]:
    """Détecte les alertes selon indicateur_alerte et sa direction favorable."""
    alertes: list[dict] = []
    nom = profile.get("indicateur_alerte")
    if not nom:
        return alertes
    sens = "hausse"
    for i in profile.get("indicateurs", []):
        if i.get("nom") == nom:
            sens = i.get("sens", "hausse")
    valeurs = [f.get(nom) for f in faits if isinstance(f.get(nom), (int, float))]
    if not valeurs:
        return alertes
    moyenne = sum(valeurs) / len(valeurs)
    for f in faits:
        v = f.get(nom)
        if not isinstance(v, (int, float)):
            continue
        declenche = v > moyenne * 1.2 if sens == "hausse" else v < moyenne * 0.8
        if declenche:
            alertes.append(
                {
                    "indicateur": nom,
                    "valeur": v,
                    "seuil": round(moyenne, 4),
                    "sens": sens,
                    "source": f.get("source"),
                    "sources": [f.get("source")] if f.get("source") else [],
                }
            )
    return alertes


def main() -> None:
    parser = argparse.ArgumentParser(description="Radar de veille concurrentielle")
    parser.add_argument("--sujet", required=True)
    parser.add_argument("--objectif", default="")
    parser.add_argument("--mots-cles", nargs="*", default=[])
    parser.add_argument("--session-id", type=int, default=1)
    parser.add_argument("--sans-analyse-ia", action="store_true")
    args = parser.parse_args()

    client = ClientGemini()

    # 1. Étape schéma / profil
    profile = definir_profil(client, args.sujet, args.objectif, args.mots_cles)

    conn = get_conn()
    ensure_schema(conn)
    conn.execute(
        "INSERT INTO sessions_scraping (id, sujet, objectif, mots_clés) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (id) DO UPDATE SET sujet=excluded.sujet, objectif=excluded.objectif",
        [args.session_id, args.sujet, args.objectif, args.mots_cles],
    )
    # Sauvegarde du profil juste après définition du schéma
    save_profil(conn, args.session_id, profile)

    # 2. Collecte + normalisation des faits
    bruts = collecter_sources(args.sujet, args.mots_cles)
    faits = rassembler_faits(bruts, profile)
    for f in faits:
        colonnes = {i.get("nom") for i in profile.get("indicateurs", [])}
        valeurs = {k: str(f.get(k)) for k in colonnes if k in f}
        normalisees = normaliser_valeurs(profile, valeurs, client)
        f.update(normalisees)

    # 3. Analyse post-collection (non bloquante, désactivable)
    analyse = None
    if not args.sans_analyse_ia:
        try:
            analyse = analyser(profile, faits, client)
        except Exception:
            analyse = {"comparaison": {}, "outliers": [], "swot": None}
        if analyse is not None:
            save_analyse(conn, args.session_id, analyse)

    # 4. Alertes + explications (non bloquantes)
    alertes = alerte_sur(profile, faits)
    from tableaux.rag import retrouver  # import local pour éviter le cycle

    for a in alertes:
        try:
            a["explication"] = expliquer_alerte(a, client, retrouver)
        except Exception:
            a["explication"] = f"Alerte sur {a.get('indicateur')} à vérifier."

    print(json.dumps({"profile": profile, "faits": faits, "analyse": analyse, "alertes": alertes}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

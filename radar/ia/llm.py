"""IA : profil d'étude, normalisation de valeurs et analyse (Gemini uniquement).

Le client Gemini est injecté (paramètre ``client``) pour rester testable avec un
mock. Aucun SQL n'est jamais généré par l'IA.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any


class ClientGemini:
    def __init__(self, api_key: str | None = None, model: str = "gemini-2.5-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = model
        self._genai: Any = None

    def _client(self):
        if self._genai is None:
            import google.generativeai as genai  # type: ignore

            genai.configure(api_key=self.api_key)
            self._genai = genai
        return self._genai

    def generer(self, prompt: str) -> str:
        genai = self._client()
        model = genai.GenerativeModel(self.model)
        reponse = model.generate_content(prompt)
        return reponse.text or ""


def _extraire_json(texte: str) -> dict:
    texte = texte.strip()
    if texte.startswith("```"):
        texte = re.sub(r"^```(?:json)?\n?", "", texte, count=1)
        if texte.endswith("```"):
            texte = texte[:-3]
    debut = texte.find("{")
    fin = texte.rfind("}")
    if debut == -1 or fin == -1 or fin < debut:
        raise ValueError("aucun objet JSON trouvé dans la réponse IA")
    return json.loads(texte[debut : fin + 1])


def profil_par_schema(colonnes: list[str]) -> dict:
    """Fallback sans IA : dérive le profil du schéma de la table."""
    indicateurs: list[dict] = []
    for c in colonnes:
        cl = c.lower()
        unite = ""
        sens = "hausse"
        if any(m in cl for m in ("prix", "cout", "tarif", "frais", "montant", "facture")):
            unite = "devise"
            sens = "baisse"
        elif any(m in cl for m in ("note", "score", "avis", "rating", "satisfaction")):
            unite = "/5"
            sens = "hausse"
        elif any(m in cl for m in ("duree", "delai", "temps", "minute", "heure")):
            unite = "minutes"
            sens = "baisse"
        elif any(m in cl for m in ("pourcent", "%", "taux", "marge")):
            unite = "%"
            sens = "hausse"
        indicateurs.append({"nom": c, "unite": unite, "sens": sens})
    return {
        "secteur": "inconnu",
        "entite": "ligne",
        "indicateurs": indicateurs,
        "dimensions": ["concurrent", "categorie", "region", "date"],
        "indicateur_alerte": indicateurs[0]["nom"] if indicateurs else None,
    }


def definir_profil(client, sujet: str, objectif: str, mots_cles: list[str]) -> dict:
    """Construit le profil d'étude via Gemini, avec fallback sur le schéma."""
    prompt = (
        "Tu définis un profil d'étude de veille concurrentielle. "
        "Réponds UNIQUEMENT avec un objet JSON, sans texte autour.\n"
        f"Sujet: {sujet}\nObjectif: {objectif}\nMots-clés: {', '.join(mots_cles)}\n\n"
        "Champs attendus :\n"
        "- secteur : domaine d'activité (str)\n"
        "- entite : ce qu'est une ligne du tableau (str, ex. 'forfait mobile', 'abonnement')\n"
        "- indicateurs : liste de {nom, unite, sens} où sens est 'hausse' ou 'baisse'\n"
        "- dimensions : liste parmi concurrent, categorie, region, date\n"
        "- indicateur_alerte : nom de l'indicateur surveillé pour les alertes, ou null"
    )
    try:
        texte = client.generer(prompt)
        return _extraire_json(texte)
    except Exception:
        return profil_par_schema(mots_cles)


_UNITE_MULT = {
    "k": 1_000,
    "m": 1_000_000,
    "md": 1_000_000_000,
    "milliard": 1_000_000_000,
    "%": 0.01,
    "pourcent": 0.01,
    "pourcentage": 0.01,
}


def convertir_nombre(valeur: str | int | float | None) -> float | None:
    """Règles uniquement : convertit unité, devise, pourcentage, durée en nombre."""
    if valeur is None:
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)
    texte = str(valeur).strip()
    if not texte:
        return None
    nettoye = texte.lower()
    nettoye = nettoye.replace("\u00a0", "").replace(" ", "")
    nettoye = nettoye.replace("€", "").replace("$", "").replace("£", "")
    nettoye = nettoye.replace("eur", "").replace("usd", "").replace("gbp", "")
    nettoye = nettoye.replace(",", ".")
    mult = 1.0
    for suf, m in _UNITE_MULT.items():
        if nettoye.endswith(suf):
            nettoye = nettoye[: -len(suf)]
            mult = m
            break
    if "h" in nettoye:
        parties = nettoye.split("h")
        try:
            heures = float(parties[0]) if parties[0] else 0.0
            minutes = float(parties[1].replace("min", "").replace("mn", "")) if len(parties) > 1 and parties[1] else 0.0
            return (heures * 60 + minutes) * mult
        except Exception:
            return None
    nettoye = nettoye.replace("min", "").replace("mn", "")
    nettoye = nettoye.replace("j", "*1440").replace("jour", "*1440")
    try:
        return eval(nettoye, {"__builtins__": {}}, {}) * mult  # noqa: S307
    except Exception:
        try:
            return float(nettoye) * mult
        except Exception:
            return None


def normaliser_valeurs(
    profile: dict, valeurs: dict[str, str], client
) -> dict[str, float | None]:
    """Règles d'abord ; un seul appel Gemini groupé pour les valeurs non parsées."""
    out: dict[str, float | None] = {}
    a_traiter: dict[str, str] = {}
    for nom, brut in valeurs.items():
        n = convertir_nombre(brut)
        out[nom] = n
        if n is None:
            a_traiter[nom] = brut
    if a_traiter and client is not None:
        items = "\n".join(f"- {k}: {v}" for k, v in a_traiter.items())
        prompt = (
            "Convertis chaque valeur ci-dessous en un nombre décimal. "
            "Réponds UNIQUEMENT avec un objet JSON {nom: nombre ou null}.\n" + items
        )
        try:
            partie = _extraire_json(client.generer(prompt))
            for k, v in partie.items():
                if k in out and out[k] is None:
                    out[k] = float(v) if v is not None else None
        except Exception:
            pass
    return out


def _sens(profile: dict, nom: str) -> str:
    for i in profile.get("indicateurs", []):
        if i.get("nom") == nom:
            return i.get("sens", "hausse")
    return "hausse"


def analyser(profile: dict, faits: list[dict], client) -> dict:
    """Analyse post-collection à partir des faits calculés uniquement."""
    indicateurs = [i.get("nom") for i in profile.get("indicateurs", [])]
    comparaison: dict[str, dict] = {}
    outliers: list[dict] = []
    for ind in indicateurs:
        vals: list[tuple[dict, float]] = []
        for f in faits:
            v = f.get(ind)
            if isinstance(v, (int, float)):
                vals.append((f, float(v)))
        if not vals:
            continue
        vals.sort(key=lambda x: x[1])
        moyenne = sum(v for _, v in vals) / len(vals)
        ecart_max = max(v for _, v in vals) - min(v for _, v in vals)
        comparaison[ind] = {
            "min": vals[0][1],
            "max": vals[-1][1],
            "moyenne": round(moyenne, 4),
            "best": vals[-1][0] if _sens(profile, ind) == "hausse" else vals[0][0],
        }
        if len(vals) >= 3 and ecart_max > 0:
            seuils = ecart_max * 0.7
            for f, v in vals:
                if abs(v - moyenne) > seuils:
                    outliers.append(
                        {
                            "indicateur": ind,
                            "valeur": v,
                            "source": f.get("source"),
                            "statut": "à vérifier",
                        }
                    )
    swot: dict | None = None
    if client is not None:
        try:
            prompt = (
                "À partir des faits JSON ci-dessous, écris un SWOT très court pour "
                "l'entité étudiée. Réponds UNIQUEMENT avec un objet JSON "
                "{forces, faiblesses, opportunites, menaces}.\n"
                + json.dumps(faits, ensure_ascii=False)
            )
            swot = _extraire_json(client.generer(prompt))
        except Exception:
            swot = None
    return {"comparaison": comparaison, "outliers": outliers, "swot": swot}


def expliquer_alerte(alerte: dict, client, retrouver) -> str:
    """Une ou deux phrases en français citant les passages de tableaux/rag.retrouver."""
    passages = retrouver(alerte.get("indicateur", ""), alerte.get("sources", [])) or []
    cite = " ".join(f"« {p} »" for p in passages[:2])
    if client is not None:
        try:
            prompt = (
                "Explique en une ou deux phrases en français pourquoi cette alerte se "
                "déclenche, en citant les passages pertinents. Ne jamais inventer de "
                "chiffres.\n"
                f"Alerte: {json.dumps(alerte, ensure_ascii=False)}\n"
                f"Passages: {cite}"
            )
            return client.generer(prompt).strip()
        except Exception:
            pass
    if cite:
        return f"Alerte sur {alerte.get('indicateur')}: {cite}"
    return f"Alerte sur {alerte.get('indicateur')} à vérifier (chiffre absent des données)."

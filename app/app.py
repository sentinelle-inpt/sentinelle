"""Interface Streamlit : profil d'étude, synthèse d'analyse, modèles et réglages."""
from __future__ import annotations

import os
import json

import streamlit as st

try:
    from app.outils import indicateur_cle_avec_fallback, unite_de, sens_de, moyenne_par_site, evolution
    from radar.ia.llm import ClientGemini, definir_profil
    from radar.stockage.database import get_conn, ensure_schema, get_session
    from tableaux.rag import retrouver
except Exception:  # exécution isolée du fichier
    indicateur_cle_avec_fallback = None  # type: ignore
    unite_de = None  # type: ignore
    sens_de = None  # type: ignore
    moyenne_par_site = None  # type: ignore
    evolution = None  # type: ignore
    ClientGemini = None  # type: ignore
    definir_profil = None  # type: ignore
    get_conn = None  # type: ignore
    ensure_schema = None  # type: ignore
    get_session = None  # type: ignore
    retrouver = None  # type: ignore

TEMPLATES = [
    {
        "nom": "Forfaits mobiles (télécom)",
        "sujet": "Forfaits mobile et box Internet",
        "objectif": "Comparer les offres et détecter les hausses de tarif",
        "mots_cles": ["forfait mobile", "box internet", "data", "engagement", "prix"],
    },
    {
        "nom": "Frais bancaires",
        "sujet": "Comptes courants et cartes bancaires",
        "objectif": "Surveiller les frais de tenue de compte et les commissions",
        "mots_cles": ["frais bancaires", "tenue de compte", "carte bancaire", "agios", "virement"],
    },
    {
        "nom": "Notes d'hôtels",
        "sujet": "Hôtellerie et hébergement",
        "objectif": "Comparer les notes clients et les tarifs moyens par nuit",
        "mots_cles": ["hôtel", "note client", "nuit", "petit-déjeuner", "emplacement"],
    },
    {
        "nom": "Prix SaaS",
        "sujet": "Abonnements logiciels (SaaS)",
        "objectif": "Comparer les plans tarifaires et les fonctionnalités incluses",
        "mots_cles": ["SaaS", "abonnement", "plan", "utilisateur", "mensuel", "annuel"],
    },
    {
        "nom": "Réputation de marque (presse)",
        "sujet": "Couverture presse et réputation de marque",
        "objectif": "Suivre le sentiment et les mentions dans la presse",
        "mots_cles": ["marque", "presse", "mention", "sentiment", "communiqué"],
    },
    {
        "nom": "Nouveaux concurrents B2B",
        "sujet": "Concurrence B2B et appels d'offres",
        "objectif": "Détecter les nouveaux entrants et leurs offres",
        "mots_cles": ["B2B", "concurrent", "appel d'offres", "service", "contrat"],
    },
]


def _cle_configurée(nom_env: str) -> bool:
    return bool(os.getenv(nom_env))


def page_etude():
    st.header("Étude")
    with st.form("form_etude"):
        sujet = st.text_input("Sujet de l'étude")
        objectif = st.text_area("Objectif", value="Comparer les offres du marché")
        mots_cles = st.text_input("Mots-clés (séparés par des virgules)", value="")
        bouton = st.form_submit_button("Définir le profil")
    if bouton and sujet and definir_profil:
        client = ClientGemini()
        profile = definir_profil(client, sujet, objectif, [m.strip() for m in mots_cles.split(",") if m.strip()])
        st.session_state["profile"] = profile
        st.session_state["sujet"] = sujet
        st.success("Profil défini.")

    profile = st.session_state.get("profile")
    if not profile:
        return

    # Carte de profil
    with st.container():
        st.subheader("Profil de l'étude")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Secteur :** {profile.get('secteur', '—')}")
            st.markdown(f"**Entité (une ligne) :** {profile.get('entite', '—')}")
        with col2:
            st.markdown(f"**Indicateur d'alerte :** {profile.get('indicateur_alerte', '—')}")
            st.markdown(f"**Dimensions :** {', '.join(profile.get('dimensions', []))}")

    # Onglets
    tab_synthese, tab_donnees = st.tabs(["Synthèse", "Données"])

    with tab_synthese:
        st.subheader("Synthèse")
        session = st.session_state.get("session")
        analyse = None
        if session and get_session:
            try:
                s = get_session(session, 1)
                if s:
                    analyse = s.get("analyse_json")
            except Exception:
                analyse = None
        if not analyse:
            analyse = st.session_state.get("analyse", {})

        if not analyse:
            st.info("Aucune analyse disponible. Lancez une collecte d'abord.")
        else:
            comparaison = analyse.get("comparaison", {})
            if comparaison:
                st.markdown("### Comparaison par indicateur")
                for ind, stats in comparaison.items():
                    u = unite_de(profile, ind) if unite_de else ""
                    st.write(f"**{ind}** ({u}) : min {stats.get('min')}, max {stats.get('max')}, moyenne {stats.get('moyenne')}")
            outliers = analyse.get("outliers", [])
            if outliers:
                st.markdown("### Valeurs aberrantes")
                for o in outliers:
                    st.warning(f"{o.get('indicateur')} = {o.get('valeur')} (source : {o.get('source')}) — {o.get('statut', 'à vérifier')}")
            swot = analyse.get("swot")
            if swot:
                st.markdown("### SWOT")
                colf, colfa = st.columns(2)
                with colf:
                    st.markdown("**Forces :** " + ", ".join(swot.get("forces", [])))
                    st.markdown("**Opportunités :** " + ", ".join(swot.get("opportunites", swot.get("opportunities", []))))
                with colfa:
                    st.markdown("**Faiblesses :** " + ", ".join(swot.get("faiblesses", [])))
                    st.markdown("**Menaces :** " + ", ".join(swot.get("menaces", [])))
            # Alertes avec explications
            alertes = st.session_state.get("alertes", [])
            if alertes:
                st.markdown("### Alertes")
                for a in alertes:
                    st.error(f"Alerte sur {a.get('indicateur')} : {a.get('valeur')}")
                    if a.get("explication"):
                        st.caption(a["explication"])

    with tab_donnees:
        st.subheader("Données collectées")
        faits = st.session_state.get("faits", [])
        cle = indicateur_cle_avec_fallback(profile) if indicateur_cle_avec_fallback else ""
        if cle and moyenne_par_site and faits:
            st.markdown(f"### Indicateur clé moyen par site ({cle})")
            moyennes = moyenne_par_site(faits, cle)
            u = unite_de(profile, cle) if unite_de else ""
            for site, moy in moyennes.items():
                st.write(f"{site} : {moy} {u}".strip())
        st.dataframe(faits)


def page_templates():
    st.header("Modèles d'études")
    for t in TEMPLATES:
        with st.expander(t["nom"]):
            st.write(f"**Sujet :** {t['sujet']}")
            st.write(f"**Objectif :** {t['objectif']}")
            st.write(f"**Mots-clés :** {', '.join(t['mots_cles'])}")
            if st.button(f"Utiliser ce modèle : {t['nom']}", key="tpl_" + t["nom"]):
                st.session_state["sujet"] = t["sujet"]
                st.session_state["objectif"] = t["objectif"]
                st.session_state["mots_cles"] = ", ".join(t["mots_cles"])
                st.success("Modèle chargé. Allez sur la page Étude.")


def page_reglages():
    st.header("Réglages")
    st.subheader("Clés API configurées")
    for label, env in [("Gemini", "GEMINI_API_KEY"), ("YouTube", "YOUTUBE_API_KEY"), ("Alpha Vantage", "ALPHA_VANTAGE_API_KEY")]:
        ok = _cle_configurée(env)
        st.write(f"{label} : {'✅ configurée' if ok else '❌ non configurée'}")
    st.caption("Les valeurs des clés ne sont jamais affichées.")


def main():
    st.set_page_config(page_title="Sentinelle — veille concurrentielle", layout="wide")
    st.title("Sentinelle")
    page = st.sidebar.radio("Navigation", ["Étude", "Modèles", "Réglages"])
    if page == "Étude":
        page_etude()
    elif page == "Modèles":
        page_templates()
    else:
        page_reglages()


if __name__ == "__main__":
    main()

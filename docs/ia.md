# IA dans Sentinelle — profil, normalisation et analyse

Gemini est le seul fournisseur d'IA. Aucune clé n'est lue depuis `.env` dans le code affiché à
l'utilisateur ; les clés sont chargées via `os.getenv` et la page Réglages n'indique que si une clé
est configurée, jamais sa valeur.

## 1. Profil d'étude (`radar/ia/llm.py`)

`definir_profil(client, sujet, objectif, mots_cles) -> dict` construit un profil sectoriel-agnostique :

```json
{
  "secteur": "telecom",
  "entite": "forfait mobile",
  "indicateurs": [{"nom": "prix", "unite": "EUR", "sens": "baisse"}],
  "dimensions": ["concurrent", "categorie", "region", "date"],
  "indicateur_alerte": "prix"
}
```

L'appel Gemini est entouré d'un try/except. En cas d'échec, `profil_par_schema()` dérive le profil
du schéma de la table (fallback sans IA).

## 2. Normalisation des valeurs

`convertir_nombre()` applique des règles d'abord (unités k/M/md, devises, pourcentages, durées
h/min/j). Les valeurs non interprétables sont envoyées dans un **appel groupé unique** à Gemini via
`normaliser_valeurs()`. Les nombres absents des données sont signalés `"à vérifier"`.

## 3. Analyse post-collection (`analyser`)

À partir des faits calculés uniquement (jamais de SQL généré par l'IA) :

- comparaison par indicateur (min, max, moyenne, meilleure valeur selon le sens),
- détection d'outliers,
- SWOT court quand le client est disponible.

Résultat stocké dans la colonne JSON nullable `analyse_json` de `sessions_scraping`.

## 4. Explication d'alerte (`expliquer_alerte`)

Une ou deux phrases en français citant les passages retournés par `tableaux/rag.py:retrouver`.
Aucun chiffre n'est inventé.

## 5. Contrôle

L'option `--sans-analyse-ia` de `radar/main.py` désactive les étapes d'analyse et d'explication
d'alerte (l'IA ne s'exécute alors que pour le profil et la normalisation).

## Tests

- `tests/test_llm.py` : profil avec client mocké (avec et sans IA), `convertir_nombre`,
  `normaliser_valeurs`, `analyser`, `expliquer_alerte`.
- `tests/test_outils.py` : métriques génériques (`indicateur_cle`, `evolution`, `est_alerte`,
  `moyenne_par_site`).
- `tests/test_database.py` : colonnes `profil_json` / `analyse_json`, sauvegarde et lecture.

## Commandes git

```powershell
git checkout -b feature/generic-domains
git add radar/ app/ outils.py tests/ .env.example README.md docs/ia.md
git commit -m "feat: profil d'étude générique et analyse IA sectoriellement agnostique"
git push -u origin feature/generic-domains
```

Puis ouvrir une pull request vers `main` sur GitHub, demander la revue au propriétaire concerné,
faire squash-merge une fois le CI vert. Ne jamais pousser directement sur `main`.

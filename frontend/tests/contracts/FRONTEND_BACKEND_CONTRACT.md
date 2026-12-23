# Contrat Frontend ↔ Backend — Sentinelle (M1 ↔ M2 / M6)

> **Source de vérité :** Ce document est aligné à 100 % sur `backend/app/main.py`, `backend/app/schemas.py`, `backend/app/api/*.py` et `contracts/sentinelle_contracts/*.py`.  
> **Fichiers complémentaires :**
> - [`api-endpoints-contract.json`](./api-endpoints-contract.json) — Spécification structurée de tous les endpoints, paramètres, statuts HTTP et enums.
> - [`payload-examples.json`](./payload-examples.json) — Exemples JSON concrets des entrées (Frontend → Backend) et sorties (Backend → Frontend).

---

## 1. Comment lier le Frontend et le Backend

1. **URL de base & Proxy Vite** :
   - Toutes les routes API commencent par `/api`.
   - En développement, Vite proxie `/api` vers `http://localhost:8000` (ou `http://backend:8000` dans Docker via `VITE_API_PROXY`).
   - Swagger interactif disponible sur `http://localhost:8000/docs` et schéma OpenAPI sur `http://localhost:8000/openapi.json`.
2. **Génération automatique des types TypeScript** :
   - Le frontend ne doit **jamais** réécrire les types à la main dans `frontend/src/api/schema.d.ts`.
   - Quand le backend tourne : `npm run gen:api` (ou `npm run gen:api:file` depuis `openapi.json`).
3. **Authentification JWT** :
   - `POST /api/auth/login` attend du **`application/x-www-form-urlencoded`** (format `OAuth2PasswordRequestForm` : `username` = email, `password` = mot de passe) — **pas du JSON**.
   - Toutes les autres routes (sauf `/api/health`, `/api/auth/register`, `/api/auth/login`) exigent le header :
     `Authorization: Bearer <access_token>`
   - Si le backend renvoie `401`, rediriger vers `/login` et effacer le token.
4. **Isolation & Erreurs standards** :
   - `404` : ressource inexistante **ou** appartenant à un autre workspace (`deps.py`).
   - `422` : erreur de validation Pydantic, URL refusée par la protection SSRF (`POST /sources`), ou projet invalide au lancement (`POST /executions` renvoie `{"detail": {"message": "...", "errors": [...]}}`).
5. **Polling des exécutions** :
   - Après `POST /api/projects/{project_id}/executions` (`202 Accepted`), interroger `GET /api/executions/{execution_id}` toutes les **2 secondes** tant que `status` vaut `"pending"` ou `"running"`.
   - Arrêter le polling dès que `status` est dans `["completed", "partially_completed", "failed", "cancelled"]`.

---

## 2. Pages exactes du Frontend et contrats associés

### Page 0 : Homepage / Landing Page (`/`) — *M2*
> Page d'accueil publique (aucun appel API obligatoire). Elle explique la plateforme, son objectif et ses garanties avant la connexion, en complément de la **section carrousel produits** déjà réalisée.

#### Structure et contenu rédactionnel recommandé

1. **Section Hero (Haut de page)**
   * **Sur-titre (badge)** : `Veille Concurrentielle Automatisée · Traçabilité de bout en bout`
   * **Titre principal (`H1`)** : `Transformez vos objectifs stratégiques en intelligence concurrentielle fiable et vérifiable.`
   * **Sous-titre / Paragraphe d'introduction** :
     `Sentinelle automatise la collecte, le nettoyage, l'analyse et la génération de rapports à partir de sources web externes. Chaque chiffre affiché est relié à sa source exacte, à sa capture d'écran et à la version de configuration qui l'a produit.`
   * **Boutons d'action (CTA)** :
     * Primaire : `Commencer / Se connecter` → `/login` (ou `Accéder aux projets` → `/projects` si déjà connecté)
     * Secondaire : `Découvrir le fonctionnement` → ancre `#how-it-works`

2. **Section « Pourquoi Sentinelle ? » (But & Valeur ajoutée — `#purpose`)**
   * **Titre (`H2`)** : `De la donnée brute dispersée à la décision stratégique`
   * **Paragraphe chapeau** :
     `Les équipes passent trop de temps à copier manuellement des prix, surveiller des fiches produits ou trier des actualités sans historique fiable. Sentinelle remplace ce travail manuel par un pipeline reproductible, configurable par projet et auditable.`
   * **3 Sous-paragraphes / Cartes de valeur** :
     * **1. Piloté par vos objectifs (`Configuration versionnée`)** : `Définissez votre objectif analytique, vos concurrents et vos sources une fois. Chaque modification crée une nouvelle version de configuration (v1, v2…) pour comparer vos résultats dans le temps sans jamais perdre l'historique.`
     * **2. Preuve et transparence (`Zéro boîte noire`)** : `Aucune donnée n'est inventée ni modifiée sans trace : chaque constat (baisse de prix, menace SWOT, tendance) pointe vers l'enregistrement nettoyé, la page HTML archivée et sa capture d'écran.`
     * **3. Collecte responsable et sécurisée (`Sécurité by-design`)** : `Validation stricte des URLs contre les attaques SSRF (à l'enregistrement et avant chaque requête), respect de robots.txt et limitation de débit intégrée.`

3. **Section Carrousel Produits *(déjà réalisée)* (`#showcase`)**
   * **Titre (`H2`)** : `Visualisez l'intelligence en action`
   * **Sous-titre** : `Explorez des exemples concrets de suivi produits, comparaison tarifaire et détection de mouvements concurrentiels générés par la plateforme.`
   * *(Intégration du carrousel interactif existant.)*

4. **Section « Comment ça marche ? » — Le Pipeline en 5 étapes (`#how-it-works`)**
   * **Titre (`H2`)** : `Un pipeline automatisé en 5 étapes`
   * **Paragraphe d'intro** : `De la création du projet jusqu'au rapport PDF/CSV, chaque étape est isolée et suivie en temps réel.`
   * **5 Sous-paragraphes (étapes)** :
     1. **Configurer** : `Créez un projet via le wizard en 5 étapes, choisissez vos modules d'analyse et déclarez vos sources (pages statiques, dynamiques JS, API ou flux RSS).`
     2. **Collecter** : `Un workflow multi-agent explore les sources autorisées, extrait les données brutes et archive les preuves (HTML + captures d'écran).`
     3. **Nettoyer & Structurer** : `Normalisation des devises et prix, rapprochement des modèles produits, déduplication et calcul d'indicateurs de qualité.`
     4. **Analyser** : `Comparaison concurrentielle, suivi des variations de prix entre exécutions, matrice SWOT basée sur les données et tendances d'actualités.`
     5. **Restituer** : `Tableaux de bord interactifs dans l'application et export en un clic vers des rapports PDF et CSV complets.`

5. **Section « Modules d'analyse inclus » (`#modules`)**
   * **Titre (`H2`)** : `Des analyses adaptées à chaque besoin de veille`
   * **4 Sous-blocs** :
     * `Comparaison concurrentielle` : `Positionnement tarifaire et disponibilité produit par produit entre concurrents.`
     * `Suivi des prix (Price Monitoring)` : `Détection automatique des hausses et baisses de prix par rapport à l'exécution précédente.`
     * `Matrice SWOT` : `Forces, faiblesses, opportunités et menaces générées à partir des données collectées, avec sources à l'appui.`
     * `Tendances & Actualités` : `Extraction des mots-clés et part de voix médiatique (Share of Voice) à partir des flux RSS.`

6. **Section Appel à l'action final & Pied de page (Footer)**
   * **Titre (`H2`)** : `Prêt à lancer votre première veille ?`
   * **Sous-texte** : `Connectez-vous avec le compte de démonstration ou créez votre propre espace de travail.`
   * **CTA** : `Ouvrir la plateforme` → `/login`
   * **Footer** : `Sentinelle — Plateforme d'Intelligence Compétitive (Projet INPT · Web Analysis & Competitive Intelligence)`

---

### Page 1 : Authentification (`/login`, `/register`) — *M2*
| Action utilisateur | Méthode & Route | Entrée (Frontend → Backend) | Sortie (Backend → Frontend) |
|---|---|---|---|
| Connexion | `POST /api/auth/login` | `form-urlencoded`: `username` (email), `password` | `200` `TokenOut` (`access_token`, `token_type`) |
| Inscription | `POST /api/auth/register` | `JSON` `RegisterIn` (`email`, `password` min 8, `full_name`) | `201` `UserOut` (`id`, `email`, `full_name`) ou `409` |
| Profil courant | `GET /api/auth/me` | Header `Bearer` | `200` `UserOut` |

---

### Page 2 : Liste des projets (`/projects`) — *M2*
| Action utilisateur | Méthode & Route | Entrée (Frontend → Backend) | Sortie (Backend → Frontend) |
|---|---|---|---|
| Lister mes projets | `GET /api/projects` | Header `Bearer` | `200` `ProjectOut[]` (triés par `updated_at` desc) |
| Supprimer un projet | `DELETE /api/projects/{project_id}` | `project_id` (UUID) | `204` (vide) |

---

### Page 3 : Wizard de création en 5 étapes (`/projects/new`) — *M2*
Les 5 étapes du wizard collectent les données pour créer le projet, sa configuration initiale (`ProjectConfig`) et ses sources (`DataSource`), puis soit **Enregistrer en brouillon**, soit **Valider & Lancer** :
1. **Infos générales** : `name` (2–160 car.), `description`, `industry` → `ProjectIn`.
2. **Objectif & Modules d'analyse** : `config.objective`, `config.analysis.modules` (`competitor_comparison`, `price_monitoring`, `swot`, `trend_detection`), `config.analysis.currency` (défaut `"MAD"`).
3. **Périmètre de collecte** : `config.collection` (`topics`, `keywords`, `geography`, `language`, `time_range_days`, `max_items_per_source`).
4. **Sources** : ajout d'une ou plusieurs sources via `POST /api/projects/{project_id}/sources` (`SourceIn`). *Attention : le backend vérifie l'URL (SSRF) et peut renvoyer `422`.*
5. **Revue & Lancement** :
   - Brouillon : `POST /api/projects` (`status: "draft"`).
   - Lancer : `POST /api/projects/{id}/validate` → si `valid: true`, appeler `POST /api/projects/{id}/executions` (`202`).

---

### Page 4 : Espace Projet (`/projects/:id`) — 6 Onglets obligatoires

#### Onglet 1 : `Overview` — *M2*
- **Appel** : `GET /api/projects/{project_id}/overview`
- **Sortie** : `OverviewOut` (`project`, `config_version`, `sources` count, `executions` count, `latest_execution`).
- **Règles UI** : afficher les compteurs, le statut du projet, le numéro de version de config active et un résumé de la dernière exécution (lien direct vers l'onglet Executions).

#### Onglet 2 : `Configuration & Sources` — *M2*
| Action | Méthode & Route | Entrée | Sortie |
|---|---|---|---|
| Lire config active | `GET /api/projects/{id}/config` | — | `200` `ConfigOut` (`id`, `version`, `settings`, `created_at`) |
| Historique des versions | `GET /api/projects/{id}/configs` | — | `200` `ConfigOut[]` (version décroissante) |
| Sauvegarder nouvelle config | `PUT /api/projects/{id}/config` | `ProjectConfig` (`objective`, `collection`, `analysis`) | `200` `ConfigOut` (**crée `version + 1`** si modifiée, R-07) |
| Modifier infos projet | `PATCH /api/projects/{id}` | `ProjectPatch` (champs optionnels) | `200` `ProjectOut` |
| Lister sources | `GET /api/projects/{id}/sources` | — | `200` `SourceOut[]` |
| Ajouter une source | `POST /api/projects/{id}/sources` | `SourceIn` (`name`, `url`, `source_type`, `competitor`, `extraction_schema`, `wait_for`) | `201` `SourceOut` ou `422` (SSRF) |
| Supprimer une source | `DELETE /api/projects/{id}/sources/{source_id}` | — | `204` |
| Valider avant lancement | `POST /api/projects/{id}/validate` | — | `200` `ValidationOut` (`valid`, `errors[]`) |

> **Note MVP :** `PATCH /sources/{id}` n'existe pas encore dans le backend actuel (backlog après jeudi). Pour modifier une source : supprimer puis recréer.

#### Onglet 3 : `Executions` — *M2*
| Action | Méthode & Route | Entrée | Sortie |
|---|---|---|---|
| Historique des runs | `GET /api/projects/{id}/executions` | — | `200` `ExecutionOut[]` |
| Lancer une exécution | `POST /api/projects/{id}/executions` | — | `202` `ExecutionOut` (ou `422` si invalide) |
| Détail & suivi temps réel | `GET /api/executions/{execution_id}` | — | `200` `ExecutionDetail` (`tasks[]`, `log[]`, `quality`, `stage`, `status`) |
| Annuler un run | `POST /api/executions/{execution_id}/cancel` | — | `200` `ExecutionOut` (`status: "cancelled"`) |

#### Onglet 4 : `Data Explorer` — *M2*
> Doit afficher le sélecteur d'exécution et mentionner la `config_version` (traçabilité R-14).

| Vue | Méthode & Route | Paramètres Query | Sortie |
|---|---|---|---|
| Données brutes | `GET /api/executions/{execution_id}/records` | `limit` (défaut 50, max 500), `offset`, `source_id` | `200` `RawPage` (`total`, `items: RawRecordOut[]`) |
| Données nettoyées | `GET /api/executions/{execution_id}/processed` | `limit` (défaut 50, max 500), `offset`, `search` | `200` `ProcessedPage` (`total`, `items: ProcessedRecordOut[]`) |
| Preuve (screenshot / HTML) | `GET /api/executions/{execution_id}/evidence?key=...` | `key` = `screenshot_key` ou `raw_storage_key` | `200` binaire (`image/png` ou `text/plain`) |

- **Indicateurs qualité** : disponibles dans `ExecutionDetail.quality` (`raw_records`, `processed_records`, `duplicates_removed`, `completeness`, `warnings`).
- **Attention pour les images (`<img src="...">`)** : l'endpoint `/evidence` exige le header `Authorization: Bearer <token>`. Le frontend doit le récupérer via `fetch` avec le token (dans `client.ts`) et créer un `URL.createObjectURL(blob)`.

#### Onglet 5 : `Analysis` — *M6 (Yahya)*
- **Appel** : `GET /api/executions/{execution_id}/results`
- **Sortie** : `AnalysisResultOut[]` — un élément par module exécuté (`analysis_type` ∈ `competitor_comparison`, `price_monitoring`, `swot`, `trend_detection`).
- **Champs de `payload`** : `summary`, `table[]`, `secondary_table[]`, `findings[]` (chacun avec `title`, `detail`, `confidence`, `evidence[]` pointant vers `processed_id`, `raw_record_id`, `source_url`), `limitations[]`.
- **Règle UI (R-14 / R-15)** : toujours afficher l'exécution sélectionnée, la `config_version`, le niveau de `confidence` et les `limitations`.

#### Onglet 6 : `Reports` — *M6 (Yahya)*
| Action | Méthode & Route | Sortie |
|---|---|---|
| Lister les rapports d'une exécution | `GET /api/executions/{execution_id}/reports` | `200` `ReportOut[]` (`id`, `format`: `"pdf"` \| `"html"` \| `"csv"`, `created_at`) |
| Télécharger un rapport | `GET /api/executions/{execution_id}/reports/{report_id}/download` | `200` fichier binaire (`Content-Disposition: attachment`) |

- Comme pour `/evidence`, le téléchargement doit passer par `fetch` avec le header `Authorization: Bearer <token>` puis déclencher le téléchargement du Blob.

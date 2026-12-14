# 🚚 Logistique-CH

### Optimisation d'une chaîne logistique Euro-Méditerranéenne avec MongoDB, Neo4j et Python

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-7.0-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)
[![Neo4j](https://img.shields.io/badge/Neo4j-5.26-4581C3?logo=neo4j&logoColor=white)](https://neo4j.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.40+-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-1.5+-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![pytest](https://img.shields.io/badge/pytest-8.3+-0A9EDC?logo=pytest&logoColor=white)](https://pytest.org/)

**Projet 4 — NoSQL Documents et Graphes (EMSI 4IIR).**
Un système de persistance polyglotte qui modélise un réseau logistique réaliste au Maroc et en Méditerranée, l'analyse avec des algorithmes de graphes, prédit les retards de livraison par machine learning, et l'expose via une API REST et un tableau de bord interactif.

---

## Sommaire

- [Présentation](#présentation)
- [Fonctionnalités](#fonctionnalités)
- [Stack technique](#stack-technique)
- [Architecture](#architecture)
- [Structure du projet](#structure-du-projet)
- [Démarrage](#démarrage)
  - [Prérequis](#prérequis)
  - [Installation](#installation)
  - [Configuration](#configuration)
  - [Lancer les bases de données](#lancer-les-bases-de-données)
  - [Pipeline complet](#pipeline-complet)
  - [Dashboard et API](#dashboard-et-api)
- [Référence API](#référence-api)
- [Requêtes MongoDB et Cypher](#requêtes-mongodb-et-cypher)
- [Algorithmes et résultats](#algorithmes-et-résultats)
- [Tests et qualité](#tests-et-qualité)
- [Limites et perspectives](#limites-et-perspectives)
- [Contribution](#contribution)

---

## Présentation

Les chaînes logistiques modernes combinent des flux physiques multimodaux (routier, ferroviaire, maritime, aérien) et des données métier hétérogènes : commandes multi-lignes, stocks par lots, chaîne du froid, pénalités SLA, certifications fournisseurs. Ce projet répond à une question concrète :

> **Comment optimiser les itinéraires et repérer les points de fragilité d'un réseau logistique ?**

Pour cela, il combine deux bases NoSQL complémentaires :

- **MongoDB** comme système d'enregistrement documentaire pour les données métier riches;
- **Neo4j** comme projection graphe pour le routage multi-sauts, l'analyse de résilience et la détection de communautés.

Le projet s'adresse aux étudiants et développeurs qui veulent un exemple complet et exécutable de persistance polyglotte, et sert de support pédagogique pour le module NoSQL d'EMSI.

**État : projet académique complet et fonctionnel** (données, bases, synchronisation, algorithmes, ML, API, dashboard, benchmarks et tests).

| Indicateur | Valeur |
| :--- | ---: |
| Documents MongoDB (5 collections) | **1 640** |
| Nœuds Neo4j (6 labels) | **1 260** |
| Relations Neo4j (7 types) | **6 340** |
| Corridors routiers | **1 356** |
| Requêtes documentées | **10 MongoDB + 12 Cypher** |
| Onglets du dashboard | **6** |
| Endpoints REST | **11** |
| Tests automatisés | **12** |

---

## Fonctionnalités

### Implémenté et fonctionnel

- **Génération de données déterministe** (`seed=42`) : 1 640 documents métier et 1 356 routes exportés en JSON et CSV dans `data/generated/`.
- **Modélisation MongoDB** : 5 collections (`fournisseurs`, `entrepots`, `clients`, `stocks`, `commandes`) validées par `$jsonSchema`, avec **6 index uniques + 7 index composés**.
- **Modélisation Neo4j** : 6 labels de nœuds, 7 types de relations, **6 contraintes `IS UNIQUE` + 9 index secondaires**.
- **Synchronisation idempotente** MongoDB → Neo4j avec `UNWIND` + `MERGE` : un second passage conserve exactement 1 260 nœuds et 6 340 relations, sans doublon.
- **Bibliothèques de requêtes** : 10 requêtes MongoDB (`M1`–`M10`, dont 5 pipelines d'agrégation) et 12 requêtes Cypher (`C1`–`C12`) exécutables en Python.
- **Algorithmes de graphes** : Dijkstra, A\* avec heuristique Haversine, Yen K-Shortest, Betweenness Centrality, PageRank, Louvain, simulation de rupture et points d'articulation.
- **Machine learning** : régression du délai de livraison et classification du risque de dépassement SLA (RandomForest vs GradientBoosting).
- **API REST FastAPI** : 11 endpoints pour interroger les deux bases, lancer les algorithmes et le modèle ML.
- **Dashboard Streamlit + Plotly Geo** : 6 onglets avec carte interactive Euro-Maroc, optimisation multicritère, simulation de panne et simulateur ML.
- **Benchmarks** `explain("executionStats")` et `PROFILE` avant/après indexation, exportés en JSON et Markdown.
- **Suite de 12 tests** pytest de bout en bout.

Aucune fonctionnalité n'est déclarée sans implémentation correspondante dans le dépôt.

---

## Stack technique

| Catégorie | Technologie | Rôle dans le projet |
| :--- | :--- | :--- |
| Langage | **Python 3.11+** | Application, scripts, algorithmes, ML, API, dashboard |
| Base documentaire | **MongoDB 7.0** | 5 collections métier, `$jsonSchema`, index et agrégations |
| Base graphe | **Neo4j 5.26 Community** | Topologie réseau, parcours Cypher, centralité, communautés |
| Driver documentaire | `pymongo` | Connexion, validation, index, requêtes |
| Driver graphe | `neo4j` | Driver Bolt, sessions, contraintes et index |
| Analyse de graphes | `networkx` | Dijkstra, A\*, Yen, betweenness, PageRank, Louvain |
| Data / ML | `pandas`, `numpy`, `scikit-learn` | Préparation des features, régression et classification |
| API REST | `fastapi`, `uvicorn`, `pydantic` | Endpoints, validation des entrées, documentation OpenAPI |
| Dashboard | `streamlit`, `plotly` | Interface à 6 onglets et cartographie géographique |
| Configuration | `python-dotenv` | Chargement du fichier `.env` |
| Tests | `pytest`, `httpx` | 12 tests d'intégration et de contrat API |
| Livrable de soutenance | `python-pptx` | Génération du support PowerPoint |
| Infrastructure | **Docker Compose** | MongoDB, Neo4j et APOC en local |

---

## Architecture

```mermaid
flowchart LR
    GEN["Générateur JSON/CSV\n(seed=42)\n1 640 docs + 1 356 routes"] --> MDB[("MongoDB 7\n5 collections + $jsonSchema\n6 index uniques + 7 composés")]
    MDB -->|"Sync idempotente\nUNWIND + MERGE"| N4J[("Neo4j 5.26\n1 260 nœuds (6 labels)\n6 340 relations (7 types)")]
    MDB --> Q["Couche Python\nRequêtes M1–M10"]
    N4J --> Q2["Couche Python\nRequêtes C1–C12"]
    N4J --> ALG["Moteur graphes & ML\nDijkstra · A* · Yen\nBetweenness · PageRank · Louvain\nRandomForest · GradientBoosting"]
    MDB --> ALG
    ALG --> API["API REST FastAPI\n11 endpoints"]
    ALG --> UI["Dashboard Streamlit\n6 onglets + carte Plotly Geo"]
    Q --> API
    Q2 --> API
    Q --> UI
    Q2 --> UI
```

**Flux d'exécution :**

1. `scripts/bootstrap.py` génère les fichiers JSON/CSV, initialise MongoDB (`$jsonSchema` + index), importe les documents, synchronise vers Neo4j, rejoue la synchronisation pour prouver l'idempotence, puis mesure les benchmarks.
2. `src/algorithms/graph_analytics.py` charge la topologie vivante depuis Neo4j dans un `MultiDiGraph` NetworkX et exécute les algorithmes comparatifs.
3. `src/algorithms/ml_delay_predictor.py` construit ses features depuis les commandes et entrepôts MongoDB, entraîne plusieurs modèles scikit-learn et conserve le meilleur pour chaque tâche.
4. L'API FastAPI et le dashboard Streamlit instancient ces services directement (pas de couche API intermédiaire) et exposent leurs résultats.

**Décisions architecturales clés :**

- **Persistance polyglotte** : MongoDB pour les documents imbriqués et les agrégations; Neo4j pour les traversées multi-sauts, la centralité et la résilience.
- **Projection graphe** : le graphe Neo4j est une projection synchronisée de MongoDB, jamais la source de vérité des documents métier.
- **Idempotence** : la synchronisation `MERGE` est rejouable et vérifiée par un test automatisé.
- **Indexation mesurée** : les gains sont mesurés avec les plans d'exécution réels, pas supposés.

---

## Structure du projet

```text
logistique-CH/
├── docker-compose.yml                 # MongoDB 7 + Neo4j 5.26 (APOC) pour le développement local
├── requirements.txt                   # Dépendances Python
├── .env.example                       # Variables de connexion et configuration
├── pytest.ini                         # Configuration pytest (pythonpath et testpaths)
├── data/generated/                    # Jeux de données déterministes (JSON et CSV)
├── scripts/
│   ├── bootstrap.py                   # Pipeline complet en une commande
│   ├── generate_analytics_report.py    # Export consolidé des analyses (reports/analytics_snapshot.json)
│   ├── generate_presentation.py        # Génération du support PowerPoint
│   ├── mongodb/
│   │   ├── 01_init_schemas.js          # Création des 5 collections ($jsonSchema) + 13 index
│   │   └── 02_queries.js               # 10 requêtes MongoDB documentées (M1–M10)
│   └── neo4j/
│       ├── 01_constraints_indexes.cypher  # 6 contraintes UNIQUE + 9 index
│       ├── 02_queries.cypher              # 12 requêtes Cypher documentées (C1–C12)
│       └── 03_gds_algorithms.cypher       # Équivalents Neo4j Graph Data Science
├── src/
│   ├── config.py                      # Paramètres centralisés et chemins du projet
│   ├── data/generate_dataset.py       # Générateur déterministe des collections et routes
│   ├── db/
│   │   ├── mongo_client.py            # Connexion, $jsonSchema, index et import MongoDB
│   │   └── neo4j_client.py            # Driver, contraintes, index et résumé du graphe
│   ├── sync/mongo_to_neo4j.py         # Synchronisation idempotente (UNWIND + MERGE)
│   ├── queries/
│   │   ├── mongo_queries.py           # Catalogue et exécution M1–M10
│   │   └── neo4j_queries.py           # Catalogue et exécution C1–C12
│   ├── algorithms/
│   │   ├── graph_analytics.py         # Routage, rupture, centralité, communautés
│   │   └── ml_delay_predictor.py      # Bonus ML (régression et classification)
│   ├── benchmarks/run_benchmarks.py   # Mesures explain() et PROFILE avant/après index
│   ├── api/main.py                    # API REST FastAPI
│   └── dashboard/app.py               # Dashboard Streamlit + Plotly Geo
├── reports/
│   ├── performance_benchmarks.md      # Résultats mesurés avant/après indexation
│   ├── performance_benchmarks.json
│   └── analytics_snapshot.json
├── docs/
│   ├── rapport_projet.md              # Rapport technique complet
│   └── presentation_projet4.pptx      # Support de soutenance
└── tests/
    └── test_project_requirements.py    # Suite pytest de bout en bout
```

---

## Démarrage

### Prérequis

- **Python 3.11+**
- **Docker et Docker Compose** (recommandé) **ou** des instances locales de **MongoDB 7+** (`localhost:27017`) et **Neo4j 5+** (`bolt://localhost:7687`)

### Installation

```bash
git clone https://github.com/Spoon007/logistique-CH.git
cd logistique-CH

python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows PowerShell
# .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
```

### Configuration

`src/config.py` charge `.env` à la racine du projet avec `python-dotenv`. Les valeurs ci-dessous proviennent de `.env.example`, avec les valeurs par défaut effectivement appliquées par `src/config.py`.

| Variable | Rôle | Requise | Défaut |
| :--- | :--- | :---: | :--- |
| `MONGO_URI` | URI de connexion MongoDB | Non | `mongodb://localhost:27017` |
| `MONGO_DB` | Nom de la base documentaire | Non | `logistique_ch` |
| `NEO4J_URI` | URI Bolt de Neo4j | Non | `bolt://localhost:7687` |
| `NEO4J_USER` | Utilisateur Neo4j | Non | `neo4j` |
| `NEO4J_PASSWORD` | Mot de passe Neo4j | **Oui en pratique** | `logistique_password` (exemple) |
| `NEO4J_DATABASE` | Base Neo4j ciblée | Non | `neo4j` |
| `API_HOST` | Hôte exposé par `Settings` | Non | `127.0.0.1` |
| `API_PORT` | Port exposé par `Settings` | Non | `8000` |

`docker-compose.yml` lit en plus des variables de port optionnelles : `MONGO_PORT` (défaut `27017`), `NEO4J_HTTP_PORT` (défaut `7474`) et `NEO4J_BOLT_PORT` (défaut `7687`).

> Ne commitez jamais votre fichier `.env` : il est déjà ignoré par `.gitignore`.

### Lancer les bases de données

```bash
docker compose up -d
docker compose ps
```

Services exposés :

- MongoDB : `localhost:27017`
- Neo4j Browser : <http://localhost:7474>
- Neo4j Bolt : `bolt://localhost:7687`

Si MongoDB et Neo4j tournent déjà en local, adaptez simplement les identifiants dans `.env`.

### Pipeline complet

```bash
python -m scripts.bootstrap
```

Cette commande exécute automatiquement :

1. La génération des fichiers JSON et CSV dans `data/generated/`
2. La création des 5 collections MongoDB avec `$jsonSchema`, les index et l'import (1 640 documents)
3. La synchronisation MongoDB → Neo4j via `MERGE` (1 260 nœuds, 6 340 relations)
4. Un second rejeu de synchronisation vérifiant **0 doublon**
5. Les benchmarks avant/après index (`explain("executionStats")` et `PROFILE`) dans `reports/`

### Dashboard et API

Les deux interfaces nécessitent MongoDB et Neo4j démarrés, et le pipeline ci-dessus exécuté au moins une fois.

```bash
# Tableau de bord interactif Streamlit (http://localhost:8501)
streamlit run src/dashboard/app.py

# Dans un second terminal — API REST FastAPI (http://127.0.0.1:8000/docs)
uvicorn src.api.main:app --reload --port 8000
```

Pour régénérer les livrables :

```bash
pytest -v
python -m scripts.generate_analytics_report
python -m scripts.generate_presentation
```

---

## Référence API

L'API FastAPI expose sa documentation interactive sur `/docs` (Swagger UI) et `/redoc`. Aucune authentification n'est configurée.

| Méthode | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Comptages MongoDB et résumé du graphe Neo4j |
| `GET` | `/api/mongo/queries` | Catalogue des requêtes MongoDB `M1`–`M10` |
| `GET` | `/api/mongo/queries/{query_id}` | Exécute une requête MongoDB (`limit` de 1 à 100, défaut 20) |
| `GET` | `/api/neo4j/queries` | Catalogue des requêtes Cypher `C1`–`C12` |
| `GET` | `/api/neo4j/queries/{query_id}` | Exécute une requête Cypher |
| `POST` | `/api/routing/optimize` | Comparaison Dijkstra / A\* / Yen et alternatives |
| `POST` | `/api/resilience/simulate-disruption` | Simule la panne de nœuds ou de routes |
| `GET` | `/api/analytics/critical-hubs` | Classement des hubs critiques (`top_k` de 5 à 25) |
| `GET` | `/api/analytics/communities` | Communautés logistiques Louvain |
| `GET` | `/api/ml/metrics` | Métriques des modèles ML entraînés |
| `POST` | `/api/ml/predict-delay` | Prédit le délai et le risque de dépassement SLA |

Les corps de requête sont validés par Pydantic : par exemple `RouteOptimizeRequest` accepte une origine et une destination (`PLT-001` → `PLT-021` par défaut), des poids coût/délai/risque, un critère (`composite`, `cost`, `delay`, `co2`), le nombre d'alternatives et des exclusions de nœuds ou de modes de transport.

---

## Requêtes MongoDB et Cypher

| Famille | Identifiants | Contenu |
| :--- | :--- | :--- |
| MongoDB — filtres | `M1`–`M5` | Commandes chaîne du froid, stocks critiques, fournisseurs à risque, clients PLATINUM, plateformes saturées |
| MongoDB — agrégations | `M6`–`M10` | `$group`, `$lookup`, `$unwind`, `$facet` : performance par mode, pénalités SLA, CA par catégorie, tableau de bord stocks, audit fournisseurs |
| Cypher — routage et rupture | `C1`–`C4` | Itinéraires multicritères `*1..4`, rupture de plateforme, connectivité multimodale, impact en cascade |
| Cypher — traçabilité et résilience | `C5`–`C8` | Redondance d'accès client, traçabilité fournisseur → client, propagation des ruptures, entrepôt alternatif |
| Cypher — analyse réseau | `C9`–`C12` | Benchmark multimodal, mono-approvisionnement, goulots portuaires, corridors congestionnés |

Les implémentations se trouvent dans `src/queries/mongo_queries.py`, `src/queries/neo4j_queries.py`, `scripts/mongodb/02_queries.js` et `scripts/neo4j/02_queries.cypher`.

---

## Algorithmes et résultats

### Routage multicritère — Tanger Med (`PLT-001`) → Agadir Souss (`PLT-021`)

| Approche | Coût (MAD) | Délai (h) | CO₂ (kg) | Temps de calcul |
| :--- | ---: | ---: | ---: | ---: |
| Dijkstra (composite) | 8 455,93 | 15,13 | 517,1 | 20,21 ms |
| A\* (Haversine) | 8 455,93 | 15,13 | 517,1 | **1,53 ms** |
| Optimum coût / CO₂ | **7 181,25** | 31,48 | **149,3** | — |
| Optimum délai | 33 909,90 | **5,92** | 1 877,6 | — |

A\* retrouve exactement l'optimum de Dijkstra avec un temps de calcul réduit d'un facteur **supérieur à 13×**.

### Fragilité des hubs

- Betweenness Centrality vs fragilité réelle : corrélation de rang de Spearman **0,935**.
- PageRank vs fragilité réelle : **0,238**.
- Louvain : **9 clusters régionaux**, modularité **0,7817**, 68 corridors ponts inter-clusters.

### Simulation de rupture — Casablanca Port (`PLT-004`)

- 5 corridors stratégiques sur 9 reroutés, aucune rupture totale grâce à la redondance ferroviaire/routière.
- Surcoût moyen : **+1 543,10 MAD** par expédition.
- Exposition : **272 commandes**, **102 clients**, **26,26 M MAD** de chiffre d'affaires.
- Score global de résilience : **88,9 / 100**.

### Machine learning

| Tâche | Meilleur modèle | Métriques |
| :--- | :--- | :--- |
| Régression du délai (heures) | GradientBoostingRegressor | R² = **0,8333**, MAE = 2,57 h, RMSE = 3,22 h |
| Classification du risque SLA | RandomForestClassifier | Accuracy = **95,45 %**, ROC-AUC = **0,9787**, F1 = 0,56 |

### Benchmarks d'indexation

- MongoDB : jusqu'à **−100 %** de documents examinés (passage de `COLLSCAN` à `IXSCAN`).
- Neo4j : jusqu'à **−97,8 %** de `dbHits` (passage de `NodeByLabelScan`/`DirectedRelationshipTypeScan` aux index seeks).

Détails complets dans [reports/performance_benchmarks.md](reports/performance_benchmarks.md) et [docs/rapport_projet.md](docs/rapport_projet.md).

---

## Tests et qualité

```bash
pytest -v
```

La suite `tests/test_project_requirements.py` couvre 12 scénarios de bout en bout : volumes et collections MongoDB, application de `$jsonSchema`, unicité des index, exécution des 10 requêtes MongoDB, labels/relations/volumes Neo4j, idempotence de la synchronisation, exécution des 12 requêtes Cypher, algorithmes de routage, simulation de rupture, hubs critiques et communautés Louvain, modèle ML et endpoints FastAPI.

Les tests sont des tests d'intégration : ils nécessitent MongoDB et Neo4j démarrés et peuplés par `python -m scripts.bootstrap`.

---

## Limites et perspectives

Ces pistes viennent du rapport technique et ne sont pas encore implémentées :

- **Données synthétiques** : le jeu de données déterministe reproduit une topologie réaliste mais ne remplace pas des flux réels (télémétrie GPS, trafic, météo, données portuaires AIS).
- **Synchronisation batch** : une architecture événementielle (MongoDB Change Streams → Kafka → Neo4j Sink Connector) réduirait la latence de synchronisation.
- **Capacités dynamiques** : Dijkstra et A\* optimisent chaque commande indépendamment; un solveur de flots multi-commodités gérerait la congestion simultanée des hubs.
- **Déséquilibre de classes ML** : avec 6,9 % de retards, un rééchantillonnage (SMOTE, `class_weight='balanced'`) et un historique plus volumineux amélioreraient le F1-score.

---

## Contribution

```bash
# 1. Forker le dépôt sur GitHub, puis cloner votre fork
git clone https://github.com/<votre-compte>/logistique-CH.git
cd logistique-CH

# 2. Créer une branche de travail
git checkout -b feat/ma-fonctionnalite

# 3. Installer l'environnement et les dépendances
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 4. Développer, puis vérifier
pytest -v
git diff

# 5. Committer et pousser
git add .
git commit -m "feat: décrire le changement"
git push origin feat/ma-fonctionnalite
```

Ouvrez ensuite une Pull Request en décrivant le changement, la motivation et les tests exécutés. Le dépôt ne contient pas encore de fichier `CONTRIBUTING.md` : cette procédure est le flux minimal attendu.

---

<p align="center">
  <sub>Projet 4 NoSQL (Documents et Graphes) — EMSI 4IIR · MongoDB + Neo4j + Python</sub>
</p>

# 🚚 Logistique-CH — Optimisation d'une Chaîne Logistique (MongoDB + Neo4j)

> **EMSI 4IIR — Projet NoSQL : Documents et Graphes**  
> **Projet 4 :** *Comment optimiser les itinéraires et repérer les points de fragilité d'un réseau logistique ?*  
> **Équipe (3 étudiants) :** `[Membre 1]` • `[Membre 2]` • `[Membre 3]`

---

## 1. Architecture Générale

Le système applique une **architecture de persistance polyglotte** combinant **MongoDB** (données métier riches et agrégations analytiques) et **Neo4j** (topologie réseau, parcours multi-sauts, résilience et algorithmes de graphes), orchestrés par une application **Python** avec **API REST (FastAPI)** et **Tableau de bord interactif (Streamlit + Plotly Geo)**.

```mermaid
flowchart LR
    GEN["Générateur JSON/CSV\n(1 640 docs + 1 356 routes)"] --> MDB[("MongoDB\n5 collections + $jsonSchema\n13 index")]
    MDB -->|"Sync idempotente MERGE\n(src/sync/mongo_to_neo4j.py)"| N4J[("Neo4j\n1 260 nœuds (6 labels)\n6 340 relations (7 types)")]
    MDB --> API["FastAPI REST API\n(src/api/main.py)"]
    N4J --> API
    N4J --> ALG["Moteur Graphes & ML\nDijkstra · A* · Yen K-Shortest\nBetweenness · PageRank · Louvain\nRF / GradientBoosting"]
    MDB --> ALG
    ALG --> UI["Dashboard Streamlit + Plotly Geo\n(src/dashboard/app.py)"]
    API --> UI
```

---

## 2. Couverture des Exigences du Cahier des Charges (`projet.pdf`)

| Exigence | Minimum requis | Réalisé dans ce projet |
| :--- | :--- | :--- |
| **Choix des modèles** | Justification SQL vs Document vs Graphe | Tableau comparatif complet dans [docs/rapport_projet.md](docs/rapport_projet.md) |
| **Modélisation MongoDB** | 4 collections, `$jsonSchema` | **5 collections** (`fournisseurs`, `entrepots`, `clients`, `stocks`, `commandes`), validation `$jsonSchema` stricte |
| **Modélisation Neo4j** | 5 labels, 5 types de relations | **6 labels** (`Fournisseur`, `Entrepot`, `Plateforme`, `Client`, `Produit`, `Commande`) et **7 types de relations** |
| **Volume** | 1 000 docs, 500 nœuds, 1 500 relations | **1 640 documents MongoDB**, **1 260 nœuds** et **6 340 relations Neo4j** |
| **Intégrité** | IDs métier uniques, index & contraintes | **6 index uniques + 7 composés** (MongoDB) ; **6 contraintes UNIQUE + 9 index** (Neo4j) |
| **Données** | Import JSON ou CSV | Exports **JSON et CSV** déterministes (`data/generated/`) |
| **Synchronisation** | Script rejouable `MERGE` sans doublon | `src/sync/mongo_to_neo4j.py` — idempotence prouvée par test automatisé |
| **Requêtes MongoDB** | 8 requêtes dont 3 agrégations | **10 requêtes** (`M1`–`M10`) dont **5 pipelines** (`$group`, `$lookup`, `$unwind`, `$facet`) |
| **Requêtes Cypher** | 10 requêtes multi-sauts / motifs complexes | **12 requêtes** (`C1`–`C12`) avec `*1..5`, `OPTIONAL MATCH`, `WITH`, `UNWIND`, `COLLECT` |
| **Algorithmes & Comparaison** | 2 algorithmes + comparaison | **Dijkstra vs A\* vs Yen K-Shortest**, **Betweenness vs PageRank vs Impact réel**, **Louvain** (+ GDS Cypher) |
| **Performance** | `explain` & `PROFILE` avant/après index | Automatisé dans `src/benchmarks/run_benchmarks.py` (**jusqu'à -100% docs / -97,8% dbHits**) |
| **Application & Interface** | Python + Dashboard interactif | **Streamlit 6 onglets + carte interactive Plotly Geo** |
| **Bonus** | ML, API REST ou viz avancée | **Les 3 inclus** : ML (`scikit-learn`, $R^2=0.83$, AUC $=0.98$), **API FastAPI** (`/docs`), **carte géo interactive** |
| **Livrables** | Rapport, slides, scripts, README | [docs/rapport_projet.md](docs/rapport_projet.md), [docs/presentation_projet4.pptx](docs/presentation_projet4.pptx), scripts & tests |

---

## 3. Structure du Projet

```text
logistique-CH/
├── docker-compose.yml                  # Démarrage MongoDB 7 + Neo4j 5.26
├── requirements.txt                    # Dépendances Python
├── .env.example                        # Configuration connexion DB
├── data/generated/                     # Jeux de données générés (JSON & CSV)
├── scripts/
│   ├── bootstrap.py                    # Pipeline complet en 1 commande (génération → Mongo → Neo4j → benchmarks)
│   ├── generate_analytics_report.py    # Export consolidé des analyses (reports/analytics_snapshot.json)
│   ├── generate_presentation.py        # Génération automatique du support PowerPoint (.pptx)
│   ├── mongodb/
│   │   ├── 01_init_schemas.js          # Création des 5 collections ($jsonSchema) + 13 index
│   │   └── 02_queries.js               # 10 requêtes MongoDB documentées (M1–M10)
│   └── neo4j/
│       ├── 01_constraints_indexes.cypher  # 6 contraintes UNIQUE + 9 index
│       ├── 02_queries.cypher              # 12 requêtes Cypher documentées (C1–C12)
│       └── 03_gds_algorithms.cypher       # Équivalents Neo4j Graph Data Science (GDS)
├── src/
│   ├── config.py                       # Paramètres centralisés
│   ├── data/generate_dataset.py        # Générateur déterministe (seed=42)
│   ├── db/
│   │   ├── mongo_client.py             # Connexion, $jsonSchema, index & import MongoDB
│   │   └── neo4j_client.py             # Driver, contraintes & index Neo4j
│   ├── sync/mongo_to_neo4j.py          # Synchronisation idempotente (UNWIND + MERGE)
│   ├── queries/
│   │   ├── mongo_queries.py            # Exécution Python des requêtes M1–M10
│   │   └── neo4j_queries.py            # Exécution Python des requêtes C1–C12
│   ├── algorithms/
│   │   ├── graph_analytics.py          # Dijkstra, A*, Yen, Simulation rupture, Betweenness, PageRank, Louvain
│   │   └── ml_delay_predictor.py       # Bonus ML (RandomForest vs GradientBoosting)
│   ├── benchmarks/run_benchmarks.py    # Benchmarks explain('executionStats') & PROFILE avant/après index
│   ├── api/main.py                     # Bonus API REST FastAPI
│   └── dashboard/app.py                # Interface interactive Streamlit + Plotly Geo
├── reports/
│   ├── performance_benchmarks.md       # Résultats mesurés avant/après indexation
│   ├── performance_benchmarks.json
│   └── analytics_snapshot.json
├── docs/
│   ├── rapport_projet.md               # Rapport technique complet
│   └── presentation_projet4.pptx       # Support de soutenance (13 slides)
└── tests/
    └── test_project_requirements.py    # Suite pytest (12 tests end-to-end)
```

---

## 4. Installation et Exécution

### Prérequis
* **Python 3.11+**
* **Docker & Docker Compose** (recommandé) **OU** instances locales de **MongoDB 7+** (`localhost:27017`) et **Neo4j 5+** (`bolt://localhost:7687`)

### Étape 1 — Cloner le dépôt et configurer l'environnement
```bash
git clone https://github.com/Spoon007/logistique-CH.git
cd logistique-CH
cp .env.example .env
```

### Étape 2 — Démarrer MongoDB et Neo4j (via Docker Compose)
```bash
docker compose up -d
```
*(Si MongoDB/Neo4j tournent déjà en local, vérifiez simplement les identifiants dans `.env`.)*

### Étape 3 — Installer les dépendances Python
```bash
python -m venv .venv
# Windows PowerShell :
.\.venv\Scripts\Activate.ps1
# Linux / macOS :
# source .venv/bin/activate

pip install -r requirements.txt
```

### Étape 4 — Exécuter le pipeline complet (données + MongoDB + sync Neo4j + benchmarks)
```bash
python -m scripts.bootstrap
```
Cette commande exécute automatiquement :
1. La génération des fichiers JSON & CSV dans `data/generated/`
2. La création des 5 collections MongoDB avec `$jsonSchema` + index + import (1 640 documents)
3. La synchronisation MongoDB → Neo4j via `MERGE` (1 260 nœuds, 6 340 relations)
4. Un second rejeu de synchronisation vérifiant **0 doublon**
5. Les benchmarks avant/après index (`explain("executionStats")` & `PROFILE`) dans `reports/`

### Étape 5 — Lancer le Dashboard Interactif & l'API REST
```bash
# Tableau de bord interactif Streamlit (http://localhost:8501)
streamlit run src/dashboard/app.py

# Dans un second terminal — API REST FastAPI (http://127.0.0.1:8000/docs)
uvicorn src.api.main:app --reload --port 8000
```

### Étape 6 — Lancer les tests de validation et régénérer les livrables
```bash
pytest -v
python -m scripts.generate_analytics_report
python -m scripts.generate_presentation
```

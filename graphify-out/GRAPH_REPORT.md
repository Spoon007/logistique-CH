# Graph Report - logistique-CH  (2026-12-14)

## Corpus Check
- 41 files · ~223,127 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 14 file(s) not represented in the graph (top: .csv 7, .cypher 3, .example 1)

## Summary
- 302 nodes · 583 edges · 26 communities (10 shown, 16 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 30 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Dépendances Python & benchmarks
- Dashboard & tests Streamlit
- Configuration Docker & Neo4j
- Algorithmes de graphes & ML
- API REST FastAPI
- Moteur d'analyse de graphes
- Synchronisation Neo4j & analytics
- Documentation architecture & pipeline
- Génération de présentation PPTX
- Modèle ML de prédiction des retards
- Modélisation MongoDB & requêtes
- Schémas MongoDB init
- Requêtes MongoDB JS
- Dépendance networkx
- Dépendance pandas
- Dépendance plotly
- Dépendance pytest

## God Nodes (most connected - your core abstractions)
1. `LogisticsGraphEngine` - 24 edges
2. `run_all_benchmarks()` - 17 edges
3. `get_mongo_db()` - 17 edges
4. `get_mongo_client()` - 16 edges
5. `sync_mongo_to_neo4j()` - 15 edges
6. `DeliveryDelayMLModel` - 14 edges
7. `get_neo4j_driver()` - 14 edges
8. `main()` - 13 edges
9. `get_graph_summary()` - 13 edges
10. `main()` - 12 edges

## Surprising Connections (you probably didn't know these)
- `Benchmark MongoDB explain(executionStats)` --semantically_similar_to--> `Benchmarks avant/après indexation`  [INFERRED] [semantically similar]
  reports/performance_benchmarks.md → docs/rapport_projet.md
- `test_neo4j_labels_relationships_and_volume()` --calls--> `get_graph_summary()`  [EXTRACTED]
  tests/test_project_requirements.py → src/db/neo4j_client.py
- `main()` --calls--> `sync_mongo_to_neo4j()`  [EXTRACTED]
  scripts/bootstrap.py → src/sync/mongo_to_neo4j.py
- `main()` --calls--> `DeliveryDelayMLModel`  [EXTRACTED]
  scripts/generate_analytics_report.py → src/algorithms/ml_delay_predictor.py
- `main()` --calls--> `get_mongo_client()`  [EXTRACTED]
  scripts/generate_analytics_report.py → src/db/mongo_client.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Stack de persistance polyglotte** — readme_mongodb, readme_neo4j, requirements_pymongo, requirements_neo4j_driver [INFERRED 0.85]
- **Analyse de topologie du réseau logistique** — docs_rapport_projet_dijkstra, docs_rapport_projet_astar, docs_rapport_projet_yen, docs_rapport_projet_betweenness, docs_rapport_projet_pagerank, docs_rapport_projet_louvain [EXTRACTED 1.00]
- **Stack analytique Python** — requirements_pandas, requirements_networkx, requirements_scikit_learn, requirements_plotly [INFERRED 0.75]

## Communities (26 total, 16 thin omitted)

### Community 0 - "Dépendances Python & benchmarks"
Cohesion: 0.07
Nodes (23): Benchmarks avant/après indexation, IXSCAN (index scan), Benchmark MongoDB explain(executionStats), Benchmark Neo4j PROFILE, NodeIndexSeek (index seek), main(), _extract_mongo_stage(), run_all_benchmarks() (+15 more)

### Community 1 - "Dashboard & tests Streamlit"
Cohesion: 0.07
Nodes (21): Dashboard interactif Streamlit, lifespan(), build_network_map(), init_services(), main(), get_mongo_client(), get_mongo_db(), get_mongo_queries_catalog() (+13 more)

### Community 2 - "Configuration Docker & Neo4j"
Cohesion: 0.07
Nodes (31): MONGO_INITDB_DATABASE, NEO4J_AUTH, NEO4J_PLUGINS, NEO4J_server_memory_heap_initial__size, NEO4J_server_memory_heap_max__size, NEO4J_server_memory_pagecache_size, interval, retries (+23 more)

### Community 3 - "Algorithmes de graphes & ML"
Cohesion: 0.08
Nodes (9): Dijkstra (routage composite), GradientBoosting, Louvain (communautés), PageRank, RandomForest, Simulation de rupture de hub, Yen K-Shortest Paths, _haversine_km() (+1 more)

### Community 4 - "API REST FastAPI"
Cohesion: 0.17
Nodes (15): API REST FastAPI (10 endpoints), communities(), critical_hubs(), DelayPredictRequest, DisruptionRequest, execute_cypher_query(), execute_mongo_query(), health_check() (+7 more)

### Community 5 - "Moteur d'analyse de graphes"
Cohesion: 0.16
Nodes (3): main(), LogisticsGraphEngine, test_critical_hubs_and_louvain_communities()

### Community 6 - "Synchronisation Neo4j & analytics"
Cohesion: 0.18
Nodes (8): Modélisation Neo4j (6 labels, 7 relations), Requêtes Cypher C1–C12, get_graph_summary(), get_neo4j_driver(), init_constraints_and_indexes(), _chunk(), sync_mongo_to_neo4j(), test_sync_idempotence()

### Community 7 - "Documentation architecture & pipeline"
Cohesion: 0.17
Nodes (12): Dashboard Streamlit + Plotly Geo, API REST FastAPI, Prédiction ML des retards, MongoDB (collections et $jsonSchema), Neo4j (topologie réseau), Pipeline bootstrap (données → Mongo → Neo4j → benchmarks), Routage multicritère (Dijkstra, A*, Yen), fastapi (+4 more)

### Community 8 - "Génération de présentation PPTX"
Cohesion: 0.19
Nodes (6): _add_bullets(), _add_header(), _add_kpi_card(), _add_table(), build_presentation(), _set_bg()

### Community 10 - "Modélisation MongoDB & requêtes"
Cohesion: 0.50
Nodes (4): Index uniques et composés MongoDB, Validation $jsonSchema stricte, Modélisation MongoDB (5 collections, 1 640 documents), Requêtes MongoDB M1–M10

## Knowledge Gaps
- **22 isolated node(s):** `Validation $jsonSchema stricte`, `Index uniques et composés MongoDB`, `Requêtes MongoDB M1–M10`, `Requêtes Cypher C1–C12`, `Yen K-Shortest Paths` (+17 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 140 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `LogisticsGraphEngine` connect `Moteur d'analyse de graphes` to `Dashboard & tests Streamlit`, `Algorithmes de graphes & ML`, `API REST FastAPI`, `Synchronisation Neo4j & analytics`?**
  _High betweenness centrality (0.081) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `LogisticsGraphEngine` (e.g. with `communities()` and `critical_hubs()`) actually correct?**
  _`LogisticsGraphEngine` has 5 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Validation $jsonSchema stricte`, `Index uniques et composés MongoDB`, `Requêtes MongoDB M1–M10` to the rest of the system?**
  _22 weakly-connected nodes found - possible missing edges._
- **Should `Dépendances Python & benchmarks` be split into smaller, more focused modules?**
  _Cohesion score 0.06666666666666667 - nodes in this community are weakly interconnected._
- **Why does `main()` connect `Moteur d'analyse de graphes` to `Dépendances Python & benchmarks`, `Modèle ML de prédiction des retards`, `Synchronisation Neo4j & analytics`, `Dashboard & tests Streamlit`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **Should `Dashboard & tests Streamlit` be split into smaller, more focused modules?**
  _Cohesion score 0.06693877551020408 - nodes in this community are weakly interconnected._
- **Why does `DeliveryDelayMLModel` connect `Modèle ML de prédiction des retards` to `Dashboard & tests Streamlit`, `Algorithmes de graphes & ML`, `API REST FastAPI`, `Moteur d'analyse de graphes`, `Synchronisation Neo4j & analytics`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
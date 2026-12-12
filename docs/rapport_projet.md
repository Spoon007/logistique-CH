# Rapport Technique — Projet 4 : Optimisation d'une Chaîne Logistique (MongoDB + Neo4j)

**Formation :** EMSI — 4IIR (Module NoSQL : Documents et Graphes)  
**Équipe (3 étudiants) :** `[Membre 1]` • `[Membre 2]` • `[Membre 3]`  
**Dépôt GitHub :** `https://github.com/Spoon007/logistique-CH`

---

## 1. Problématique et Contexte Métier

> **Problématique :** *Comment optimiser les itinéraires et repérer les points de fragilité d'un réseau logistique ?*

Les chaînes logistiques modernes combinent des **flux physiques multimodaux** (routier, ferroviaire, maritime, aérien) et des **données métier hétérogènes** (commandes multi-lignes, stocks par lots, contraintes chaîne du froid, pénalités SLA clients, certifications fournisseurs).

Pour ancrer le projet dans un cas réaliste, nous avons modélisé un **réseau logistique Euro-Méditerranéen centré sur le Maroc**, couvrant les principaux ports et hubs nationaux (*Tanger Med, Casablanca Port/Zenata/Nouaceur, Kénitra, Rabat, Marrakech, Fès, Meknès, Nador, Oujda, Agadir, Laâyoune, Dakhla*) ainsi que les gateways internationaux (*Algésiras, Valence, Marseille, Rotterdam, Gênes, Dakar*).

---

## 2. Justification des Choix de Modèles (Relationnel vs MongoDB vs Neo4j)

Pour chaque besoin métier, nous avons comparé trois paradigmes : le **modèle relationnel (SQL)**, le **modèle orienté documents (MongoDB)** et le **modèle orienté graphes (Neo4j)**.

| Besoin métier | Modèle Relationnel (SQL) | MongoDB (Documents) | Neo4j (Graphes) | Choix & Justification |
| :--- | :--- | :--- | :--- | :--- |
| **Commandes, lignes et historique de statuts** | Éclatement sur 4 tables (`orders`, `order_lines`, `constraints`, `status_history`), jointures systématiques à la lecture | Document autonome avec `lignes_commande[]`, `contraintes_livraison` et `historique_statuts[]` imbriqués | Inadapté aux structures imbriquées riches et tableaux d'événements | **MongoDB** : lecture atomique en 1 accès, schéma évolutif |
| **Fiches fournisseurs & sites hétérogènes** | Nombreuses colonnes `NULL` ou anti-pattern EAV pour attributs spécifiques (chaîne du froid, incoterms, rail, douane) | Attributs optionnels natifs (`conformite_chaine_froid`, `incoterm_defaut`) encadrés par `$jsonSchema` | Propriétés plates sans sous-documents imbriqués | **MongoDB** : flexibilité maîtrisée par validation stricte |
| **Tableaux de bord KPIs (CA, pénalités SLA, ruptures)** | `GROUP BY` + `JOIN` multiples coûteux sur données dénormalisées | Pipelines d'agrégation natifs (`$unwind`, `$group`, `$lookup`, `$facet`) très efficaces | Moins ergonomique pour les agrégations multi-facettes | **MongoDB** : agrégation analytique expressive et indexable |
| **Itinéraires multicritères multi-sauts (1..5 sauts)** | CTE récursives (`WITH RECURSIVE`) complexes, explosion des jointures et détection de cycles lourde | `$graphLookup` ne gère pas nativement les poids d'arêtes ni l'optimisation pondérée | *Index-free adjacency* ($O(1)$ par saut), parcours longueur variable `[:ROUTE_VERS*1..5]` | **Neo4j** : traversées multi-sauts rapides et naturelles |
| **Simulation de rupture & plateformes critiques** | Recalcul global très verbeux en SQL ; absence d'algorithmes de graphes natifs | Impossible d'analyser efficacement centralité ou points d'articulation | Exclusion dynamique de nœuds/arêtes, Betweenness Centrality, PageRank, Louvain | **Neo4j** : conçu pour la topologie et la résilience réseau |
| **Traçabilité bout-en-bout & propagation de ruptures** | 5 à 6 jointures successives (`fournisseur → produit → stock → entrepôt → commande → client`) | `$lookup` en cascade coûteux | Motifs Cypher lisibles en quelques lignes (`MATCH (c)-[:PASSE_COMMANDE]->...`) | **Neo4j** : requêtes relationnelles profondes lisibles et rapides |

**Conclusion architecturale :** L'architecture retenue suit le principe de **persistance polyglotte**. MongoDB joue le rôle de **système d'enregistrement documentaire** pour les données opérationnelles riches ; Neo4j exploite la **projection graphe** (synchronisée de manière idempotente via `MERGE`) pour l'optimisation d'itinéraires, l'analyse de fragilité et la traçabilité multi-sauts.

---

## 3. Modélisation MongoDB

### 3.1 Collections, Volumes et Choix Imbrication vs Référence

Nous avons conçu **5 collections** (exigence minimale : 4) totalisant **1 640 documents** (exigence minimale : 1 000), toutes protégées par un validateur **`$jsonSchema` strict** (`scripts/mongodb/01_init_schemas.js` et `src/db/mongo_client.py`).

| Collection | Volume | Imbrication (et justification) | Références (et justification) |
| :--- | ---: | :--- | :--- |
| `fournisseurs` | 60 | `contact`, `sla`, `coordonnees`, `certifications[]`, `conformite_chaine_froid` (relation 1:1 lue ensemble) | — |
| `entrepots` | 100 | `coordonnees`, `equipements` (chambre froide, douane, quais, rail — relation 1:1) | — |
| `clients` | 180 | `adresse`, `coordonnees`, `contraintes_sla` (données propres au client, bornées) | `entrepot_rattache_id` (référence N:1 vers `entrepots`, évite la duplication) |
| `stocks` | 500 | `produit` (snapshot produit fréquemment lu) et `lots[]` (1 à 3 lots bornés) | `entrepot_id`, `fournisseur_id` (mises à jour indépendantes des entités maîtres) |
| `commandes` | 800 | `lignes_commande[]` (1–4 lignes figées au prix de commande), `contraintes_livraison`, `historique_statuts[]` | `client_id`, `entrepot_origine_id`, `fournisseur_principal_id` (entités partagées) |

### 3.2 Intégrité et Indexation MongoDB
* **6 index uniques** : `ux_fournisseur_id`, `ux_entrepot_id`, `ux_client_id`, `ux_stock_id`, `ux_stock_entrepot_produit` (clé naturelle composée `(entrepot_id, produit.produit_id)`), `ux_commande_id`.
* **7 index composés** ciblant nos requêtes métier : `(statut, contraintes_livraison.priorite, date_commande)`, `(client_id, en_retard)`, `(entrepot_origine_id, mode_transport)`, `(statut_stock, produit.categorie, quantite_disponible)`, `(pays, statut, sla.taux_fiabilite)`, `(segment_tier, adresse.region)`, `(type_site, region, statut)`.

---

## 4. Modélisation Neo4j et Synchronisation Idempotente

### 4.1 Schéma Graphe (6 catégories de nœuds, 7 types de relations)

Exigence minimale : 5 catégories de nœuds, 5 types de relations, 500 nœuds, 1 500 relations.  
Notre graphe comporte **1 260 nœuds** et **6 340 relations** :

* **Nœuds (6 labels)** : `:Fournisseur` (60), `:Entrepot` (45), `:Plateforme` (55), `:Client` (180), `:Produit` (120), `:Commande` (800).
* **Relations (7 types)** :
  * `[:ROUTE_VERS]` (**1 356**) — corridors multimodaux orientés avec propriétés `route_id`, `mode_transport`, `distance_km`, `cout_mad`, `delai_h`, `capacite_tonnes`, `fiabilite`, `co2_kg`, `statut`.
  * `[:CONTIENT]` (**1 973**) — `(:Commande)-[:CONTIENT]->(:Produit)`
  * `[:PASSE_COMMANDE]` (**800**) — `(:Client)-[:PASSE_COMMANDE]->(:Commande)`
  * `[:EXPEDIEE_DE]` (**800**) — `(:Commande)-[:EXPEDIEE_DE]->(:Entrepot)`
  * `[:STOCKE]` (**500**) — `(:Entrepot)-[:STOCKE]->(:Produit)`
  * `[:FOURNIT_PRODUIT]` (**463**) — `(:Fournisseur)-[:FOURNIT_PRODUIT]->(:Produit)`
  * `[:APPROVISIONNE]` (**448**) — `(:Fournisseur)-[:APPROVISIONNE]->(:Entrepot)`

### 4.2 Contraintes, Index et Synchronisation `MERGE`
* **6 contraintes `IS UNIQUE`** sur les identifiants métier (`scripts/neo4j/01_constraints_indexes.cypher`) + **9 index secondaires** sur nœuds et relations (`region`, `statut`, `segment_tier`, `categorie`, `(statut, priorite)`, `(mode_transport, statut)`, `statut_stock`).
* **Synchronisation rejouable (`src/sync/mongo_to_neo4j.py`)** : utilise `UNWIND $batch AS row MERGE (...) SET ...`. Exécuté deux fois consécutivement lors du bootstrap et des tests automatisés, le graphe conserve exactement **1 260 nœuds et 6 340 relations (0 doublon)**.

---

## 5. Requêtes Documentées (10 MongoDB + 12 Cypher)

* **MongoDB (`scripts/mongodb/02_queries.js` & `src/queries/mongo_queries.py`)** :
  * `M1`–`M5` : filtres composés sur commandes chaîne du froid, stocks critiques, fournisseurs à risque, clients PLATINUM, plateformes saturées.
  * `M6` (`$group`) : coût moyen, délai moyen et taux de retard par mode de transport et priorité.
  * `M7` (`$lookup` + `$group`) : exposition financière aux pénalités SLA par client.
  * `M8` (`$unwind` + `$group`) : chiffre d'affaires, tonnage et retards par catégorie produit.
  * `M9` (`$facet` + `$lookup`) : tableau de bord multi-axes des stocks et top entrepôts exposés en un seul pipeline.
  * `M10` (`$lookup` + `$group`) : audit des fournisseurs associés aux stocks en alerte/rupture.
* **Cypher (`scripts/neo4j/02_queries.cypher` & `src/queries/neo4j_queries.py`)** :
  * `C1` : itinéraires multicritères optimaux (longueur variable `*1..4`, anti-cycles, score composite).
  * `C2` : simulation de rupture d'une plateforme et itinéraires alternatifs.
  * `C3`–`C4` : connectivité multimodale des plateformes et impact en cascade sur entrepôts/clients/CA.
  * `C5`–`C6` : clients à faible redondance d'accès et traçabilité complète Fournisseur → Client.
  * `C7`–`C8` : propagation des ruptures de stock vers les commandes actives et recommandation d'entrepôt alternatif (transfert inter-entrepôts).
  * `C9`–`C12` : benchmark multimodal, risque de mono-approvisionnement (*Single Sourcing*), goulots portuaires internationaux et corridors congestionnés.

---

## 6. Algorithmes de Graphes et Analyse Comparative

Les algorithmes sont exécutés directement sur le graphe extrait de Neo4j (`src/algorithms/graph_analytics.py`), accompagnés de leurs équivalents **Neo4j GDS** dans `scripts/neo4j/03_gds_algorithms.cypher`.

### 6.1 Comparaison Routage Multicritère : Dijkstra vs A\* vs Yen's K-Shortest

Cas d'étude : **Tanger Med (`PLT-001`) → Agadir Souss (`PLT-021`)** :

| Approche | Itinéraire retenu | Modes | Coût (MAD) | Délai (h) | CO₂ (kg) | Temps |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| **Dijkstra (Composite)** | Tanger Med → Casablanca Port → Agadir | Ferroviaire, Routier | 8 455,93 | 15,13 | 517,1 | 20,21 ms |
| **A\* (Haversine)** | Tanger Med → Casablanca Port → Agadir | Ferroviaire, Routier | 8 455,93 | 15,13 | 517,1 | **1,53 ms** |
| **Optimum pur Coût / CO₂** | Tanger Med → Casablanca Port → Agadir | Maritime, Maritime | **7 181,25** | 31,48 | **149,3** | — |
| **Optimum pur Délai** | Tanger Med → Algésiras → Casa Nouaceur → Agadir | Maritime, Aérien, Aérien | 33 909,90 | **5,92** | 1 877,6 | — |

**Interprétation critique :**
* L'heuristique géographique Haversine (borne inférieure admissible) permet à **A\*** de retrouver exactement l'optimum de **Dijkstra** tout en réduisant le temps de calcul d'un facteur **> 13×** (`1,53 ms` vs `20,21 ms`).
* Le compromis Pareto montre clairement l'intérêt du multicritère : l'itinéraire purement rapide (Aérien) coûte **4,7× plus cher** et émet **12,5× plus de CO₂** que le Maritime, tandis que la solution composite Rail+Route divise le délai maritime par 2 pour seulement +18% de coût.
* **Yen's K-Shortest Paths** fournit instantanément 3 itinéraires alternatifs distincts (`6,59 ms`) prêts en cas d'incident.

### 6.2 Comparaison Points de Fragilité : Betweenness Centrality vs PageRank vs Impact Réel

Nous avons comparé **Betweenness Centrality pondérée** et **PageRank** à un **indice de fragilité réel** mesuré en simulant la suppression individuelle de chaque hub et en recalculant toutes les paires Origine-Destination entre les 35 hubs majeurs :

| Hub | Ville | Degré | Betweenness | PageRank | % Paires impactées | +Délai moy. | Indice Fragilité |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `PLT-005` | Casablanca Nouaceur | 32 | **0,4703** | 0,0163 | **54,37%** | **+21,73 h** | **76,09** |
| `PLT-006` | Casablanca Zenata | 28 | 0,3264 | 0,0142 | 36,27% | +1,24 h | 30,88 |
| `PLT-001` | Tanger Med | 38 | 0,3285 | 0,0457 | 28,97% | +3,51 h | 28,44 |
| `PLT-004` | Casablanca Port | 38 | 0,2107 | **0,0514** | 21,03% | +2,97 h | 21,28 |
| `PLT-021` | Agadir Souss | 14 | 0,1323 | 0,0084 | 12,92% | +3,71 h | 15,90 |
| `PLT-019` | Nador West Med | 32 | 0,1766 | 0,0439 | 11,05% | +3,56 h | 14,18 |

* **Corrélation de rang de Spearman :**
  * **Betweenness ↔ Fragilité réelle = `0,935`** (très forte corrélation)
  * **PageRank ↔ Fragilité réelle = `0,238`** (corrélation faible)
* **Enseignement majeur :** PageRank favorise les nœuds à fort degré local (ex. *Casablanca Port* ou *Nador West Med*), mais sous-estime des hubs de transit rapides comme *Casablanca Nouaceur* (`PLT-005`, hub aérien/routier central). **Betweenness Centrality** est donc nettement plus pertinent que PageRank pour identifier les goulets d'étranglement logistiques.
* **Communautés Louvain (Bonus) :** Détection de **9 clusters régionaux** avec une **modularité élevée de `0,7817`** et **68 corridors ponts** inter-clusters à surveiller en priorité.

### 6.3 Simulation de Rupture : Panne de Casablanca Port (`PLT-004`)
* **5 corridors stratégiques sur 9** doivent être reroutés (0 rupture totale grâce à la redondance ferroviaire/routière vers Zenata et Mohammédia).
* **Surcoût moyen :** `+1 543,10 MAD` par expédition reroutée.
* **Exposition opérationnelle :** **272 commandes**, **102 clients** et **26,26 millions MAD** de chiffre d'affaires exposés.
* **Score global de résilience :** **88,9 / 100**.

---

## 7. Benchmarks de Performance (Avant / Après Indexation)

Mesures automatisées (`src/benchmarks/run_benchmarks.py`) avant et après création des index composés/secondaires :

### 7.1 MongoDB — `explain("executionStats")`

| Requête | Collection | Retournés | Plan Avant | Plan Après | Docs Avant | Docs Après | Réduction |
| :--- | :--- | ---: | :--- | :--- | ---: | ---: | ---: |
| `B_M1` : Commandes RETARDEE + URGENTE | `commandes` | 18 | `COLLSCAN` | `IXSCAN` | 800 | 18 | **-97,8%** |
| `B_M2` : Stocks RUPTURE/ALERTE Pharma | `stocks` | 20 | `COLLSCAN` | `IXSCAN` | 500 | 20 | **-96,0%** |
| `B_M3` : Retards client `CLI-010` | `commandes` | 0 | `COLLSCAN` | `IXSCAN` | 800 | 0 | **-100,0%** |
| `B_M4` : Fournisseurs actifs Maroc | `fournisseurs` | 40 | `COLLSCAN` | `IXSCAN` | 60 | 40 | **-33,3%** |
| `B_M5` : Clients PLATINUM Casablanca | `clients` | 6 | `COLLSCAN` | `IXSCAN` | 180 | 6 | **-96,7%** |

### 7.2 Neo4j — `PROFILE`

| Requête Cypher | Lignes | Opérateur Avant | Opérateur Après | dbHits Avant | dbHits Après | Réduction |
| :--- | ---: | :--- | :--- | ---: | ---: | ---: |
| `B_N1` : Plateformes Casablanca-Settat | 8 | `NodeByLabelScan` | `NodeIndexSeek` | 127 | 25 | **-80,3%** |
| `B_N2` : Clients PLATINUM + commandes | 42 | `NodeByLabelScan` | `NodeIndexSeek` | 939 | 620 | **-34,0%** |
| `B_N3` : Commandes RETARDEE + URGENTE | 18 | `NodeByLabelScan` | `NodeIndexSeek` | 1 671 | 73 | **-95,6%** |
| `B_N4` : Stocks ALERTE Pharma | 20 | `NodeByLabelScan` | `NodeIndexSeek` | 547 | 327 | **-40,2%** |
| `B_N5` : Corridors Ferroviaire actifs | 20 | `DirectedRelationshipTypeScan` | `DirectedRelationshipIndexSeek` | 2 775 | 61 | **-97,8%** |

---

## 8. Bonus Implémentés : Machine Learning, API REST et Visualisation Interactive

1. **Machine Learning (`src/algorithms/ml_delay_predictor.py`)** — Comparaison `RandomForest` vs `GradientBoosting` sur les 800 commandes (split stratifié 78% / 22%) :
   * **Régression (délai réel en heures) :** `GradientBoostingRegressor` obtient **$R^2 = 0,8333$**, `MAE = 2,57 h`, `RMSE = 3,22 h` (supérieur à `RandomForestRegressor` : $R^2 = 0,7605$).
   * **Classification (risque de dépassement SLA) :** `Accuracy = 95,45%`, **`ROC-AUC = 0,9787`** (`RandomForestClassifier`) et `0,9700` (`GradientBoostingClassifier`).
   * **Variables les plus influentes :** `distance_estimee_km` (36,7%), `poids_total_kg` (36,2%), `chaine_froid` (6,4%), `mode_transport_Aérien` (5,6%).
2. **API REST FastAPI (`src/api/main.py`)** : 10 endpoints documentés via Swagger/OpenAPI (`/docs`).
3. **Dashboard Interactif Streamlit + Plotly Geo (`src/dashboard/app.py`)** : 6 onglets avec cartographie interactive Euro-Maroc, optimisation multicritère en temps réel, simulation de panne et simulateur de risque ML.

---

## 9. Validation des Résultats et Analyse des Limites

### Validation
Une suite de **12 tests automatisés (`tests/test_project_requirements.py`)** vérifie de bout en bout :
* l'application effective de `$jsonSchema` (rejet des documents invalides par `WriteError`),
* les contraintes d'unicité (`DuplicateKeyError`),
* le respect strict des seuils volumétriques,
* l'idempotence de la synchronisation `MERGE`,
* l'exécution sans erreur des 10 requêtes MongoDB, 12 requêtes Cypher, algorithmes de graphes, modèle ML et endpoints FastAPI.

### Limites identifiées et perspectives
1. **Données synthétiques :** Le jeu de données déterministe (`seed=42`) reproduit une topologie réaliste mais ne remplace pas des flux réels temps réel (télémétrie GPS, API trafic/météo, données portuaires AIS).
2. **Synchronisation batch vs temps réel :** Le script `MERGE` fonctionne en mode batch rejouable ; en production, une architecture événementielle (**MongoDB Change Streams → Kafka → Neo4j Sink Connector**) réduirait la latence de synchronisation à moins d'une seconde.
3. **Capacités et congestion dynamique :** Dijkstra/A\* optimisent chaque commande indépendamment sans contrainte globale de capacité cumulée ; une extension vers un solveur d'optimisation de flots multi-commodités (programmation linéaire) permettrait de gérer la saturation simultanée des hubs.
4. **Déséquilibre de classes ML :** Le taux de retard étant de `6,9%`, la précision globale (95,5%) et le ROC-AUC (0,98) sont excellents mais le F1-score (`0,56`) bénéficierait d'un rééchantillonnage (SMOTE / `class_weight='balanced'`) et d'un historique pluriannuel plus volumineux.

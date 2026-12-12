# Benchmarks de Performance — Avant / Après Indexation

## 1. MongoDB — `explain("executionStats")`

| Requête | Collection | Retournés | Plan Avant | Plan Après | Docs examinés Avant | Docs examinés Après | Réduction docs |
| :--- | :--- | ---: | :--- | :--- | ---: | ---: | ---: |
| B_M1: Commandes RETARDEE + priorité URGENTE triées par date | `commandes` | 18 | `COLLSCAN` | `IXSCAN` | 800 | 18 | **97.8%** |
| B_M2: Stocks en RUPTURE/ALERTE catégorie Pharmaceutique | `stocks` | 20 | `COLLSCAN` | `IXSCAN` | 500 | 20 | **96.0%** |
| B_M3: Commandes en retard pour un client spécifique (CLI-010) | `commandes` | 0 | `COLLSCAN` | `IXSCAN` | 800 | 0 | **100.0%** |
| B_M4: Fournisseurs actifs au Maroc triés par fiabilité | `fournisseurs` | 40 | `COLLSCAN` | `IXSCAN` | 60 | 40 | **33.3%** |
| B_M5: Clients PLATINUM en région Casablanca-Settat | `clients` | 6 | `COLLSCAN` | `IXSCAN` | 180 | 6 | **96.7%** |

## 2. Neo4j — `PROFILE` (dbHits & Plan d'exécution)

| Requête Cypher | Lignes | Opérateur Avant | Opérateur Après | dbHits Avant | dbHits Après | Réduction dbHits |
| :--- | ---: | :--- | :--- | ---: | ---: | ---: |
| B_N1: Plateformes en région Casablanca-Settat | 8 | `NodeByLabelScan@neo4j` | `NodeIndexSeek@neo4j` | 127 | 25 | **80.3%** |
| B_N2: Clients PLATINUM avec leurs commandes | 42 | `NodeByLabelScan@neo4j` | `NodeIndexSeek@neo4j` | 939 | 620 | **34.0%** |
| B_N3: Commandes RETARDEE de priorité URGENTE | 18 | `NodeByLabelScan@neo4j` | `NodeIndexSeek@neo4j` | 1671 | 73 | **95.6%** |
| B_N4: Produits catégorie Pharmaceutique en alerte/rupture | 20 | `NodeByLabelScan@neo4j` | `NodeIndexSeek@neo4j` | 547 | 327 | **40.2%** |
| B_N5: Corridors Ferroviaire actifs | 20 | `DirectedRelationshipTypeScan@neo4j` | `DirectedRelationshipIndexSeek@neo4j` | 2775 | 61 | **97.8%** |

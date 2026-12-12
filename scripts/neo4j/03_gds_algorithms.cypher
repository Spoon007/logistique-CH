// =============================================================================
// Projet 4 — Optimisation d'une chaîne logistique
// Équivalents Neo4j Graph Data Science (GDS) pour référence académique
// (Note : l'application Python exécute aussi ces algorithmes via NetworkX
// directement sur les données extraites de Neo4j pour garantir une exécution
// portable sur Neo4j Community sans dépendance au plugin GDS.)
// =============================================================================

// 1. Projection en mémoire du graphe logistique
CALL gds.graph.project(
  'reseau_logistique',
  ['Fournisseur', 'Plateforme', 'Entrepot', 'Client'],
  {
    ROUTE_VERS: {
      orientation: 'NATURAL',
      properties: ['cout_mad', 'delai_h', 'distance_km', 'fiabilite']
    }
  }
);

// 2. Dijkstra pondéré par coût (Tanger Med -> Agadir)
MATCH (source:Plateforme {entrepot_id: 'PLT-001'}), (target:Plateforme {entrepot_id: 'PLT-021'})
CALL gds.shortestPath.dijkstra.stream('reseau_logistique', {
  sourceNode: source,
  targetNode: target,
  relationshipWeightProperty: 'cout_mad'
})
YIELD index, totalCost, nodeIds, costs
RETURN index, totalCost, [id IN nodeIds | gds.util.asNode(id).nom] AS chemin, costs;

// 3. Yen's K-Shortest Paths (3 itinéraires alternatifs optimaux en délai)
MATCH (source:Plateforme {entrepot_id: 'PLT-001'}), (target:Plateforme {entrepot_id: 'PLT-021'})
CALL gds.shortestPath.yens.stream('reseau_logistique', {
  sourceNode: source,
  targetNode: target,
  k: 3,
  relationshipWeightProperty: 'delai_h'
})
YIELD index, totalCost, nodeIds
RETURN index, round(totalCost, 2) AS delai_total_h, [id IN nodeIds | gds.util.asNode(id).nom] AS chemin;

// 4. Betweenness Centrality (détection des plateformes goulets d'étranglement)
CALL gds.betweenness.stream('reseau_logistique')
YIELD nodeId, score
WITH gds.util.asNode(nodeId) AS n, score
WHERE n:Plateforme OR n:Entrepot
RETURN n.entrepot_id AS id, n.nom AS nom, n.ville AS ville, round(score, 2) AS betweenness_score
ORDER BY betweenness_score DESC
LIMIT 15;

// 5. PageRank (importance structurelle des hubs dans les flux)
CALL gds.pageRank.stream('reseau_logistique')
YIELD nodeId, score
WITH gds.util.asNode(nodeId) AS n, score
WHERE n:Plateforme OR n:Entrepot
RETURN n.entrepot_id AS id, n.nom AS nom, n.ville AS ville, round(score, 4) AS pagerank_score
ORDER BY pagerank_score DESC
LIMIT 15;

// 6. Louvain Community Detection (clusters régionaux logistiques)
CALL gds.louvain.stream('reseau_logistique')
YIELD nodeId, communityId
WITH gds.util.asNode(nodeId) AS n, communityId
RETURN communityId, count(*) AS taille_cluster, collect(DISTINCT n.region)[0..4] AS regions
ORDER BY taille_cluster DESC;

// 7. Nettoyage de la projection GDS
CALL gds.graph.drop('reseau_logistique');

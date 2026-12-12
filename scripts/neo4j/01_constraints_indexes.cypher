// =============================================================================
// Projet 4 — Optimisation d'une chaîne logistique
// Script Neo4j : Contraintes d'unicité (6 catégories de nœuds) et index
// Exécution : cypher-shell -u neo4j -p logistique_password -f scripts/neo4j/01_constraints_indexes.cypher
// =============================================================================

// 1. Contraintes d'unicité sur identifiants métier (intégrité + index automatique)
CREATE CONSTRAINT ux_fournisseur_id IF NOT EXISTS
FOR (f:Fournisseur) REQUIRE f.fournisseur_id IS UNIQUE;

CREATE CONSTRAINT ux_entrepot_id IF NOT EXISTS
FOR (e:Entrepot) REQUIRE e.entrepot_id IS UNIQUE;

CREATE CONSTRAINT ux_plateforme_id IF NOT EXISTS
FOR (p:Plateforme) REQUIRE p.entrepot_id IS UNIQUE;

CREATE CONSTRAINT ux_client_id IF NOT EXISTS
FOR (c:Client) REQUIRE c.client_id IS UNIQUE;

CREATE CONSTRAINT ux_produit_id IF NOT EXISTS
FOR (pr:Produit) REQUIRE pr.produit_id IS UNIQUE;

CREATE CONSTRAINT ux_commande_id IF NOT EXISTS
FOR (cmd:Commande) REQUIRE cmd.commande_id IS UNIQUE;

// 2. Index secondaires sur propriétés de filtrage fréquent (mesurés avant/après via PROFILE)
CREATE INDEX ix_plateforme_region IF NOT EXISTS
FOR (p:Plateforme) ON (p.region);

CREATE INDEX ix_plateforme_statut IF NOT EXISTS
FOR (p:Plateforme) ON (p.statut);

CREATE INDEX ix_entrepot_region IF NOT EXISTS
FOR (e:Entrepot) ON (e.region);

CREATE INDEX ix_client_tier IF NOT EXISTS
FOR (c:Client) ON (c.segment_tier);

CREATE INDEX ix_client_region IF NOT EXISTS
FOR (c:Client) ON (c.region);

CREATE INDEX ix_produit_categorie IF NOT EXISTS
FOR (pr:Produit) ON (pr.categorie);

CREATE INDEX ix_commande_statut_priorite IF NOT EXISTS
FOR (cmd:Commande) ON (cmd.statut, cmd.priorite);

CREATE INDEX ix_route_mode_statut IF NOT EXISTS
FOR ()-[r:ROUTE_VERS]-() ON (r.mode_transport, r.statut);

CREATE INDEX ix_stocke_statut IF NOT EXISTS
FOR ()-[r:STOCKE]-() ON (r.statut_stock);

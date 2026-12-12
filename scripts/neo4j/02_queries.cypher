// =============================================================================
// Projet 4 — Optimisation d'une chaîne logistique
// 12 Requêtes Cypher documentées : parcours de longueur variable, motifs complexes,
// MATCH, OPTIONAL MATCH, WITH, WHERE, UNWIND, COLLECT et agrégations.
// =============================================================================

// C1 — Itinéraires multicritères optimaux (coût, délai, fiabilité) entre Tanger Med (PLT-001) et Agadir (PLT-021)
MATCH path = (o:Plateforme {entrepot_id: 'PLT-001'})-[rels:ROUTE_VERS*1..4]->(d:Plateforme {entrepot_id: 'PLT-021'})
WHERE ALL(r IN rels WHERE r.statut = 'ACTIF')
WITH path, rels, nodes(path) AS ns
WHERE ALL(i IN range(0, size(ns)-2) WHERE NOT ns[i] IN ns[i+1..])
WITH [n IN ns | n.entrepot_id + ' (' + n.ville + ')'] AS etapes,
     [r IN rels | r.mode_transport] AS modes,
     length(path) AS nb_sauts,
     reduce(c = 0.0, r IN rels | c + r.cout_mad) AS cout_total_mad,
     reduce(t = 0.0, r IN rels | t + r.delai_h) AS delai_total_h,
     reduce(f = 1.0, r IN rels | f * r.fiabilite) AS fiabilite_globale
RETURN etapes, modes, nb_sauts,
       round(cout_total_mad, 2) AS cout_total_mad,
       round(delai_total_h, 2) AS delai_total_h,
       round(fiabilite_globale, 3) AS fiabilite_globale,
       round(0.4*(cout_total_mad/15000.0) + 0.4*(delai_total_h/48.0) + 0.2*(1.0-fiabilite_globale), 4) AS score_composite
ORDER BY score_composite ASC
LIMIT 10;

// C2 — Simulation de rupture de Casablanca Zenata (PLT-006) : itinéraires alternatifs PLT-001 -> PLT-012
MATCH path = (o:Plateforme {entrepot_id: 'PLT-001'})-[rels:ROUTE_VERS*1..5]->(d:Plateforme {entrepot_id: 'PLT-012'})
WHERE NONE(n IN nodes(path) WHERE n.entrepot_id = 'PLT-006')
  AND ALL(r IN rels WHERE r.statut <> 'FERME')
WITH path, rels, nodes(path) AS ns
WHERE ALL(i IN range(0, size(ns)-2) WHERE NOT ns[i] IN ns[i+1..])
RETURN [n IN ns | n.entrepot_id + ' (' + n.ville + ')'] AS itineraire_alternatif,
       [r IN rels | r.mode_transport] AS modes,
       length(path) AS nb_sauts,
       round(reduce(c = 0.0, r IN rels | c + r.cout_mad), 2) AS cout_total_mad,
       round(reduce(t = 0.0, r IN rels | t + r.delai_h), 2) AS delai_total_h
ORDER BY delai_total_h ASC, cout_total_mad ASC
LIMIT 8;

// C3 — Plateformes critiques par connectivité totale et multimodalité
MATCH (p:Plateforme)
OPTIONAL MATCH (p)-[out_r:ROUTE_VERS]->()
OPTIONAL MATCH ()-[in_r:ROUTE_VERS]->(p)
WITH p, count(DISTINCT out_r) AS deg_sortant, count(DISTINCT in_r) AS deg_entrant,
     collect(DISTINCT out_r.mode_transport) AS modes_disponibles
RETURN p.entrepot_id, p.nom, p.ville, p.region,
       deg_entrant, deg_sortant, (deg_entrant + deg_sortant) AS degre_total,
       size(modes_disponibles) AS nb_modes, modes_disponibles
ORDER BY degre_total DESC
LIMIT 15;

// C4 — Impact en cascade de la panne d'une plateforme sur entrepôts, clients et CA
MATCH (p:Plateforme {entrepot_id: 'PLT-006'})-[:ROUTE_VERS*1..2]->(e:Entrepot)
OPTIONAL MATCH (e)<-[:EXPEDIEE_DE]-(cmd:Commande)<-[:PASSE_COMMANDE]-(c:Client)
RETURN p.nom AS plateforme_sinistree, e.entrepot_id, e.nom, e.ville,
       count(DISTINCT c) AS nb_clients_exposes,
       count(DISTINCT cmd) AS nb_commandes_exposees,
       round(sum(coalesce(cmd.montant_total_mad, 0.0)), 2) AS ca_expose_mad
ORDER BY ca_expose_mad DESC
LIMIT 15;

// C5 — Clients fragiles à faible redondance d'accès
MATCH (c:Client)
OPTIONAL MATCH (src)-[r:ROUTE_VERS]->(c)
WITH c, count(r) AS nb_routes_acces, collect(DISTINCT src.nom) AS origines
OPTIONAL MATCH (c)-[:PASSE_COMMANDE]->(cmd:Commande)
WITH c, nb_routes_acces, origines, count(cmd) AS nb_commandes,
     round(sum(coalesce(cmd.montant_total_mad, 0.0)), 2) AS ca_client_mad
WHERE nb_routes_acces <= 3
RETURN c.client_id, c.nom, c.segment_tier, c.ville, nb_routes_acces, nb_commandes, ca_client_mad, origines
ORDER BY nb_routes_acces ASC, ca_client_mad DESC
LIMIT 15;

// C6 — Traçabilité bout-en-bout des commandes urgentes en retard
MATCH (c:Client)-[:PASSE_COMMANDE]->(cmd:Commande {en_retard: true})-[:EXPEDIEE_DE]->(e:Entrepot)
WHERE cmd.priorite IN ['URGENTE', 'HAUTE']
MATCH (cmd)-[:CONTIENT]->(pr:Produit)
OPTIONAL MATCH (f:Fournisseur)-[:FOURNIT_PRODUIT]->(pr)
RETURN cmd.commande_id, cmd.priorite, c.nom AS client, e.nom AS entrepot,
       round(cmd.delai_reel_h - cmd.delai_max_h, 2) AS depassement_h,
       collect(DISTINCT pr.categorie) AS categories,
       collect(DISTINCT f.nom)[0..3] AS fournisseurs
ORDER BY depassement_h DESC
LIMIT 15;

// C7 — Propagation des ruptures de stock vers les commandes actives
MATCH (e:Entrepot)-[st:STOCKE]->(pr:Produit)
WHERE st.statut_stock IN ['RUPTURE', 'CRITIQUE', 'ALERTE']
OPTIONAL MATCH (cmd:Commande)-[:EXPEDIEE_DE]->(e)
WHERE (cmd)-[:CONTIENT]->(pr) AND cmd.statut IN ['EN_PREPARATION', 'PLANIFIEE', 'RETARDEE']
OPTIONAL MATCH (c:Client)-[:PASSE_COMMANDE]->(cmd)
RETURN e.entrepot_id, e.ville, pr.produit_id, pr.nom, st.statut_stock, st.quantite,
       count(DISTINCT cmd) AS nb_commandes_impactees,
       collect(DISTINCT c.nom)[0..4] AS clients_impactes
ORDER BY nb_commandes_impactees DESC, st.quantite ASC
LIMIT 15;

// C8 — Recommandation d'entrepôt alternatif pour transfert inter-entrepôts
MATCH (e_rupt:Entrepot)-[st_ko:STOCKE]->(pr:Produit)
WHERE st_ko.statut_stock IN ['RUPTURE', 'CRITIQUE']
MATCH (e_src:Entrepot)-[st_ok:STOCKE]->(pr)
WHERE e_src <> e_rupt AND st_ok.statut_stock = 'OK' AND st_ok.quantite > st_ok.seuil_alerte
MATCH path = (e_src)-[rels:ROUTE_VERS*1..2]->(e_rupt)
WITH e_rupt, pr, e_src, st_ok,
     round(reduce(c = 0.0, r IN rels | c + r.cout_mad), 2) AS cout_transfert_mad,
     round(reduce(t = 0.0, r IN rels | t + r.delai_h), 2) AS delai_transfert_h
ORDER BY cout_transfert_mad ASC, delai_transfert_h ASC
WITH e_rupt, pr, collect({src: e_src.entrepot_id, ville: e_src.ville, cout: cout_transfert_mad, delai: delai_transfert_h})[0] AS best
RETURN e_rupt.entrepot_id AS entrepot_rupture, pr.produit_id, pr.nom,
       best.src AS entrepot_source, best.ville AS ville_source, best.cout AS cout_mad, best.delai AS delai_h
ORDER BY delai_h ASC
LIMIT 15;

// C9 — Comparaison des corridors multimodaux
MATCH ()-[r:ROUTE_VERS]->()
RETURN r.mode_transport AS mode,
       count(r) AS nb_corridors,
       round(avg(r.distance_km), 1) AS dist_moy_km,
       round(avg(r.cout_mad), 2) AS cout_moy_mad,
       round(avg(r.delai_h), 2) AS delai_moy_h,
       round(avg(r.fiabilite), 3) AS fiabilite_moy,
       round(avg(r.co2_kg), 1) AS co2_moy_kg
ORDER BY nb_corridors DESC;

// C10 — Risque de mono-approvisionnement (Single Sourcing)
MATCH (f:Fournisseur)-[:FOURNIT_PRODUIT]->(pr:Produit)
WITH pr, collect(DISTINCT f) AS fournisseurs
WHERE size(fournisseurs) <= 2
UNWIND fournisseurs AS f
OPTIONAL MATCH (e:Entrepot)-[st:STOCKE]->(pr)
RETURN f.fournisseur_id, f.nom, f.pays, f.score_risque, pr.produit_id, pr.categorie,
       size(fournisseurs) AS nb_fournisseurs,
       round(sum(coalesce(st.valeur_mad, 0.0)), 2) AS valeur_exposee_mad
ORDER BY nb_fournisseurs ASC, f.score_risque DESC
LIMIT 15;

// C11 — Goulots d'entrée portuaires marocains pour les flux internationaux
MATCH (f:Fournisseur)-[:ROUTE_VERS]->(p_intl:Plateforme)-[:ROUTE_VERS]->(p_ma:Plateforme {pays: 'Maroc'})-[:ROUTE_VERS*1..2]->(e:Entrepot)
WHERE f.pays <> 'Maroc'
RETURN p_ma.entrepot_id, p_ma.nom, p_ma.ville,
       count(DISTINCT f) AS nb_fournisseurs_etrangers,
       count(DISTINCT e) AS nb_entrepots_desservis,
       collect(DISTINCT f.pays) AS pays_origine
ORDER BY nb_entrepots_desservis DESC;

// C12 — Corridors congestionnés impactant les clients PLATINUM / GOLD
MATCH (a)-[r:ROUTE_VERS {statut: 'CONGESTIONNE'}]->(b)
OPTIONAL MATCH (b)-[:ROUTE_VERS*0..1]->(c:Client)
WHERE c.segment_tier IN ['PLATINUM', 'GOLD']
RETURN r.route_id, coalesce(a.nom, a.ville) AS origine, coalesce(b.nom, b.ville) AS destination,
       r.mode_transport, r.delai_h, count(DISTINCT c) AS nb_clients_prioritaires_aval
ORDER BY nb_clients_prioritaires_aval DESC, r.delai_h DESC
LIMIT 15;

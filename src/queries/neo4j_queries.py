"""12 documented Cypher queries for Projet 4: Optimisation d'une chaîne logistique.

Demonstrates mastery of:
  - Variable-length paths ([:ROUTE_VERS*1..5])
  - Complex multi-hop patterns across 6 node labels & 7 relationship types
  - MATCH, OPTIONAL MATCH, WITH, WHERE, UNWIND, COLLECT, and aggregations
  - Multi-criteria routing (cost, delay, composite score), disruption simulation,
    alternative paths, critical platforms, and shortage propagation.
"""

from __future__ import annotations

from typing import Any
from neo4j import Driver

from src.config import settings


CYPHER_QUERIES: dict[str, dict[str, Any]] = {
    "C1": {
        "title": "Itinéraires multicritères optimaux entre deux plateformes (coût, délai, score composite)",
        "category": "Parcours longueur variable & multicritères",
        "description": "Recherche des chemins de 1 à 4 sauts entre deux hubs en calculant coût total, délai total, CO2, fiabilité produit et score multicritère.",
        "default_params": {"origin_id": "PLT-001", "target_id": "PLT-021", "w_cost": 0.4, "w_delay": 0.4, "w_risk": 0.2},
        "cypher": """
            MATCH path = (o {entrepot_id: $origin_id})-[rels:ROUTE_VERS*1..4]->(d {entrepot_id: $target_id})
            WHERE ALL(r IN rels WHERE r.statut = 'ACTIF')
              AND size(apoc.coll.toSet([n IN nodes(path) | coalesce(n.entrepot_id, n.client_id, n.fournisseur_id)])) = size(nodes(path))
            WITH path, rels,
                 [n IN nodes(path) | coalesce(n.nom, n.ville)] AS etapes,
                 [r IN rels | r.mode_transport] AS modes,
                 reduce(c = 0.0, r IN rels | c + r.cout_mad) AS cout_total_mad,
                 reduce(t = 0.0, r IN rels | t + r.delai_h) AS delai_total_h,
                 reduce(dist = 0.0, r IN rels | dist + r.distance_km) AS distance_totale_km,
                 reduce(co2 = 0.0, r IN rels | co2 + r.co2_kg) AS co2_total_kg,
                 reduce(fiab = 1.0, r IN rels | fiab * r.fiabilite) AS fiabilite_globale
            WITH etapes, modes, length(path) AS nb_sauts,
                 round(cout_total_mad, 2) AS cout_total_mad,
                 round(delai_total_h, 2) AS delai_total_h,
                 round(distance_totale_km, 1) AS distance_totale_km,
                 round(co2_total_kg, 1) AS co2_total_kg,
                 round(fiabilite_globale, 3) AS fiabilite_globale,
                 round($w_cost * (cout_total_mad / 15000.0) + $w_delay * (delai_total_h / 48.0) + $w_risk * (1.0 - fiabilite_globale), 4) AS score_composite
            RETURN etapes, modes, nb_sauts, cout_total_mad, delai_total_h, distance_totale_km, co2_total_kg, fiabilite_globale, score_composite
            ORDER BY score_composite ASC
            LIMIT 10
        """,
    },
    "C2": {
        "title": "Simulation de rupture d'une plateforme : itinéraires alternatifs sans passer par le hub défaillant",
        "category": "Simulation de rupture & résilience",
        "description": "Exclut une plateforme en panne (ex: Casablanca Zenata PLT-006) et calcule les meilleurs itinéraires de contournement.",
        "default_params": {"origin_id": "PLT-001", "target_id": "PLT-012", "failed_node_id": "PLT-006"},
        "cypher": """
            MATCH path = (o {entrepot_id: $origin_id})-[rels:ROUTE_VERS*1..5]->(d {entrepot_id: $target_id})
            WHERE NONE(n IN nodes(path) WHERE n.entrepot_id = $failed_node_id)
              AND ALL(r IN rels WHERE r.statut <> 'FERME')
            WITH path, rels, nodes(path) AS ns
            WHERE size([x IN ns | coalesce(x.entrepot_id, x.client_id)]) = size(ns)
              AND ALL(i IN range(0, size(ns)-2) WHERE NOT ns[i] IN ns[i+1..])
            WITH [n IN ns | coalesce(n.entrepot_id, n.client_id) + ' (' + n.ville + ')'] AS itineraire_alternatif,
                 [r IN rels | r.mode_transport] AS modes,
                 length(path) AS nb_sauts,
                 round(reduce(c = 0.0, r IN rels | c + r.cout_mad), 2) AS cout_total_mad,
                 round(reduce(t = 0.0, r IN rels | t + r.delai_h), 2) AS delai_total_h,
                 round(reduce(f = 1.0, r IN rels | f * r.fiabilite), 3) AS fiabilite_globale
            RETURN itineraire_alternatif, modes, nb_sauts, cout_total_mad, delai_total_h, fiabilite_globale
            ORDER BY delai_total_h ASC, cout_total_mad ASC
            LIMIT 8
        """,
    },
    "C3": {
        "title": "Plateformes critiques par degré de connectivité, trafic multimodal et capacité",
        "category": "Identification des points de fragilité",
        "description": "Classe les plateformes selon le nombre de liaisons entrantes/sortantes, diversité multimodale et exposition au risque de congestion.",
        "default_params": {},
        "cypher": """
            MATCH (p:Plateforme)
            OPTIONAL MATCH (p)-[out_r:ROUTE_VERS]->()
            OPTIONAL MATCH ()-[in_r:ROUTE_VERS]->(p)
            WITH p,
                 count(DISTINCT out_r) AS deg_sortant,
                 count(DISTINCT in_r) AS deg_entrant,
                 collect(DISTINCT out_r.mode_transport) AS modes_disponibles,
                 avg(out_r.fiabilite) AS fiabilite_routes_moy
            WITH p, deg_sortant, deg_entrant, (deg_sortant + deg_entrant) AS degre_total,
                 modes_disponibles, round(coalesce(fiabilite_routes_moy, 0.0), 3) AS fiabilite_routes_moy
            RETURN p.entrepot_id AS plateforme_id, p.nom AS nom, p.ville AS ville, p.region AS region,
                   p.sous_type AS type_hub, deg_entrant, deg_sortant, degre_total,
                   size(modes_disponibles) AS nb_modes, modes_disponibles,
                   p.taux_occupation AS taux_occupation, fiabilite_routes_moy
            ORDER BY degre_total DESC, nb_modes DESC
            LIMIT 15
        """,
    },
    "C4": {
        "title": "Impact en cascade de la défaillance d'une plateforme sur les entrepôts et clients dépendants",
        "category": "Simulation de rupture & cascade",
        "description": "Identifie les entrepôts, clients et commandes exposés si une plateforme tombe en panne (parcours multi-sauts + OPTIONAL MATCH).",
        "default_params": {"failed_node_id": "PLT-006"},
        "cypher": """
            MATCH (p:Plateforme {entrepot_id: $failed_node_id})-[:ROUTE_VERS*1..2]->(e:Entrepot)
            OPTIONAL MATCH (e)<-[:EXPEDIEE_DE]-(cmd:Commande)<-[:PASSE_COMMANDE]-(c:Client)
            WITH p, e,
                 count(DISTINCT c) AS nb_clients_exposes,
                 count(DISTINCT cmd) AS nb_commandes_exposees,
                 round(sum(coalesce(cmd.montant_total_mad, 0.0)), 2) AS ca_expose_mad,
                 collect(DISTINCT c.segment_tier) AS segments_clients
            RETURN p.nom AS plateforme_sinistree, e.entrepot_id AS entrepot_id, e.nom AS entrepot_nom,
                   e.ville AS ville, nb_clients_exposes, nb_commandes_exposees, ca_expose_mad, segments_clients
            ORDER BY ca_expose_mad DESC
            LIMIT 15
        """,
    },
    "C5": {
        "title": "Clients isolés ou fragiles (faible redondance d'accès <= 2 routes entrantes)",
        "category": "Points de fragilité réseau",
        "description": "Repère les clients B2B (notamment PLATINUM) ne disposant que d'un nombre limité de corridors d'approvisionnement directs.",
        "default_params": {},
        "cypher": """
            MATCH (c:Client)
            OPTIONAL MATCH (src)-[r:ROUTE_VERS]->(c)
            WITH c, count(r) AS nb_routes_acces,
                 collect(DISTINCT coalesce(src.nom, src.ville)) AS origines_possibles,
                 round(min(r.delai_h), 2) AS meilleur_delai_h,
                 round(max(r.delai_h), 2) AS pire_delai_h
            OPTIONAL MATCH (c)-[:PASSE_COMMANDE]->(cmd:Commande)
            WITH c, nb_routes_acces, origines_possibles, meilleur_delai_h, pire_delai_h,
                 count(cmd) AS nb_commandes,
                 round(sum(coalesce(cmd.montant_total_mad, 0.0)), 2) AS ca_client_mad
            WHERE nb_routes_acces <= 3
            RETURN c.client_id AS client_id, c.nom AS client_nom, c.segment_tier AS tier,
                   c.ville AS ville, c.region AS region, nb_routes_acces,
                   meilleur_delai_h, pire_delai_h, nb_commandes, ca_client_mad, origines_possibles
            ORDER BY nb_routes_acces ASC, ca_client_mad DESC
            LIMIT 15
        """,
    },
    "C6": {
        "title": "Traçabilité complète bout-en-bout : Fournisseur -> Plateforme -> Entrepôt -> Commande -> Client",
        "category": "Motif complexe multi-labels",
        "description": "Reconstitue la chaîne complète d'approvisionnement pour les commandes urgentes en retard afin d'identifier les maillons responsables.",
        "default_params": {},
        "cypher": """
            MATCH (c:Client)-[:PASSE_COMMANDE]->(cmd:Commande {en_retard: true})-[:EXPEDIEE_DE]->(e:Entrepot)
            WHERE cmd.priorite IN ['URGENTE', 'HAUTE']
            MATCH (cmd)-[:CONTIENT]->(pr:Produit)
            OPTIONAL MATCH (f:Fournisseur)-[:FOURNIT_PRODUIT]->(pr)
            OPTIONAL MATCH (f)-[:APPROVISIONNE]->(e)
            WITH cmd, c, e,
                 collect(DISTINCT pr.categorie) AS categories,
                 collect(DISTINCT f.nom)[0..3] AS fournisseurs_impliques,
                 round(cmd.delai_reel_h - cmd.delai_max_h, 2) AS depassement_h
            RETURN cmd.commande_id AS commande_id, cmd.priorite AS priorite,
                   c.nom AS client, c.segment_tier AS tier,
                   e.nom AS entrepot_origine, cmd.mode_transport AS mode,
                   depassement_h, categories, fournisseurs_impliques
            ORDER BY depassement_h DESC
            LIMIT 15
        """,
    },
    "C7": {
        "title": "Propagation des ruptures de stock : commandes et clients menacés par produit en alerte",
        "category": "Analyse d'impact stocks & commandes",
        "description": "Relie les stocks en RUPTURE/CRITIQUE/ALERTE aux commandes contenant ces produits pour prioriser le réapprovisionnement.",
        "default_params": {},
        "cypher": """
            MATCH (e:Entrepot)-[st:STOCKE]->(pr:Produit)
            WHERE st.statut_stock IN ['RUPTURE', 'CRITIQUE', 'ALERTE']
            OPTIONAL MATCH (cmd:Commande)-[:EXPEDIEE_DE]->(e)
            WHERE (cmd)-[:CONTIENT]->(pr) AND cmd.statut IN ['EN_PREPARATION', 'PLANIFIEE', 'RETARDEE']
            OPTIONAL MATCH (c:Client)-[:PASSE_COMMANDE]->(cmd)
            WITH e, pr, st,
                 count(DISTINCT cmd) AS nb_commandes_impactees,
                 collect(DISTINCT c.nom)[0..4] AS clients_impactes
            RETURN e.entrepot_id AS entrepot_id, e.ville AS ville,
                   pr.produit_id AS produit_id, pr.nom AS produit_nom, pr.categorie AS categorie,
                   st.statut_stock AS statut_stock, st.quantite AS quantite_dispo, st.seuil_alerte AS seuil,
                   nb_commandes_impactees, clients_impactes
            ORDER BY nb_commandes_impactees DESC, st.quantite ASC
            LIMIT 15
        """,
    },
    "C8": {
        "title": "Recommandation d'entrepôts alternatifs pour rééquilibrage de stock en rupture",
        "category": "Recommandation & transfert inter-entrepôts",
        "description": "Pour un entrepôt en rupture sur un produit, identifie l'entrepôt voisin ayant du stock OK accessible en 1 à 2 sauts au moindre coût.",
        "default_params": {},
        "cypher": """
            MATCH (e_rupt:Entrepot)-[st_ko:STOCKE]->(pr:Produit)
            WHERE st_ko.statut_stock IN ['RUPTURE', 'CRITIQUE']
            MATCH (e_src:Entrepot)-[st_ok:STOCKE]->(pr)
            WHERE e_src <> e_rupt AND st_ok.statut_stock = 'OK' AND st_ok.quantite > st_ok.seuil_alerte
            MATCH path = (e_src)-[rels:ROUTE_VERS*1..2]->(e_rupt)
            WITH e_rupt, pr, e_src, st_ok,
                 round(reduce(c = 0.0, r IN rels | c + r.cout_mad), 2) AS cout_transfert_mad,
                 round(reduce(t = 0.0, r IN rels | t + r.delai_h), 2) AS delai_transfert_h,
                 length(path) AS sauts
            ORDER BY cout_transfert_mad ASC, delai_transfert_h ASC
            WITH e_rupt, pr,
                 collect({
                   source_id: e_src.entrepot_id,
                   source_ville: e_src.ville,
                   stock_dispo: st_ok.quantite,
                   cout_mad: cout_transfert_mad,
                   delai_h: delai_transfert_h,
                   sauts: sauts
                 })[0] AS meilleure_alternative
            RETURN e_rupt.entrepot_id AS entrepot_en_rupture, e_rupt.ville AS ville_rupture,
                   pr.produit_id AS produit_id, pr.nom AS produit_nom,
                   meilleure_alternative.source_id AS entrepot_source,
                   meilleure_alternative.source_ville AS ville_source,
                   meilleure_alternative.stock_dispo AS stock_source,
                   meilleure_alternative.cout_mad AS cout_transfert_mad,
                   meilleure_alternative.delai_h AS delai_transfert_h,
                   meilleure_alternative.sauts AS nb_sauts
            ORDER BY delai_transfert_h ASC
            LIMIT 15
        """,
    },
    "C9": {
        "title": "Analyse comparative des corridors multimodaux (Routier vs Ferroviaire vs Maritime vs Aérien)",
        "category": "Agrégation & performance réseau",
        "description": "Compare chaque mode de transport sur le nombre de corridors, distance moyenne, coût/km, délai moyen, fiabilité et empreinte CO2.",
        "default_params": {},
        "cypher": """
            MATCH ()-[r:ROUTE_VERS]->()
            WITH r.mode_transport AS mode,
                 count(r) AS nb_corridors,
                 round(avg(r.distance_km), 1) AS dist_moy_km,
                 round(avg(r.cout_mad), 2) AS cout_moy_mad,
                 round(avg(r.cout_mad / CASE WHEN r.distance_km > 0 THEN r.distance_km ELSE 1 END), 2) AS cout_par_km_mad,
                 round(avg(r.delai_h), 2) AS delai_moy_h,
                 round(avg(r.fiabilite), 3) AS fiabilite_moy,
                 round(avg(r.co2_kg), 1) AS co2_moy_kg,
                 sum(CASE WHEN r.statut = 'CONGESTIONNE' THEN 1 ELSE 0 END) AS nb_congestionnes
            RETURN mode, nb_corridors, dist_moy_km, cout_moy_mad, cout_par_km_mad,
                   delai_moy_h, fiabilite_moy, co2_moy_kg, nb_congestionnes
            ORDER BY nb_corridors DESC
        """,
    },
    "C10": {
        "title": "Fournisseurs critiques en situation de mono-approvisionnement (Single Sourcing Risk)",
        "category": "Fragilité approvisionnement",
        "description": "Détecte les produits ou entrepôts trop dépendants d'un seul fournisseur à risque ou international.",
        "default_params": {},
        "cypher": """
            MATCH (f:Fournisseur)-[:FOURNIT_PRODUIT]->(pr:Produit)
            WITH pr, collect(DISTINCT f) AS fournisseurs
            WHERE size(fournisseurs) <= 2
            UNWIND fournisseurs AS f
            OPTIONAL MATCH (e:Entrepot)-[st:STOCKE]->(pr)
            WITH f, pr, size(fournisseurs) AS nb_fournisseurs_produit,
                 count(DISTINCT e) AS nb_entrepots_stockant,
                 sum(coalesce(st.valeur_mad, 0.0)) AS valeur_stock_exposee_mad
            RETURN f.fournisseur_id AS fournisseur_id, f.nom AS fournisseur_nom, f.pays AS pays,
                   f.taux_fiabilite AS fiabilite, f.score_risque AS score_risque,
                   pr.produit_id AS produit_id, pr.categorie AS categorie,
                   nb_fournisseurs_produit, nb_entrepots_stockant,
                   round(valeur_stock_exposee_mad, 2) AS valeur_stock_exposee_mad
            ORDER BY nb_fournisseurs_produit ASC, f.score_risque DESC, valeur_stock_exposee_mad DESC
            LIMIT 15
        """,
    },
    "C11": {
        "title": "Corridors internationaux vers les régions marocaines : goulots d'entrée portuaires",
        "category": "Parcours multi-sauts international",
        "description": "Mesure quels ports marocains concentrent les flux reliant les fournisseurs étrangers aux entrepôts nationaux.",
        "default_params": {},
        "cypher": """
            MATCH (f:Fournisseur)-[:ROUTE_VERS]->(p_intl:Plateforme)-[:ROUTE_VERS]->(p_ma:Plateforme {pays: 'Maroc'})-[:ROUTE_VERS*1..2]->(e:Entrepot)
            WHERE f.pays <> 'Maroc'
            WITH p_ma,
                 count(DISTINCT f) AS nb_fournisseurs_etrangers,
                 count(DISTINCT e) AS nb_entrepots_desservis,
                 collect(DISTINCT f.pays) AS pays_origine,
                 collect(DISTINCT e.region)[0..5] AS regions_desservies
            RETURN p_ma.entrepot_id AS port_id, p_ma.nom AS port_marocain, p_ma.ville AS ville,
                   nb_fournisseurs_etrangers, nb_entrepots_desservis,
                   size(pays_origine) AS nb_pays_origine, pays_origine, regions_desservies
            ORDER BY nb_entrepots_desservis DESC, nb_fournisseurs_etrangers DESC
        """,
    },
    "C12": {
        "title": "Détection des goulots régionaux : corridors congestionnés à fort trafic client",
        "category": "Performance & congestion",
        "description": "Identifie les routes actuellement en statut CONGESTIONNE reliant des hubs critiques vers des clients PLATINUM/GOLD.",
        "default_params": {},
        "cypher": """
            MATCH (a)-[r:ROUTE_VERS {statut: 'CONGESTIONNE'}]->(b)
            OPTIONAL MATCH (b)-[:ROUTE_VERS*0..1]->(c:Client)
            WHERE c.segment_tier IN ['PLATINUM', 'GOLD']
            WITH a, r, b,
                 count(DISTINCT c) AS nb_clients_prioritaires_aval,
                 collect(DISTINCT c.ville)[0..4] AS villes_impactees
            RETURN r.route_id AS route_id,
                   coalesce(a.nom, a.ville) AS origine,
                   coalesce(b.nom, b.ville) AS destination,
                   r.mode_transport AS mode, r.cout_mad AS cout_mad,
                   r.delai_h AS delai_h, r.fiabilite AS fiabilite,
                   nb_clients_prioritaires_aval, villes_impactees
            ORDER BY nb_clients_prioritaires_aval DESC, r.delai_h DESC
            LIMIT 15
        """,
    },
}


# Pure-Cypher version of C1 without APOC dependency (works even if APOC is disabled)
CYPHER_QUERIES["C1"]["cypher"] = """
    MATCH path = (o {entrepot_id: $origin_id})-[rels:ROUTE_VERS*1..4]->(d {entrepot_id: $target_id})
    WHERE ALL(r IN rels WHERE r.statut = 'ACTIF')
    WITH path, rels, nodes(path) AS ns
    WHERE ALL(i IN range(0, size(ns)-2) WHERE NOT ns[i] IN ns[i+1..])
    WITH [n IN ns | coalesce(n.entrepot_id, n.client_id) + ' (' + n.ville + ')'] AS etapes,
         [r IN rels | r.mode_transport] AS modes,
         length(path) AS nb_sauts,
         reduce(c = 0.0, r IN rels | c + r.cout_mad) AS cout_total_mad,
         reduce(t = 0.0, r IN rels | t + r.delai_h) AS delai_total_h,
         reduce(dist = 0.0, r IN rels | dist + r.distance_km) AS distance_totale_km,
         reduce(co2 = 0.0, r IN rels | co2 + r.co2_kg) AS co2_total_kg,
         reduce(fiab = 1.0, r IN rels | fiab * r.fiabilite) AS fiabilite_globale
    WITH etapes, modes, nb_sauts,
         round(cout_total_mad, 2) AS cout_total_mad,
         round(delai_total_h, 2) AS delai_total_h,
         round(distance_totale_km, 1) AS distance_totale_km,
         round(co2_total_kg, 1) AS co2_total_kg,
         round(fiabilite_globale, 3) AS fiabilite_globale,
         round($w_cost * (cout_total_mad / 15000.0) + $w_delay * (delai_total_h / 48.0) + $w_risk * (1.0 - fiabilite_globale), 4) AS score_composite
    RETURN etapes, modes, nb_sauts, cout_total_mad, delai_total_h, distance_totale_km, co2_total_kg, fiabilite_globale, score_composite
    ORDER BY score_composite ASC
    LIMIT 10
"""


def get_cypher_queries_catalog() -> list[dict[str, str]]:
    return [
        {
            "id": qid,
            "title": meta["title"],
            "category": meta["category"],
            "description": meta["description"],
        }
        for qid, meta in CYPHER_QUERIES.items()
    ]


def run_cypher_query(
    driver: Driver,
    query_id: str,
    params: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    qid = query_id.upper()
    if qid not in CYPHER_QUERIES:
        raise ValueError(f"Unknown Cypher query ID: {query_id}. Expected C1..C12.")
    spec = CYPHER_QUERIES[qid]
    merged_params = {**spec["default_params"], **(params or {})}
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        result = session.run(spec["cypher"], **merged_params)
        return [record.data() for record in result]

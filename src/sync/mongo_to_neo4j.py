"""Replayable (idempotent) synchronization script: MongoDB -> Neo4j using MERGE.

Guarantees zero duplicates when executed multiple times:
  - 6 Node Labels: :Fournisseur, :Entrepot, :Plateforme, :Client, :Produit, :Commande
  - 7 Relationship Types: :ROUTE_VERS, :APPROVISIONNE, :STOCKE, :FOURNIT_PRODUIT,
                          :PASSE_COMMANDE, :CONTIENT, :EXPEDIEE_DE

Usage:
    python -m src.sync.mongo_to_neo4j
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config import DATA_DIR, settings
from src.db.mongo_client import get_mongo_client, get_mongo_db
from src.db.neo4j_client import get_graph_summary, get_neo4j_driver, init_constraints_and_indexes


def _chunk(items: list[dict[str, Any]], size: int = 250) -> list[list[dict[str, Any]]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def sync_mongo_to_neo4j(
    routes_path: Path = DATA_DIR / "routes.json",
    clear_graph: bool = False,
) -> dict[str, Any]:
    """Synchronize all MongoDB collections and route topology into Neo4j via MERGE."""
    mongo_client = get_mongo_client()
    neo4j_driver = get_neo4j_driver()
    try:
        db = get_mongo_db(mongo_client)
        if clear_graph:
            with neo4j_driver.session(database=settings.NEO4J_DATABASE) as session:
                session.run("MATCH (n) DETACH DELETE n").consume()

        init_constraints_and_indexes(neo4j_driver)

        # Read source documents from MongoDB
        fournisseurs = list(db.fournisseurs.find({}, {"_id": 0}))
        entrepots_all = list(db.entrepots.find({}, {"_id": 0}))
        clients = list(db.clients.find({}, {"_id": 0}))
        stocks = list(db.stocks.find({}, {"_id": 0}))
        commandes = list(db.commandes.find({}, {"_id": 0}))

        entrepots = [e for e in entrepots_all if e["type_site"] == "ENTREPOT"]
        plateformes = [e for e in entrepots_all if e["type_site"] == "PLATEFORME"]

        # Extract unique products from stocks (and orders as safety net)
        produits_map: dict[str, dict[str, Any]] = {}
        for s in stocks:
            p = s["produit"]
            produits_map[p["produit_id"]] = p
        for cmd in commandes:
            for line in cmd["lignes_commande"]:
                if line["produit_id"] not in produits_map:
                    produits_map[line["produit_id"]] = {
                        "produit_id": line["produit_id"],
                        "sku": line.get("sku", line["produit_id"]),
                        "nom": line.get("nom", line["produit_id"]),
                        "categorie": line.get("categorie", "Autre"),
                        "prix_unitaire_mad": line["prix_unitaire_mad"],
                        "poids_kg": line.get("poids_kg", 1.0),
                        "chaine_froid": False,
                        "matiere_dangereuse": False,
                    }
        produits = list(produits_map.values())

        with neo4j_driver.session(database=settings.NEO4J_DATABASE) as session:
            # 1. MERGE :Fournisseur
            for batch in _chunk(fournisseurs):
                session.run(
                    """
                    UNWIND $batch AS row
                    MERGE (f:Fournisseur {fournisseur_id: row.fournisseur_id})
                    SET f.nom = row.nom,
                        f.pays = row.pays,
                        f.ville = row.ville,
                        f.region = row.region,
                        f.lat = row.coordonnees.lat,
                        f.lon = row.coordonnees.lon,
                        f.taux_fiabilite = row.sla.taux_fiabilite,
                        f.delai_moyen_jours = row.sla.delai_moyen_jours,
                        f.score_risque = row.score_risque,
                        f.statut = row.statut
                    """,
                    batch=batch,
                ).consume()

            # 2. MERGE :Entrepot
            for batch in _chunk(entrepots):
                session.run(
                    """
                    UNWIND $batch AS row
                    MERGE (e:Entrepot {entrepot_id: row.entrepot_id})
                    SET e.nom = row.nom,
                        e.sous_type = row.sous_type,
                        e.ville = row.ville,
                        e.region = row.region,
                        e.pays = row.pays,
                        e.lat = row.coordonnees.lat,
                        e.lon = row.coordonnees.lon,
                        e.capacite_tonnes = row.capacite_tonnes,
                        e.taux_occupation = row.taux_occupation,
                        e.cout_traitement_mad_t = row.cout_traitement_mad_t,
                        e.temps_transit_h = row.temps_transit_h,
                        e.chambre_froide = row.equipements.chambre_froide,
                        e.acces_ferroviaire = row.equipements.acces_ferroviaire,
                        e.fiabilite_site = row.fiabilite_site,
                        e.statut = row.statut
                    """,
                    batch=batch,
                ).consume()

            # 3. MERGE :Plateforme
            for batch in _chunk(plateformes):
                session.run(
                    """
                    UNWIND $batch AS row
                    MERGE (p:Plateforme {entrepot_id: row.entrepot_id})
                    SET p.nom = row.nom,
                        p.sous_type = row.sous_type,
                        p.ville = row.ville,
                        p.region = row.region,
                        p.pays = row.pays,
                        p.lat = row.coordonnees.lat,
                        p.lon = row.coordonnees.lon,
                        p.capacite_tonnes = row.capacite_tonnes,
                        p.taux_occupation = row.taux_occupation,
                        p.cout_traitement_mad_t = row.cout_traitement_mad_t,
                        p.temps_transit_h = row.temps_transit_h,
                        p.chambre_froide = row.equipements.chambre_froide,
                        p.dedouanement = row.equipements.dedouanement,
                        p.acces_ferroviaire = row.equipements.acces_ferroviaire,
                        p.fiabilite_site = row.fiabilite_site,
                        p.statut = row.statut
                    """,
                    batch=batch,
                ).consume()

            # 4. MERGE :Client
            for batch in _chunk(clients):
                session.run(
                    """
                    UNWIND $batch AS row
                    MERGE (c:Client {client_id: row.client_id})
                    SET c.nom = row.nom,
                        c.secteur = row.secteur,
                        c.segment_tier = row.segment_tier,
                        c.ville = row.adresse.ville,
                        c.region = row.adresse.region,
                        c.pays = row.adresse.pays,
                        c.lat = row.coordonnees.lat,
                        c.lon = row.coordonnees.lon,
                        c.delai_max_h = row.contraintes_sla.delai_max_h,
                        c.penalite_retard_mad_h = row.contraintes_sla.penalite_retard_mad_h,
                        c.volume_annuel_estime_mad = row.volume_annuel_estime_mad,
                        c.statut = row.statut
                    """,
                    batch=batch,
                ).consume()

            # 5. MERGE :Produit
            for batch in _chunk(produits):
                session.run(
                    """
                    UNWIND $batch AS row
                    MERGE (pr:Produit {produit_id: row.produit_id})
                    SET pr.sku = row.sku,
                        pr.nom = row.nom,
                        pr.categorie = row.categorie,
                        pr.prix_unitaire_mad = row.prix_unitaire_mad,
                        pr.poids_kg = row.poids_kg,
                        pr.chaine_froid = row.chaine_froid,
                        pr.matiere_dangereuse = row.matiere_dangereuse
                    """,
                    batch=batch,
                ).consume()

            # 6. MERGE :STOCKE, :APPROVISIONNE, :FOURNIT_PRODUIT from stocks collection
            for batch in _chunk(stocks):
                session.run(
                    """
                    UNWIND $batch AS row
                    MATCH (e:Entrepot {entrepot_id: row.entrepot_id})
                    MATCH (pr:Produit {produit_id: row.produit.produit_id})
                    MATCH (f:Fournisseur {fournisseur_id: row.fournisseur_id})
                    MERGE (e)-[st:STOCKE]->(pr)
                    SET st.stock_id = row.stock_id,
                        st.quantite = row.quantite_disponible,
                        st.quantite_reservee = row.quantite_reservee,
                        st.seuil_alerte = row.seuil_alerte,
                        st.statut_stock = row.statut_stock,
                        st.valeur_mad = row.valeur_stock_mad
                    MERGE (f)-[ap:APPROVISIONNE]->(e)
                    SET ap.contrat_actif = true,
                        ap.delai_moyen_h = round(f.delai_moyen_jours * 24, 1)
                    MERGE (f)-[fp:FOURNIT_PRODUIT]->(pr)
                    SET fp.prix_unitaire_mad = row.produit.prix_unitaire_mad
                    """,
                    batch=batch,
                ).consume()

            # 7. MERGE :Commande + :PASSE_COMMANDE + :EXPEDIEE_DE + :CONTIENT
            for batch in _chunk(commandes):
                session.run(
                    """
                    UNWIND $batch AS row
                    MERGE (cmd:Commande {commande_id: row.commande_id})
                    SET cmd.date_commande = row.date_commande,
                        cmd.montant_total_mad = row.montant_total_mad,
                        cmd.poids_total_kg = row.poids_total_kg,
                        cmd.cout_transport_mad = row.cout_transport_mad,
                        cmd.mode_transport = row.mode_transport,
                        cmd.priorite = row.contraintes_livraison.priorite,
                        cmd.delai_max_h = row.contraintes_livraison.delai_max_h,
                        cmd.delai_reel_h = row.delai_reel_h,
                        cmd.en_retard = row.en_retard,
                        cmd.statut = row.statut
                    WITH cmd, row
                    MATCH (c:Client {client_id: row.client_id})
                    MATCH (e:Entrepot {entrepot_id: row.entrepot_origine_id})
                    MERGE (c)-[pc:PASSE_COMMANDE]->(cmd)
                    SET pc.date_commande = row.date_commande,
                        pc.priorite = row.contraintes_livraison.priorite,
                        pc.montant_mad = row.montant_total_mad
                    MERGE (cmd)-[ex:EXPEDIEE_DE]->(e)
                    SET ex.mode_transport = row.mode_transport
                    WITH cmd, row
                    UNWIND row.lignes_commande AS ligne
                    MATCH (pr:Produit {produit_id: ligne.produit_id})
                    MERGE (cmd)-[ct:CONTIENT]->(pr)
                    SET ct.quantite = ligne.quantite,
                        ct.poids_kg = ligne.poids_kg,
                        ct.sous_total_mad = ligne.sous_total_mad
                    """,
                    batch=batch,
                ).consume()

            # 8. MERGE :ROUTE_VERS from routes.json (grouped by source_label, target_label for clean index lookups)
            with routes_path.open("r", encoding="utf-8") as f:
                routes = json.load(f)

            id_prop_by_label = {
                "Fournisseur": "fournisseur_id",
                "Entrepot": "entrepot_id",
                "Plateforme": "entrepot_id",
                "Client": "client_id",
            }
            grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
            for r in routes:
                grouped.setdefault((r["source_label"], r["target_label"]), []).append(r)

            for (src_lbl, dst_lbl), rels in grouped.items():
                src_key = id_prop_by_label[src_lbl]
                dst_key = id_prop_by_label[dst_lbl]
                cypher = f"""
                UNWIND $batch AS row
                MATCH (a:{src_lbl} {{{src_key}: row.source_id}})
                MATCH (b:{dst_lbl} {{{dst_key}: row.target_id}})
                MERGE (a)-[r:ROUTE_VERS {{route_id: row.route_id}}]->(b)
                SET r.mode_transport = row.mode_transport,
                    r.distance_km = row.distance_km,
                    r.cout_mad = row.cout_mad,
                    r.delai_h = row.delai_h,
                    r.capacite_tonnes = row.capacite_tonnes,
                    r.fiabilite = row.fiabilite,
                    r.co2_kg = row.co2_kg,
                    r.statut = row.statut
                """
                for batch in _chunk(rels):
                    session.run(cypher, batch=batch).consume()

        return get_graph_summary(neo4j_driver)
    finally:
        mongo_client.close()
        neo4j_driver.close()


if __name__ == "__main__":
    summary = sync_mongo_to_neo4j()
    print("Synchronization MongoDB -> Neo4j complete:")
    print(json.dumps(summary, indent=2, ensure_ascii=False))

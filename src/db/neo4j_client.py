"""Neo4j driver manager, constraints/indexes lifecycle, and helper utilities."""

from __future__ import annotations

from neo4j import Driver, GraphDatabase

from src.config import settings

CONSTRAINTS = [
    "CREATE CONSTRAINT ux_fournisseur_id IF NOT EXISTS FOR (f:Fournisseur) REQUIRE f.fournisseur_id IS UNIQUE",
    "CREATE CONSTRAINT ux_entrepot_id IF NOT EXISTS FOR (e:Entrepot) REQUIRE e.entrepot_id IS UNIQUE",
    "CREATE CONSTRAINT ux_plateforme_id IF NOT EXISTS FOR (p:Plateforme) REQUIRE p.entrepot_id IS UNIQUE",
    "CREATE CONSTRAINT ux_client_id IF NOT EXISTS FOR (c:Client) REQUIRE c.client_id IS UNIQUE",
    "CREATE CONSTRAINT ux_produit_id IF NOT EXISTS FOR (pr:Produit) REQUIRE pr.produit_id IS UNIQUE",
    "CREATE CONSTRAINT ux_commande_id IF NOT EXISTS FOR (cmd:Commande) REQUIRE cmd.commande_id IS UNIQUE",
]

SECONDARY_INDEXES = [
    ("ix_plateforme_region", "CREATE INDEX ix_plateforme_region IF NOT EXISTS FOR (p:Plateforme) ON (p.region)"),
    ("ix_plateforme_statut", "CREATE INDEX ix_plateforme_statut IF NOT EXISTS FOR (p:Plateforme) ON (p.statut)"),
    ("ix_entrepot_region", "CREATE INDEX ix_entrepot_region IF NOT EXISTS FOR (e:Entrepot) ON (e.region)"),
    ("ix_client_tier", "CREATE INDEX ix_client_tier IF NOT EXISTS FOR (c:Client) ON (c.segment_tier)"),
    ("ix_client_region", "CREATE INDEX ix_client_region IF NOT EXISTS FOR (c:Client) ON (c.region)"),
    ("ix_produit_categorie", "CREATE INDEX ix_produit_categorie IF NOT EXISTS FOR (pr:Produit) ON (pr.categorie)"),
    (
        "ix_commande_statut_priorite",
        "CREATE INDEX ix_commande_statut_priorite IF NOT EXISTS FOR (cmd:Commande) ON (cmd.statut, cmd.priorite)",
    ),
    (
        "ix_route_mode_statut",
        "CREATE INDEX ix_route_mode_statut IF NOT EXISTS FOR ()-[r:ROUTE_VERS]-() ON (r.mode_transport, r.statut)",
    ),
    ("ix_stocke_statut", "CREATE INDEX ix_stocke_statut IF NOT EXISTS FOR ()-[r:STOCKE]-() ON (r.statut_stock)"),
]


def get_neo4j_driver() -> Driver:
    return GraphDatabase.driver(
        settings.NEO4J_URI,
        auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
    )


def init_constraints_and_indexes(driver: Driver) -> None:
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        for stmt in CONSTRAINTS:
            session.run(stmt).consume()
        for _, stmt in SECONDARY_INDEXES:
            session.run(stmt).consume()


def create_secondary_indexes(driver: Driver) -> None:
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        for _, stmt in SECONDARY_INDEXES:
            session.run(stmt).consume()


def drop_secondary_indexes(driver: Driver) -> None:
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        for name, _ in SECONDARY_INDEXES:
            session.run(f"DROP INDEX {name} IF EXISTS").consume()


def get_graph_summary(driver: Driver) -> dict[str, int]:
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        nodes = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
        rels = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
        labels_res = session.run(
            "MATCH (n) UNWIND labels(n) AS lbl RETURN lbl, count(*) AS c ORDER BY lbl"
        )
        rel_res = session.run(
            "MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS c ORDER BY t"
        )
        return {
            "total_nodes": nodes,
            "total_relationships": rels,
            "nodes_by_label": {r["lbl"]: r["c"] for r in labels_res},
            "relationships_by_type": {r["t"]: r["c"] for r in rel_res},
        }

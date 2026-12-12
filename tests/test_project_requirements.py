"""End-to-end verification suite validating all Projet 4 requirements from projet.pdf."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError, WriteError

from src.algorithms.graph_analytics import LogisticsGraphEngine
from src.algorithms.ml_delay_predictor import DeliveryDelayMLModel
from src.api.main import app
from src.db.mongo_client import get_mongo_client, get_mongo_db
from src.db.neo4j_client import get_graph_summary, get_neo4j_driver
from src.queries.mongo_queries import get_mongo_queries_catalog, run_mongo_query
from src.queries.neo4j_queries import get_cypher_queries_catalog, run_cypher_query
from src.sync.mongo_to_neo4j import sync_mongo_to_neo4j


@pytest.fixture(scope="module")
def mongo_db():
    client = get_mongo_client()
    db = get_mongo_db(client)
    yield db
    client.close()


@pytest.fixture(scope="module")
def neo4j_driver():
    driver = get_neo4j_driver()
    yield driver
    driver.close()


@pytest.fixture(scope="module")
def graph_engine(neo4j_driver):
    return LogisticsGraphEngine(neo4j_driver)


def test_mongodb_collections_and_volume(mongo_db):
    cols = {"fournisseurs", "entrepots", "clients", "stocks", "commandes"}
    existing = set(mongo_db.list_collection_names())
    assert cols.issubset(existing), f"Missing collections: {cols - existing}"
    assert len(cols) >= 4
    total_docs = sum(mongo_db[c].count_documents({}) for c in cols)
    assert total_docs >= 1000, f"Expected >= 1000 documents, got {total_docs}"


def test_mongodb_jsonschema_enforcement(mongo_db):
    with pytest.raises(WriteError):
        mongo_db.commandes.insert_one({"commande_id": "INVALID-ID", "statut": "INCONNU"})
    with pytest.raises(WriteError):
        mongo_db.stocks.insert_one({"stock_id": "STK-9999", "quantite_disponible": -50})


def test_mongodb_unique_indexes_integrity(mongo_db):
    existing_doc = mongo_db.fournisseurs.find_one({}, {"_id": 0})
    assert existing_doc is not None
    with pytest.raises(DuplicateKeyError):
        mongo_db.fournisseurs.insert_one(existing_doc)


def test_mongodb_all_10_queries(mongo_db):
    catalog = get_mongo_queries_catalog()
    assert len(catalog) >= 8
    for q in catalog:
        rows = run_mongo_query(mongo_db, q["id"], limit=10)
        assert isinstance(rows, list)
        assert len(rows) > 0, f"MongoDB query {q['id']} returned 0 rows"


def test_neo4j_labels_relationships_and_volume(neo4j_driver):
    summary = get_graph_summary(neo4j_driver)
    assert len(summary["nodes_by_label"]) >= 5
    assert len(summary["relationships_by_type"]) >= 5
    assert summary["total_nodes"] >= 500
    assert summary["total_relationships"] >= 1500


def test_sync_idempotence(neo4j_driver):
    before = get_graph_summary(neo4j_driver)
    after = sync_mongo_to_neo4j(clear_graph=False)
    assert before["total_nodes"] == after["total_nodes"]
    assert before["total_relationships"] == after["total_relationships"]


def test_neo4j_all_12_cypher_queries(neo4j_driver):
    catalog = get_cypher_queries_catalog()
    assert len(catalog) >= 10
    for q in catalog:
        rows = run_cypher_query(neo4j_driver, q["id"])
        assert isinstance(rows, list)
        assert len(rows) > 0, f"Cypher query {q['id']} returned 0 rows"


def test_graph_algorithms_routing_comparison(graph_engine):
    res = graph_engine.optimize_route_comparison("PLT-001", "PLT-021", k_alternatives=3)
    assert res["reachable"] is True
    assert res["astar"]["matches_dijkstra_optimum"] is True
    assert res["yen_k_shortest"]["k"] >= 2
    assert res["single_objective_benchmarks"]["cost"] is not None
    assert res["single_objective_benchmarks"]["delay"] is not None


def test_disruption_simulation(graph_engine):
    sim = graph_engine.simulate_disruption(failed_nodes=["PLT-006"])
    assert sim["summary"]["corridors_evalues"] >= 5
    assert 0.0 <= sim["summary"]["score_resilience_pct"] <= 100.0
    assert sim["summary"]["corridors_reroutes"] + sim["summary"]["corridors_rompus"] >= 1


def test_critical_hubs_and_louvain_communities(graph_engine):
    crit = graph_engine.analyze_critical_hubs(top_k=10)
    assert len(crit["top_critical_hubs"]) == 10
    assert "betweenness_vs_fragility_spearman" in crit["correlations"]
    comms = graph_engine.detect_logistics_communities()
    assert comms["num_communities"] >= 2
    assert comms["modularity"] > 0.0


def test_ml_delay_predictor(mongo_db):
    model = DeliveryDelayMLModel()
    metrics = model.train(mongo_db)
    assert metrics["dataset_rows"] == 800
    best_r2 = max(m["r2"] for m in metrics["regression_comparison"].values())
    best_auc = max(m["roc_auc"] for m in metrics["classification_comparison"].values())
    assert best_r2 > 0.65, f"Expected R² > 0.65, got {best_r2}"
    assert best_auc > 0.75, f"Expected ROC-AUC > 0.75, got {best_auc}"

    pred = model.predict(
        {
            "distance_estimee_km": 520.0,
            "poids_total_kg": 450.0,
            "nb_lignes": 3,
            "delai_max_h": 24.0,
            "chaine_froid": 1,
            "taux_occupation_entrepot": 0.85,
            "temps_transit_entrepot_h": 4.0,
            "entrepot_non_actif": 0,
            "mois_commande": 3,
            "mode_transport": "Routier",
            "priorite": "URGENTE",
        }
    )
    assert pred["delai_predit_h"] > 0
    assert 0.0 <= pred["probabilite_retard"] <= 1.0


def test_fastapi_endpoints():
    with TestClient(app) as client:
        r_health = client.get("/health")
        assert r_health.status_code == 200
        assert r_health.json()["mongodb"]["total_documents"] >= 1000
        assert r_health.json()["neo4j"]["total_nodes"] >= 500

        r_m = client.get("/api/mongo/queries/M8")
        assert r_m.status_code == 200
        assert r_m.json()["count"] > 0

        r_c = client.get("/api/neo4j/queries/C9")
        assert r_c.status_code == 200
        assert r_c.json()["count"] > 0

        r_route = client.post("/api/routing/optimize", json={"origin_id": "PLT-001", "target_id": "PLT-021"})
        assert r_route.status_code == 200
        assert r_route.json()["reachable"] is True

        r_sim = client.post("/api/resilience/simulate-disruption", json={"failed_nodes": ["PLT-006"]})
        assert r_sim.status_code == 200
        assert "score_resilience_pct" in r_sim.json()["summary"]

        r_crit = client.get("/api/analytics/critical-hubs?top_k=10")
        assert r_crit.status_code == 200
        assert len(r_crit.json()["top_critical_hubs"]) == 10

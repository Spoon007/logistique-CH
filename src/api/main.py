"""Bonus REST API (FastAPI) connecting MongoDB, Neo4j, Graph Analytics & ML Delay Predictor.

Run:
    uvicorn src.api.main:app --reload --port 8000
Docs:
    http://127.0.0.1:8000/docs
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from src.algorithms.graph_analytics import LogisticsGraphEngine
from src.algorithms.ml_delay_predictor import DeliveryDelayMLModel
from src.db.mongo_client import get_mongo_client, get_mongo_db
from src.db.neo4j_client import get_graph_summary, get_neo4j_driver
from src.queries.mongo_queries import get_mongo_queries_catalog, run_mongo_query
from src.queries.neo4j_queries import get_cypher_queries_catalog, run_cypher_query


state: dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    mongo_client = get_mongo_client()
    neo4j_driver = get_neo4j_driver()
    db = get_mongo_db(mongo_client)
    graph_engine = LogisticsGraphEngine(neo4j_driver)
    ml_model = DeliveryDelayMLModel()
    ml_model.train(db)

    state["mongo_client"] = mongo_client
    state["db"] = db
    state["neo4j_driver"] = neo4j_driver
    state["graph_engine"] = graph_engine
    state["ml_model"] = ml_model
    yield
    mongo_client.close()
    neo4j_driver.close()


app = FastAPI(
    title="API Optimisation Chaîne Logistique (MongoDB + Neo4j)",
    description="Projet 4 NoSQL (EMSI 4IIR) — Itinéraires multicritères, simulation de rupture, plateformes critiques et prédiction ML des retards.",
    version="1.0.0",
    lifespan=lifespan,
)


class RouteOptimizeRequest(BaseModel):
    origin_id: str = Field("PLT-001", description="ID du nœud origine (ex: PLT-001 Tanger Med)")
    target_id: str = Field("PLT-021", description="ID du nœud destination (ex: PLT-021 Agadir)")
    w_cost: float = Field(0.4, ge=0.0, le=1.0)
    w_delay: float = Field(0.4, ge=0.0, le=1.0)
    w_risk: float = Field(0.2, ge=0.0, le=1.0)
    criterion: str = Field("composite", pattern="^(composite|cost|delay|co2)$")
    k_alternatives: int = Field(3, ge=1, le=5)
    excluded_nodes: list[str] = Field(default_factory=list)
    allowed_modes: list[str] = Field(default_factory=list)


class DisruptionRequest(BaseModel):
    failed_nodes: list[str] = Field(default_factory=lambda: ["PLT-006"])
    failed_routes: list[str] = Field(default_factory=list)
    origin_id: str | None = None
    target_id: str | None = None


class DelayPredictRequest(BaseModel):
    distance_estimee_km: float = Field(450.0, gt=0)
    poids_total_kg: float = Field(320.0, gt=0)
    nb_lignes: int = Field(3, ge=1)
    delai_max_h: float = Field(24.0, gt=0)
    chaine_froid: int = Field(1, ge=0, le=1)
    taux_occupation_entrepot: float = Field(0.82, ge=0.0, le=1.0)
    temps_transit_entrepot_h: float = Field(4.0, ge=0.0)
    entrepot_non_actif: int = Field(0, ge=0, le=1)
    mois_commande: int = Field(3, ge=1, le=12)
    mode_transport: str = Field("Routier", pattern="^(Routier|Ferroviaire|Maritime|Aérien)$")
    priorite: str = Field("URGENTE", pattern="^(URGENTE|HAUTE|NORMALE)$")


@app.get("/health")
def health_check() -> dict[str, Any]:
    db = state["db"]
    driver = state["neo4j_driver"]
    mongo_counts = {
        col: db[col].count_documents({})
        for col in ["fournisseurs", "entrepots", "clients", "stocks", "commandes"]
    }
    graph_stats = get_graph_summary(driver)
    return {
        "status": "ok",
        "mongodb": {"counts": mongo_counts, "total_documents": sum(mongo_counts.values())},
        "neo4j": graph_stats,
    }


@app.get("/api/mongo/queries")
def list_mongo_queries() -> list[dict[str, str]]:
    return get_mongo_queries_catalog()


@app.get("/api/mongo/queries/{query_id}")
def execute_mongo_query(query_id: str, limit: int = Query(20, ge=1, le=100)) -> dict[str, Any]:
    try:
        rows = run_mongo_query(state["db"], query_id, limit=limit)
        return {"query_id": query_id.upper(), "count": len(rows), "results": rows}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/neo4j/queries")
def list_cypher_queries() -> list[dict[str, str]]:
    return get_cypher_queries_catalog()


@app.get("/api/neo4j/queries/{query_id}")
def execute_cypher_query(query_id: str) -> dict[str, Any]:
    try:
        rows = run_cypher_query(state["neo4j_driver"], query_id)
        return {"query_id": query_id.upper(), "count": len(rows), "results": rows}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/routing/optimize")
def optimize_route(req: RouteOptimizeRequest) -> dict[str, Any]:
    engine: LogisticsGraphEngine = state["graph_engine"]
    return engine.optimize_route_comparison(
        origin_id=req.origin_id,
        target_id=req.target_id,
        w_cost=req.w_cost,
        w_delay=req.w_delay,
        w_risk=req.w_risk,
        criterion=req.criterion,
        k_alternatives=req.k_alternatives,
        excluded_nodes=set(req.excluded_nodes),
        allowed_modes=set(req.allowed_modes) if req.allowed_modes else None,
    )


@app.post("/api/resilience/simulate-disruption")
def simulate_disruption(req: DisruptionRequest) -> dict[str, Any]:
    engine: LogisticsGraphEngine = state["graph_engine"]
    return engine.simulate_disruption(
        failed_nodes=req.failed_nodes,
        failed_routes=req.failed_routes,
        origin_id=req.origin_id,
        target_id=req.target_id,
    )


@app.get("/api/analytics/critical-hubs")
def critical_hubs(top_k: int = Query(15, ge=5, le=25)) -> dict[str, Any]:
    engine: LogisticsGraphEngine = state["graph_engine"]
    return engine.analyze_critical_hubs(top_k=top_k)


@app.get("/api/analytics/communities")
def communities() -> dict[str, Any]:
    engine: LogisticsGraphEngine = state["graph_engine"]
    return engine.detect_logistics_communities()


@app.get("/api/ml/metrics")
def ml_metrics() -> dict[str, Any]:
    return state["ml_model"].metrics


@app.post("/api/ml/predict-delay")
def ml_predict(req: DelayPredictRequest) -> dict[str, Any]:
    return state["ml_model"].predict(req.model_dump())

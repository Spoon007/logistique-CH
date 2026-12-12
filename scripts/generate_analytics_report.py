"""Collect live analytics results (routing, disruption, critical hubs, Louvain, ML)
and persist a consolidated snapshot in reports/analytics_snapshot.json for documentation and slides.
"""

from __future__ import annotations

import json

from src.algorithms.graph_analytics import LogisticsGraphEngine
from src.algorithms.ml_delay_predictor import DeliveryDelayMLModel
from src.config import REPORTS_DIR
from src.db.mongo_client import get_mongo_client, get_mongo_db
from src.db.neo4j_client import get_graph_summary, get_neo4j_driver


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    m_cli = get_mongo_client()
    db = get_mongo_db(m_cli)
    driver = get_neo4j_driver()

    try:
        mongo_counts = {
            c: db[c].count_documents({})
            for c in ["fournisseurs", "entrepots", "clients", "stocks", "commandes"]
        }
        graph_summary = get_graph_summary(driver)
        engine = LogisticsGraphEngine(driver)

        route_demo = engine.optimize_route_comparison("PLT-001", "PLT-021", k_alternatives=3)
        disruption_demo = engine.simulate_disruption(failed_nodes=["PLT-004"])
        critical_hubs = engine.analyze_critical_hubs(top_k=12)
        communities = engine.detect_logistics_communities()

        ml = DeliveryDelayMLModel()
        ml_metrics = ml.train(db)

        snapshot = {
            "mongodb_counts": mongo_counts,
            "mongodb_total_docs": sum(mongo_counts.values()),
            "neo4j_summary": graph_summary,
            "route_demo_tanger_agadir": route_demo,
            "disruption_demo_casa_port": disruption_demo,
            "critical_hubs": critical_hubs,
            "communities": communities,
            "ml_metrics": ml_metrics,
        }
        out = REPORTS_DIR / "analytics_snapshot.json"
        out.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Analytics snapshot saved to {out}")
    finally:
        m_cli.close()
        driver.close()


if __name__ == "__main__":
    main()

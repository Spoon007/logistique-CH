"""Automated before/after indexing performance benchmarks for MongoDB and Neo4j.

- MongoDB: executes explain('executionStats') before and after creating compound indexes,
  capturing winning plan stage (COLLSCAN vs IXSCAN), totalDocsExamined, totalKeysExamined,
  and executionTimeMillis.
- Neo4j: executes PROFILE before and after creating secondary indexes,
  capturing total dbHits, plan operators (NodeByLabelScan vs NodeIndexSeek), and elapsed ms.

Saves results to reports/performance_benchmarks.json and reports/performance_benchmarks.md.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from src.config import REPORTS_DIR, settings
from src.db.mongo_client import (
    create_secondary_indexes as mongo_create_indexes,
    drop_secondary_indexes as mongo_drop_indexes,
    get_mongo_client,
    get_mongo_db,
)
from src.db.neo4j_client import (
    create_secondary_indexes as neo4j_create_indexes,
    drop_secondary_indexes as neo4j_drop_indexes,
    get_neo4j_driver,
)


def _extract_mongo_stage(plan: dict[str, Any]) -> str:
    """Walk winningPlan / inputStage tree to find the leaf scan stage (COLLSCAN or IXSCAN)."""
    stages = []
    node = plan
    while isinstance(node, dict):
        st = node.get("stage")
        if st:
            stages.append(st)
        if "inputStage" in node:
            node = node["inputStage"]
        elif "inputStages" in node and node["inputStages"]:
            node = node["inputStages"][0]
        else:
            break
    if "IXSCAN" in stages:
        return "IXSCAN"
    if "COLLSCAN" in stages:
        return "COLLSCAN"
    return " -> ".join(stages)


def _run_mongo_explain_suite(db) -> list[dict[str, Any]]:
    tests = [
        (
            "B_M1: Commandes RETARDEE + priorité URGENTE triées par date",
            "commandes",
            {"statut": "RETARDEE", "contraintes_livraison.priorite": "URGENTE"},
            [("date_commande", -1)],
        ),
        (
            "B_M2: Stocks en RUPTURE/ALERTE catégorie Pharmaceutique",
            "stocks",
            {"statut_stock": {"$in": ["RUPTURE", "ALERTE"]}, "produit.categorie": "Pharmaceutique"},
            [("quantite_disponible", 1)],
        ),
        (
            "B_M3: Commandes en retard pour un client spécifique (CLI-010)",
            "commandes",
            {"client_id": "CLI-010", "en_retard": True},
            None,
        ),
        (
            "B_M4: Fournisseurs actifs au Maroc triés par fiabilité",
            "fournisseurs",
            {"pays": "Maroc", "statut": "ACTIF"},
            [("sla.taux_fiabilite", -1)],
        ),
        (
            "B_M5: Clients PLATINUM en région Casablanca-Settat",
            "clients",
            {"segment_tier": "PLATINUM", "adresse.region": "Casablanca-Settat"},
            None,
        ),
    ]

    results = []
    for label, col, filt, sort_spec in tests:
        cmd: dict[str, Any] = {"find": col, "filter": filt}
        if sort_spec:
            cmd["sort"] = dict(sort_spec)
        t0 = time.perf_counter()
        exp = db.command({"explain": cmd, "verbosity": "executionStats"})
        wall_ms = round((time.perf_counter() - t0) * 1000, 3)

        exec_stats = exp.get("executionStats", {})
        qp = exp.get("queryPlanner", {}).get("winningPlan", {})
        results.append(
            {
                "query": label,
                "collection": col,
                "scan_stage": _extract_mongo_stage(qp),
                "nReturned": exec_stats.get("nReturned", 0),
                "totalDocsExamined": exec_stats.get("totalDocsExamined", 0),
                "totalKeysExamined": exec_stats.get("totalKeysExamined", 0),
                "executionTimeMillis": exec_stats.get("executionTimeMillis", 0),
                "wallTimeMs": wall_ms,
            }
        )
    return results


def _sum_profile_db_hits(profile_node) -> tuple[int, list[str]]:
    if profile_node is None:
        return 0, []
    if isinstance(profile_node, dict):
        hits = int(profile_node.get("dbHits") or profile_node.get("db_hits") or 0)
        op = profile_node.get("operatorType") or profile_node.get("operator_type") or ""
        children = profile_node.get("children") or []
    else:
        hits = int(getattr(profile_node, "db_hits", 0) or 0)
        op = getattr(profile_node, "operator_type", "") or ""
        children = getattr(profile_node, "children", None) or []
    ops = [op] if op else []
    for child in children:
        ch_hits, ch_ops = _sum_profile_db_hits(child)
        hits += ch_hits
        ops.extend(ch_ops)
    return hits, ops


def _run_neo4j_profile_suite(driver) -> list[dict[str, Any]]:
    tests = [
        (
            "B_N1: Plateformes en région Casablanca-Settat",
            "PROFILE MATCH (p:Plateforme {region: 'Casablanca-Settat'}) RETURN p.entrepot_id, p.nom",
        ),
        (
            "B_N2: Clients PLATINUM avec leurs commandes",
            "PROFILE MATCH (c:Client {segment_tier: 'PLATINUM'})-[:PASSE_COMMANDE]->(cmd:Commande) RETURN c.client_id, count(cmd) AS nb",
        ),
        (
            "B_N3: Commandes RETARDEE de priorité URGENTE",
            "PROFILE MATCH (cmd:Commande {statut: 'RETARDEE', priorite: 'URGENTE'}) RETURN cmd.commande_id, cmd.delai_reel_h",
        ),
        (
            "B_N4: Produits catégorie Pharmaceutique en alerte/rupture",
            "PROFILE MATCH (e:Entrepot)-[st:STOCKE {statut_stock: 'ALERTE'}]->(pr:Produit {categorie: 'Pharmaceutique'}) RETURN e.entrepot_id, pr.nom, st.quantite",
        ),
        (
            "B_N5: Corridors Ferroviaire actifs",
            "PROFILE MATCH (a)-[r:ROUTE_VERS {mode_transport: 'Ferroviaire', statut: 'ACTIF'}]->(b) RETURN r.route_id, r.delai_h",
        ),
    ]

    results = []
    with driver.session(database=settings.NEO4J_DATABASE) as session:
        for label, cypher in tests:
            t0 = time.perf_counter()
            res = session.run(cypher)
            rows = list(res)
            summary = res.consume()
            wall_ms = round((time.perf_counter() - t0) * 1000, 3)

            total_hits, ops = _sum_profile_db_hits(summary.profile)
            scan_op = next(
                (op for op in ops if any(k in op for k in ("IndexSeek", "IndexScan", "LabelScan", "RelationshipTypeScan", "AllNodesScan"))),
                ops[-1] if ops else "N/A",
            )
            results.append(
                {
                    "query": label,
                    "rows_returned": len(rows),
                    "total_db_hits": total_hits,
                    "primary_scan_operator": scan_op,
                    "result_available_after_ms": summary.result_available_after,
                    "wallTimeMs": wall_ms,
                }
            )
    return results


def run_all_benchmarks(output_dir: Path = REPORTS_DIR) -> dict[str, Any]:
    """Run before/after index benchmarks on both MongoDB and Neo4j and persist reports."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. MongoDB explain('executionStats') before & after secondary indexes
    mongo_client = get_mongo_client()
    try:
        db = get_mongo_db(mongo_client)
        mongo_drop_indexes(db)
        mongo_before = _run_mongo_explain_suite(db)
        mongo_create_indexes(db)
        mongo_after = _run_mongo_explain_suite(db)
    finally:
        mongo_client.close()

    mongo_comparison = []
    for b, a in zip(mongo_before, mongo_after):
        reduction = round(
            ((b["totalDocsExamined"] - a["totalDocsExamined"]) / max(1, b["totalDocsExamined"])) * 100.0, 1
        )
        mongo_comparison.append(
            {
                "query": b["query"],
                "collection": b["collection"],
                "nReturned": a["nReturned"],
                "before_stage": b["scan_stage"],
                "after_stage": a["scan_stage"],
                "before_docs_examined": b["totalDocsExamined"],
                "after_docs_examined": a["totalDocsExamined"],
                "docs_reduction_pct": reduction,
                "before_ms": b["wallTimeMs"],
                "after_ms": a["wallTimeMs"],
            }
        )

    # 2. Neo4j PROFILE before & after secondary indexes
    driver = get_neo4j_driver()
    try:
        neo4j_drop_indexes(driver)
        time.sleep(0.5)
        neo4j_before = _run_neo4j_profile_suite(driver)
        neo4j_create_indexes(driver)
        # Wait briefly for online index population
        with driver.session(database=settings.NEO4J_DATABASE) as session:
            session.run("CALL db.awaitIndexes(30)").consume()
        neo4j_after = _run_neo4j_profile_suite(driver)
    finally:
        driver.close()

    neo4j_comparison = []
    for b, a in zip(neo4j_before, neo4j_after):
        hits_red = round(
            ((b["total_db_hits"] - a["total_db_hits"]) / max(1, b["total_db_hits"])) * 100.0, 1
        )
        neo4j_comparison.append(
            {
                "query": b["query"],
                "rows_returned": a["rows_returned"],
                "before_operator": b["primary_scan_operator"],
                "after_operator": a["primary_scan_operator"],
                "before_db_hits": b["total_db_hits"],
                "after_db_hits": a["total_db_hits"],
                "db_hits_reduction_pct": hits_red,
                "before_ms": b["wallTimeMs"],
                "after_ms": a["wallTimeMs"],
            }
        )

    payload = {
        "mongodb_explain": mongo_comparison,
        "neo4j_profile": neo4j_comparison,
    }

    (output_dir / "performance_benchmarks.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Also write a clean Markdown summary table
    md_lines = [
        "# Benchmarks de Performance — Avant / Après Indexation",
        "",
        "## 1. MongoDB — `explain(\"executionStats\")`",
        "",
        "| Requête | Collection | Retournés | Plan Avant | Plan Après | Docs examinés Avant | Docs examinés Après | Réduction docs |",
        "| :--- | :--- | ---: | :--- | :--- | ---: | ---: | ---: |",
    ]
    for r in mongo_comparison:
        md_lines.append(
            f"| {r['query']} | `{r['collection']}` | {r['nReturned']} | `{r['before_stage']}` | `{r['after_stage']}` | {r['before_docs_examined']} | {r['after_docs_examined']} | **{r['docs_reduction_pct']}%** |"
        )

    md_lines += [
        "",
        "## 2. Neo4j — `PROFILE` (dbHits & Plan d'exécution)",
        "",
        "| Requête Cypher | Lignes | Opérateur Avant | Opérateur Après | dbHits Avant | dbHits Après | Réduction dbHits |",
        "| :--- | ---: | :--- | :--- | ---: | ---: | ---: |",
    ]
    for r in neo4j_comparison:
        md_lines.append(
            f"| {r['query']} | {r['rows_returned']} | `{r['before_operator']}` | `{r['after_operator']}` | {r['before_db_hits']} | {r['after_db_hits']} | **{r['db_hits_reduction_pct']}%** |"
        )

    (output_dir / "performance_benchmarks.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    res = run_all_benchmarks()
    print(json.dumps(res, indent=2, ensure_ascii=False))

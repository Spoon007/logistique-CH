"""Graph analytics & algorithm comparison engine backed by Neo4j + NetworkX.

Implements and compares:
  1. Multi-criteria Routing:
     - Dijkstra (min cost, min delay, composite weighted score)
     - A* with admissible Haversine geo-heuristic (speed & optimality comparison vs Dijkstra)
     - Yen's K-Shortest Simple Paths (resilient alternatives & Pareto trade-offs)
  2. Disruption Simulation & Resilience:
     - Node (Plateforme/Entrepot) or Route outage simulation
     - Automatic rerouting, cost/delay delta, disconnected O-D pairs & exposed active orders
  3. Criticality & Fragility Comparison:
     - Betweenness Centrality vs PageRank vs True Simulated Failure Impact
     - Structural Articulation Points & Bridges (Single Points of Failure)
  4. Community Detection (Louvain):
     - Regional logistics clusters, modularity score & inter-cluster bridge routes
"""

from __future__ import annotations

import math
import time
from typing import Any

import networkx as nx
import numpy as np
from neo4j import Driver

from src.config import settings


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


class LogisticsGraphEngine:
    """Loads the live supply chain topology from Neo4j and runs comparative graph algorithms."""

    def __init__(self, driver: Driver) -> None:
        self.driver = driver
        self.multi_graph: nx.MultiDiGraph = nx.MultiDiGraph()
        self.nodes_meta: dict[str, dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        """Fetch all logistics nodes (Fournisseur, Plateforme, Entrepot, Client) and ROUTE_VERS edges from Neo4j."""
        mg = nx.MultiDiGraph()
        nodes_meta: dict[str, dict[str, Any]] = {}

        with self.driver.session(database=settings.NEO4J_DATABASE) as session:
            node_rows = session.run(
                """
                MATCH (n)
                WHERE n:Fournisseur OR n:Plateforme OR n:Entrepot OR n:Client
                RETURN coalesce(n.entrepot_id, n.fournisseur_id, n.client_id) AS id,
                       labels(n)[0] AS label,
                       n.nom AS nom,
                       n.ville AS ville,
                       n.region AS region,
                       n.pays AS pays,
                       n.lat AS lat,
                       n.lon AS lon,
                       coalesce(n.sous_type, n.segment_tier, 'STANDARD') AS sous_type,
                       coalesce(n.statut, 'ACTIF') AS statut,
                       coalesce(n.taux_occupation, 0.0) AS taux_occupation,
                       coalesce(n.capacite_tonnes, 0) AS capacite_tonnes
                """
            )
            for row in node_rows:
                rec = row.data()
                nid = rec["id"]
                nodes_meta[nid] = rec
                mg.add_node(nid, **rec)

            edge_rows = session.run(
                """
                MATCH (a)-[r:ROUTE_VERS]->(b)
                RETURN coalesce(a.entrepot_id, a.fournisseur_id, a.client_id) AS src,
                       coalesce(b.entrepot_id, b.fournisseur_id, b.client_id) AS dst,
                       r.route_id AS route_id,
                       r.mode_transport AS mode_transport,
                       r.distance_km AS distance_km,
                       r.cout_mad AS cout_mad,
                       r.delai_h AS delai_h,
                       r.capacite_tonnes AS capacite_tonnes,
                       r.fiabilite AS fiabilite,
                       r.co2_kg AS co2_kg,
                       r.statut AS statut
                """
            )
            for row in edge_rows:
                e = row.data()
                mg.add_edge(e["src"], e["dst"], key=e["route_id"], **e)

        self.multi_graph = mg
        self.nodes_meta = nodes_meta

    def _edge_weight(
        self,
        edge_data: dict[str, Any],
        w_cost: float,
        w_delay: float,
        w_risk: float,
        criterion: str = "composite",
    ) -> float:
        if criterion == "cost":
            return float(edge_data["cout_mad"])
        if criterion == "delay":
            return float(edge_data["delai_h"])
        if criterion == "co2":
            return float(edge_data["co2_kg"])
        # Normalized multi-criteria score (cost scaled by 10,000 MAD, delay scaled by 24h, risk = 1 - fiabilite)
        c_norm = float(edge_data["cout_mad"]) / 10000.0
        d_norm = float(edge_data["delai_h"]) / 24.0
        r_norm = (1.0 - float(edge_data["fiabilite"])) * 5.0
        congestion_penalty = 0.25 if edge_data.get("statut") == "CONGESTIONNE" else 0.0
        return max(0.001, w_cost * c_norm + w_delay * d_norm + w_risk * r_norm + congestion_penalty)

    def build_weighted_digraph(
        self,
        w_cost: float = 0.4,
        w_delay: float = 0.4,
        w_risk: float = 0.2,
        criterion: str = "composite",
        excluded_nodes: set[str] | None = None,
        excluded_routes: set[str] | None = None,
        allowed_modes: set[str] | None = None,
    ) -> nx.DiGraph:
        """Collapse multi-modal edges to the best directed edge per (u, v) for the requested criterion."""
        excluded_nodes = excluded_nodes or set()
        excluded_routes = excluded_routes or set()
        dg = nx.DiGraph()

        for nid, meta in self.nodes_meta.items():
            if nid not in excluded_nodes:
                dg.add_node(nid, **meta)

        for u, v, _, data in self.multi_graph.edges(keys=True, data=True):
            if u in excluded_nodes or v in excluded_nodes:
                continue
            if data["route_id"] in excluded_routes:
                continue
            if allowed_modes and data["mode_transport"] not in allowed_modes:
                continue
            weight = self._edge_weight(data, w_cost, w_delay, w_risk, criterion)
            if not dg.has_edge(u, v) or weight < dg[u][v]["weight"]:
                dg.add_edge(u, v, weight=weight, **data)
        return dg

    def _summarize_path(self, dg: nx.DiGraph, node_path: list[str]) -> dict[str, Any]:
        legs = []
        total_cost = 0.0
        total_delay = 0.0
        total_dist = 0.0
        total_co2 = 0.0
        total_weight = 0.0
        reliability = 1.0

        for u, v in zip(node_path[:-1], node_path[1:]):
            e = dg[u][v]
            total_cost += float(e["cout_mad"])
            total_delay += float(e["delai_h"])
            total_dist += float(e["distance_km"])
            total_co2 += float(e["co2_kg"])
            total_weight += float(e["weight"])
            reliability *= float(e["fiabilite"])
            legs.append(
                {
                    "route_id": e["route_id"],
                    "from_id": u,
                    "from_nom": self.nodes_meta[u]["nom"],
                    "from_ville": self.nodes_meta[u]["ville"],
                    "to_id": v,
                    "to_nom": self.nodes_meta[v]["nom"],
                    "to_ville": self.nodes_meta[v]["ville"],
                    "mode_transport": e["mode_transport"],
                    "distance_km": e["distance_km"],
                    "cout_mad": e["cout_mad"],
                    "delai_h": e["delai_h"],
                    "fiabilite": e["fiabilite"],
                    "co2_kg": e["co2_kg"],
                }
            )

        coords = [
            {
                "id": nid,
                "nom": self.nodes_meta[nid]["nom"],
                "ville": self.nodes_meta[nid]["ville"],
                "label": self.nodes_meta[nid]["label"],
                "lat": self.nodes_meta[nid]["lat"],
                "lon": self.nodes_meta[nid]["lon"],
            }
            for nid in node_path
        ]
        return {
            "nodes": node_path,
            "steps_readable": [f"{c['id']} ({c['ville']})" for c in coords],
            "coordinates": coords,
            "legs": legs,
            "modes": [leg["mode_transport"] for leg in legs],
            "hops": len(legs),
            "cout_total_mad": round(total_cost, 2),
            "delai_total_h": round(total_delay, 2),
            "distance_totale_km": round(total_dist, 1),
            "co2_total_kg": round(total_co2, 1),
            "fiabilite_globale": round(reliability, 4),
            "score_objectif": round(total_weight, 4),
        }

    # ------------------------------------------------------------------
    # ALGORITHMS 1A / 1B / 1C : Multi-criteria Routing Comparison
    # (Dijkstra vs A* Haversine vs Yen's K-Shortest Paths)
    # ------------------------------------------------------------------
    def optimize_route_comparison(
        self,
        origin_id: str,
        target_id: str,
        w_cost: float = 0.4,
        w_delay: float = 0.4,
        w_risk: float = 0.2,
        criterion: str = "composite",
        k_alternatives: int = 3,
        excluded_nodes: set[str] | None = None,
        excluded_routes: set[str] | None = None,
        allowed_modes: set[str] | None = None,
    ) -> dict[str, Any]:
        """Compare Dijkstra, A* (with geo heuristic), and Yen's K-Shortest Paths on the requested corridor."""
        dg = self.build_weighted_digraph(
            w_cost=w_cost,
            w_delay=w_delay,
            w_risk=w_risk,
            criterion=criterion,
            excluded_nodes=excluded_nodes,
            excluded_routes=excluded_routes,
            allowed_modes=allowed_modes,
        )
        if origin_id not in dg or target_id not in dg:
            return {"reachable": False, "reason": "Origin or target node not in active graph."}

        # 1A. Dijkstra
        t0 = time.perf_counter()
        try:
            dijkstra_nodes = nx.dijkstra_path(dg, origin_id, target_id, weight="weight")
        except nx.NetworkXNoPath:
            return {"reachable": False, "reason": "Aucun chemin disponible entre l'origine et la destination."}
        dijkstra_ms = round((time.perf_counter() - t0) * 1000, 3)
        dijkstra_res = self._summarize_path(dg, dijkstra_nodes)

        # 1B. A* with admissible Haversine lower-bound heuristic
        def astar_heuristic(u: str, v: str) -> float:
            nu, nv = self.nodes_meta[u], self.nodes_meta[v]
            dist = _haversine_km(nu["lat"], nu["lon"], nv["lat"], nv["lon"])
            if criterion == "cost":
                return dist * 3.2  # lower bound < min maritime cost/km (3.8)
            if criterion == "delay":
                return dist / 650.0  # lower bound < max air speed (620 km/h)
            if criterion == "co2":
                return dist * 0.14
            # Admissible lower bound for composite score
            return w_cost * (dist * 3.2 / 10000.0) + w_delay * (dist / 650.0 / 24.0)

        t1 = time.perf_counter()
        astar_nodes = nx.astar_path(dg, origin_id, target_id, heuristic=astar_heuristic, weight="weight")
        astar_ms = round((time.perf_counter() - t1) * 1000, 3)
        astar_res = self._summarize_path(dg, astar_nodes)

        # 1C. Yen's K-Shortest Simple Paths (resilient alternatives)
        t2 = time.perf_counter()
        k_paths = []
        gen = nx.shortest_simple_paths(dg, origin_id, target_id, weight="weight")
        for idx, p in enumerate(gen):
            if idx >= k_alternatives:
                break
            summary = self._summarize_path(dg, p)
            summary["rank"] = idx + 1
            k_paths.append(summary)
        yen_ms = round((time.perf_counter() - t2) * 1000, 3)

        # Also compute pure single-objective optima (Min Cost & Min Delay) for multi-criteria Pareto comparison
        pareto = {}
        for mode_crit in ("cost", "delay", "co2"):
            dg_c = self.build_weighted_digraph(
                criterion=mode_crit,
                excluded_nodes=excluded_nodes,
                excluded_routes=excluded_routes,
                allowed_modes=allowed_modes,
            )
            try:
                p_c = nx.dijkstra_path(dg_c, origin_id, target_id, weight="weight")
                pareto[mode_crit] = self._summarize_path(dg_c, p_c)
            except nx.NetworkXNoPath:
                pareto[mode_crit] = None

        return {
            "reachable": True,
            "origin": self.nodes_meta[origin_id],
            "target": self.nodes_meta[target_id],
            "criterion": criterion,
            "weights": {"cost": w_cost, "delay": w_delay, "risk": w_risk},
            "dijkstra": {**dijkstra_res, "execution_ms": dijkstra_ms},
            "astar": {
                **astar_res,
                "execution_ms": astar_ms,
                "matches_dijkstra_optimum": abs(astar_res["score_objectif"] - dijkstra_res["score_objectif"]) < 1e-4,
            },
            "yen_k_shortest": {
                "k": len(k_paths),
                "execution_ms": yen_ms,
                "alternatives": k_paths,
            },
            "single_objective_benchmarks": pareto,
        }

    # ------------------------------------------------------------------
    # DISRUPTION SIMULATION (Node / Route Outage & Rerouting)
    # ------------------------------------------------------------------
    def simulate_disruption(
        self,
        failed_nodes: list[str] | None = None,
        failed_routes: list[str] | None = None,
        origin_id: str | None = None,
        target_id: str | None = None,
    ) -> dict[str, Any]:
        """Simulate failure of platforms/warehouses/routes and quantify network resilience."""
        excl_nodes = set(failed_nodes or [])
        excl_routes = set(failed_routes or [])

        dg_before = self.build_weighted_digraph(criterion="composite")
        dg_after = self.build_weighted_digraph(
            criterion="composite",
            excluded_nodes=excl_nodes,
            excluded_routes=excl_routes,
        )

        # Strategic national + international benchmark O-D pairs (major gateways -> regional hubs)
        strategic_pairs = [
            ("PLT-001", "PLT-012"),  # Tanger Med -> Marrakech
            ("PLT-001", "PLT-021"),  # Tanger Med -> Agadir
            ("PLT-001", "PLT-018"),  # Tanger Med -> Oujda
            ("PLT-001", "PLT-028"),  # Tanger Med -> Laâyoune
            ("PLT-004", "PLT-015"),  # Casablanca Port -> Fès
            ("PLT-004", "PLT-021"),  # Casablanca Port -> Agadir
            ("PLT-004", "PLT-029"),  # Casablanca Port -> Dakhla
            ("PLT-030", "PLT-006"),  # Algésiras -> Casablanca Zenata
            ("PLT-032", "PLT-012"),  # Marseille -> Marrakech
            ("PLT-010", "PLT-025"),  # Rabat -> Errachidia
            ("PLT-012", "PLT-018"),  # Marrakech -> Oujda
            ("PLT-015", "PLT-021"),  # Fès -> Agadir
        ]
        if origin_id and target_id:
            strategic_pairs.insert(0, (origin_id, target_id))

        corridor_impacts = []
        disconnected = 0
        rerouted = 0
        unchanged = 0
        delta_costs = []
        delta_delays = []

        for o, d in strategic_pairs:
            if o in excl_nodes or d in excl_nodes or o not in dg_before or d not in dg_before:
                continue
            try:
                p_before = self._summarize_path(dg_before, nx.dijkstra_path(dg_before, o, d, weight="weight"))
            except nx.NetworkXNoPath:
                continue

            try:
                p_after = self._summarize_path(dg_after, nx.dijkstra_path(dg_after, o, d, weight="weight"))
                same_path = p_before["nodes"] == p_after["nodes"]
                d_cost = round(p_after["cout_total_mad"] - p_before["cout_total_mad"], 2)
                d_delay = round(p_after["delai_total_h"] - p_before["delai_total_h"], 2)
                if same_path:
                    status = "INCHANGE"
                    unchanged += 1
                else:
                    status = "REROUTE"
                    rerouted += 1
                    delta_costs.append(d_cost)
                    delta_delays.append(d_delay)
                corridor_impacts.append(
                    {
                        "origin_id": o,
                        "origin_ville": self.nodes_meta[o]["ville"],
                        "target_id": d,
                        "target_ville": self.nodes_meta[d]["ville"],
                        "status": status,
                        "before": p_before,
                        "after": p_after,
                        "delta_cost_mad": d_cost,
                        "delta_delay_h": d_delay,
                    }
                )
            except nx.NetworkXNoPath:
                disconnected += 1
                corridor_impacts.append(
                    {
                        "origin_id": o,
                        "origin_ville": self.nodes_meta[o]["ville"],
                        "target_id": d,
                        "target_ville": self.nodes_meta[d]["ville"],
                        "status": "ROMPU",
                        "before": p_before,
                        "after": None,
                        "delta_cost_mad": None,
                        "delta_delay_h": None,
                    }
                )

        # Query Neo4j for directly exposed active orders/clients linked to failed nodes
        exposed_orders = 0
        exposed_revenue = 0.0
        exposed_clients = 0
        if excl_nodes:
            with self.driver.session(database=settings.NEO4J_DATABASE) as session:
                rec = session.run(
                    """
                    MATCH (n)
                    WHERE coalesce(n.entrepot_id, n.fournisseur_id, n.client_id) IN $ids
                    OPTIONAL MATCH (n)-[:ROUTE_VERS*0..2]->(e:Entrepot)<-[:EXPEDIEE_DE]-(cmd:Commande)<-[:PASSE_COMMANDE]-(c:Client)
                    RETURN count(DISTINCT cmd) AS nb_orders,
                           round(sum(DISTINCT coalesce(cmd.montant_total_mad, 0.0)), 2) AS ca_mad,
                           count(DISTINCT c) AS nb_clients
                    """,
                    ids=list(excl_nodes),
                ).single()
                if rec:
                    exposed_orders = rec["nb_orders"]
                    exposed_revenue = rec["ca_mad"]
                    exposed_clients = rec["nb_clients"]

        total_eval = max(1, disconnected + rerouted + unchanged)
        avg_extra_cost = round(float(np.mean(delta_costs)), 2) if delta_costs else 0.0
        avg_extra_delay = round(float(np.mean(delta_delays)), 2) if delta_delays else 0.0
        resilience_score = round(
            max(0.0, 100.0 - (disconnected / total_eval) * 75.0 - (rerouted / total_eval) * 20.0 - min(15.0, max(0.0, avg_extra_delay) * 1.2)),
            1,
        )

        return {
            "failed_nodes": [
                {"id": nid, "nom": self.nodes_meta[nid]["nom"], "ville": self.nodes_meta[nid]["ville"]}
                for nid in excl_nodes
                if nid in self.nodes_meta
            ],
            "failed_routes": list(excl_routes),
            "summary": {
                "corridors_evalues": total_eval,
                "corridors_inchanges": unchanged,
                "corridors_reroutes": rerouted,
                "corridors_rompus": disconnected,
                "surcout_moyen_mad": avg_extra_cost,
                "surdelai_moyen_h": avg_extra_delay,
                "commandes_exposees": exposed_orders,
                "clients_exposes": exposed_clients,
                "ca_expose_mad": exposed_revenue,
                "score_resilience_pct": resilience_score,
            },
            "corridor_impacts": corridor_impacts,
        }

    # ------------------------------------------------------------------
    # ALGORITHMS 2A / 2B / 2C : Critical Hubs & Fragility Comparison
    # (Betweenness Centrality vs PageRank vs True Disruption Impact + Articulation Points)
    # ------------------------------------------------------------------
    def analyze_critical_hubs(self, top_k: int = 15) -> dict[str, Any]:
        """Compare Betweenness Centrality, PageRank, Articulation Points, and Simulated Failure Impact."""
        dg = self.build_weighted_digraph(criterion="delay")
        # Focus subgraph on transit infrastructure (Plateformes + Entrepots) for structural fragility
        infra_nodes = [
            nid for nid, m in self.nodes_meta.items() if m["label"] in {"Plateforme", "Entrepot"}
        ]
        infra_dg = dg.subgraph(infra_nodes).copy()
        infra_ug = infra_dg.to_undirected()

        # 2A. Weighted Betweenness Centrality
        t0 = time.perf_counter()
        betweenness = nx.betweenness_centrality(infra_dg, weight="weight", normalized=True)
        bt_ms = round((time.perf_counter() - t0) * 1000, 2)

        # 2B. PageRank
        t1 = time.perf_counter()
        pagerank = nx.pagerank(infra_dg, alpha=0.85)
        pr_ms = round((time.perf_counter() - t1) * 1000, 2)

        # 2C. Structural Articulation Points & Bridges (Single Points of Failure)
        articulation_pts = set(nx.articulation_points(infra_ug))
        bridges = [
            {
                "from_id": u,
                "from_nom": self.nodes_meta[u]["nom"],
                "to_id": v,
                "to_nom": self.nodes_meta[v]["nom"],
            }
            for u, v in nx.bridges(infra_ug)
        ]

        # 2D. True Simulated Failure Impact for the top 20 candidate hubs
        top_candidates = sorted(
            infra_nodes,
            key=lambda n: betweenness.get(n, 0.0) + pagerank.get(n, 0.0) * 2.0,
            reverse=True,
        )[:20]

        # Precompute baseline all-pairs shortest delays among major hubs (first 35 canonical Plateformes)
        major_hubs = [f"PLT-{i:03d}" for i in range(1, 36) if f"PLT-{i:03d}" in infra_dg]
        base_lengths = dict(nx.all_pairs_dijkstra_path_length(infra_dg, weight="delai_h"))

        impact_scores: dict[str, dict[str, Any]] = {}
        t2 = time.perf_counter()
        for hub in top_candidates:
            sub = infra_dg.copy()
            sub.remove_node(hub)
            after_lengths = dict(nx.all_pairs_dijkstra_path_length(sub, weight="delai_h"))

            total_pairs = 0
            broken_pairs = 0
            degraded_pairs = 0
            delay_increases = []
            for o in major_hubs:
                if o == hub:
                    continue
                for d in major_hubs:
                    if d == hub or o == d:
                        continue
                    if d not in base_lengths.get(o, {}):
                        continue
                    total_pairs += 1
                    b_val = base_lengths[o][d]
                    a_val = after_lengths.get(o, {}).get(d)
                    if a_val is None:
                        broken_pairs += 1
                    elif a_val > b_val + 0.05:
                        degraded_pairs += 1
                        delay_increases.append(a_val - b_val)

            pct_impacted = round(((broken_pairs + degraded_pairs) / max(1, total_pairs)) * 100.0, 2)
            pct_broken = round((broken_pairs / max(1, total_pairs)) * 100.0, 2)
            avg_inc = round(float(np.mean(delay_increases)), 2) if delay_increases else 0.0
            # Composite fragility score (0..100)
            fragility_idx = round(min(100.0, pct_broken * 2.5 + pct_impacted * 0.8 + avg_inc * 1.5), 2)
            impact_scores[hub] = {
                "pct_pairs_impacted": pct_impacted,
                "pct_pairs_broken": pct_broken,
                "avg_delay_increase_h": avg_inc,
                "fragility_index": fragility_idx,
            }
        sim_ms = round((time.perf_counter() - t2) * 1000, 2)

        ranked_hubs = []
        for hub in top_candidates:
            meta = self.nodes_meta[hub]
            imp = impact_scores[hub]
            ranked_hubs.append(
                {
                    "id": hub,
                    "nom": meta["nom"],
                    "label": meta["label"],
                    "ville": meta["ville"],
                    "region": meta["region"],
                    "pays": meta["pays"],
                    "lat": meta["lat"],
                    "lon": meta["lon"],
                    "degree": infra_dg.degree(hub),
                    "betweenness": round(betweenness.get(hub, 0.0), 4),
                    "pagerank": round(pagerank.get(hub, 0.0), 4),
                    "is_articulation_point": hub in articulation_pts,
                    **imp,
                }
            )

        ranked_hubs.sort(key=lambda x: x["fragility_index"], reverse=True)

        # Compute rank correlation (Spearman) between Betweenness, PageRank, and True Fragility
        def _rank_corr(vals_a: list[float], vals_b: list[float]) -> float:
            ra = np.argsort(np.argsort(vals_a))
            rb = np.argsort(np.argsort(vals_b))
            if np.std(ra) == 0 or np.std(rb) == 0:
                return 0.0
            return round(float(np.corrcoef(ra, rb)[0, 1]), 3)

        bt_vals = [h["betweenness"] for h in ranked_hubs]
        pr_vals = [h["pagerank"] for h in ranked_hubs]
        fi_vals = [h["fragility_index"] for h in ranked_hubs]

        return {
            "timings_ms": {
                "betweenness_centrality": bt_ms,
                "pagerank": pr_ms,
                "simulated_failure_impact": sim_ms,
            },
            "correlations": {
                "betweenness_vs_fragility_spearman": _rank_corr(bt_vals, fi_vals),
                "pagerank_vs_fragility_spearman": _rank_corr(pr_vals, fi_vals),
                "betweenness_vs_pagerank_spearman": _rank_corr(bt_vals, pr_vals),
            },
            "articulation_points": [
                {
                    "id": nid,
                    "nom": self.nodes_meta[nid]["nom"],
                    "ville": self.nodes_meta[nid]["ville"],
                    "region": self.nodes_meta[nid]["region"],
                }
                for nid in sorted(articulation_pts)
            ],
            "bridges": bridges,
            "top_critical_hubs": ranked_hubs[:top_k],
        }

    # ------------------------------------------------------------------
    # ALGORITHM 3 (Bonus) : Louvain Community Detection
    # ------------------------------------------------------------------
    def detect_logistics_communities(self) -> dict[str, Any]:
        """Detect regional logistics clusters using Louvain community detection."""
        dg = self.build_weighted_digraph(criterion="delay")
        infra_nodes = [nid for nid, m in self.nodes_meta.items() if m["label"] in {"Plateforme", "Entrepot"}]
        ug = dg.subgraph(infra_nodes).to_undirected()
        # Use inverse delay as affinity weight (closer/faster hubs belong to same cluster)
        for u, v, d in ug.edges(data=True):
            d["affinity"] = 1.0 / max(0.5, float(d.get("delai_h", 1.0)))

        communities = nx.community.louvain_communities(ug, weight="affinity", seed=42)
        modularity = round(float(nx.community.modularity(ug, communities, weight="affinity")), 4)

        node_to_comm: dict[str, int] = {}
        clusters = []
        for idx, comm in enumerate(sorted(communities, key=len, reverse=True), start=1):
            for nid in comm:
                node_to_comm[nid] = idx
            regions = sorted({self.nodes_meta[n]["region"] for n in comm})
            villes = sorted({self.nodes_meta[n]["ville"] for n in comm})
            clusters.append(
                {
                    "community_id": idx,
                    "size": len(comm),
                    "regions": regions,
                    "sample_cities": villes[:6],
                    "node_ids": sorted(comm),
                }
            )

        inter_cluster_bridges = []
        for u, v, d in ug.edges(data=True):
            cu, cv = node_to_comm[u], node_to_comm[v]
            if cu != cv:
                inter_cluster_bridges.append(
                    {
                        "from_id": u,
                        "from_ville": self.nodes_meta[u]["ville"],
                        "from_cluster": cu,
                        "to_id": v,
                        "to_ville": self.nodes_meta[v]["ville"],
                        "to_cluster": cv,
                        "mode_transport": d.get("mode_transport"),
                        "delai_h": d.get("delai_h"),
                    }
                )

        return {
            "num_communities": len(clusters),
            "modularity": modularity,
            "communities": clusters,
            "inter_cluster_bridges_count": len(inter_cluster_bridges),
            "sample_inter_cluster_bridges": inter_cluster_bridges[:15],
        }

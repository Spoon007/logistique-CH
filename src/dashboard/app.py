"""Interactive Supply Chain Optimization Dashboard (Streamlit + Plotly + MongoDB + Neo4j).

Run:
    streamlit run src/dashboard/app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Ensure project root is importable when invoked via `streamlit run src/dashboard/app.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.algorithms.graph_analytics import LogisticsGraphEngine
from src.algorithms.ml_delay_predictor import DeliveryDelayMLModel
from src.config import REPORTS_DIR
from src.db.mongo_client import get_mongo_client, get_mongo_db
from src.db.neo4j_client import get_graph_summary, get_neo4j_driver
from src.queries.mongo_queries import get_mongo_queries_catalog, run_mongo_query
from src.queries.neo4j_queries import get_cypher_queries_catalog, run_cypher_query

st.set_page_config(
    page_title="Logistique-CH | Optimisation Chaîne Logistique (NoSQL)",
    page_icon="🚚",
    layout="wide",
)


@st.cache_resource
def init_services():
    mongo_client = get_mongo_client()
    db = get_mongo_db(mongo_client)
    neo4j_driver = get_neo4j_driver()
    engine = LogisticsGraphEngine(neo4j_driver)
    ml_model = DeliveryDelayMLModel()
    ml_model.train(db)
    return db, neo4j_driver, engine, ml_model


def build_network_map(
    engine: LogisticsGraphEngine,
    highlight_paths: list[dict] | None = None,
    failed_nodes: set[str] | None = None,
) -> go.Figure:
    """Plot the supply chain hubs on an interactive geographic map with optional highlighted routes."""
    failed_nodes = failed_nodes or set()
    fig = go.Figure()

    # Background sample of backbone routes between major hubs
    lats_bg, lons_bg = [], []
    for u, v, d in engine.multi_graph.edges(data=True):
        mu, mv = engine.nodes_meta[u], engine.nodes_meta[v]
        if mu["label"] == "Plateforme" and mv["label"] == "Plateforme":
            lats_bg.extend([mu["lat"], mv["lat"], None])
            lons_bg.extend([mu["lon"], mv["lon"], None])
    fig.add_trace(
        go.Scattergeo(
            lat=lats_bg,
            lon=lons_bg,
            mode="lines",
            line={"width": 1, "color": "rgba(140, 160, 185, 0.35)"},
            name="Corridors backbone",
            hoverinfo="skip",
        )
    )

    # Plot nodes by label
    label_styles = {
        "Plateforme": {"color": "#1d4ed8", "size": 9, "symbol": "diamond"},
        "Entrepot": {"color": "#059669", "size": 7, "symbol": "square"},
        "Fournisseur": {"color": "#d97706", "size": 6, "symbol": "triangle-up"},
    }
    for lbl, style in label_styles.items():
        subset = [m for m in engine.nodes_meta.values() if m["label"] == lbl and m["id"] not in failed_nodes]
        fig.add_trace(
            go.Scattergeo(
                lat=[m["lat"] for m in subset],
                lon=[m["lon"] for m in subset],
                text=[f"{m['id']} — {m['nom']} ({m['ville']}, {m['pays']})" for m in subset],
                mode="markers",
                marker=style,
                name=lbl,
            )
        )

    # Highlight failed nodes in red
    if failed_nodes:
        f_subset = [engine.nodes_meta[nid] for nid in failed_nodes if nid in engine.nodes_meta]
        fig.add_trace(
            go.Scattergeo(
                lat=[m["lat"] for m in f_subset],
                lon=[m["lon"] for m in f_subset],
                text=[f"RUPTURE: {m['id']} — {m['nom']}" for m in f_subset],
                mode="markers",
                marker={"color": "#dc2626", "size": 16, "symbol": "x"},
                name="Hub en rupture",
            )
        )

    # Highlight computed optimal / fallback paths
    palette = ["#ef4444", "#10b981", "#8b5cf6", "#f59e0b"]
    for idx, p_info in enumerate(highlight_paths or []):
        coords = p_info["coordinates"]
        color = p_info.get("color", palette[idx % len(palette)])
        dash = p_info.get("dash", "solid")
        fig.add_trace(
            go.Scattergeo(
                lat=[c["lat"] for c in coords],
                lon=[c["lon"] for c in coords],
                text=[f"{c['id']} ({c['ville']})" for c in coords],
                mode="lines+markers",
                line={"width": 3.5, "color": color, "dash": dash},
                marker={"size": 9, "color": color},
                name=p_info.get("name", f"Itinéraire #{idx + 1}"),
            )
        )

    fig.update_geos(
        projection_type="natural earth",
        lataxis_range=[13, 54],
        lonaxis_range=[-20, 12],
        showland=True,
        landcolor="#f1f5f9",
        showocean=True,
        oceancolor="#e0f2fe",
        showcountries=True,
        countrycolor="#94a3b8",
    )
    fig.update_layout(
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        height=470,
        legend={"orientation": "h", "y": -0.05},
    )
    return fig


def main():
    st.title("🚚 Logistique-CH — Optimisation d'une Chaîne Logistique")
    st.caption("Architecture hybride NoSQL : **MongoDB** (données métier & agrégations) + **Neo4j** (graphe, itinéraires multicritères & résilience)")

    try:
        db, neo4j_driver, engine, ml_model = init_services()
    except Exception as exc:
        st.error(f"Impossible de se connecter à MongoDB ou Neo4j : {exc}")
        st.info("Vérifiez que MongoDB et Neo4j sont démarrés et que le script `python -m scripts.bootstrap` a été exécuté.")
        return

    tabs = st.tabs(
        [
            "📊 Vue d'ensemble",
            "🧭 Itinéraires Multicritères",
            "💥 Simulation de Rupture",
            "🎯 Points de Fragilité & Algorithmes",
            "🔍 Requêtes MongoDB / Cypher & Benchmarks",
            "🤖 Prédiction ML des Retards",
        ]
    )

    # ------------------------------------------------------------------
    # TAB 1 : OVERVIEW
    # ------------------------------------------------------------------
    with tabs[0]:
        mongo_counts = {
            c: db[c].count_documents({})
            for c in ["fournisseurs", "entrepots", "clients", "stocks", "commandes"]
        }
        g_stats = get_graph_summary(neo4j_driver)
        nb_retards = db.commandes.count_documents({"en_retard": True})
        nb_alertes_stock = db.stocks.count_documents({"statut_stock": {"$in": ["RUPTURE", "CRITIQUE", "ALERTE"]}})

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Documents MongoDB", f"{sum(mongo_counts.values()):,}")
        c2.metric("Nœuds Neo4j", f"{g_stats['total_nodes']:,}")
        c3.metric("Relations Neo4j", f"{g_stats['total_relationships']:,}")
        c4.metric("Commandes en retard", f"{nb_retards} ({round(nb_retards / max(1, mongo_counts['commandes']) * 100, 1)}%)")
        c5.metric("Stocks en alerte/rupture", f"{nb_alertes_stock}")

        col_map, col_stats = st.columns([2, 1])
        with col_map:
            st.subheader("Carte du réseau Euro-Méditerranéen & Maroc")
            st.plotly_chart(build_network_map(engine), use_container_width=True)
        with col_stats:
            st.subheader("Répartition des données")
            st.markdown("**Collections MongoDB**")
            st.dataframe(
                pd.DataFrame([{"Collection": k, "Documents": v} for k, v in mongo_counts.items()]),
                hide_index=True,
                use_container_width=True,
            )
            st.markdown("**Relations Neo4j**")
            st.dataframe(
                pd.DataFrame([{"Relation": k, "Nombre": v} for k, v in g_stats["relationships_by_type"].items()]),
                hide_index=True,
                use_container_width=True,
            )

    # ------------------------------------------------------------------
    # TAB 2 : MULTI-CRITERIA ROUTING
    # ------------------------------------------------------------------
    with tabs[1]:
        st.subheader("Optimisation d'itinéraires multicritères : Dijkstra vs A* vs Yen K-Shortest")
        hubs_list = sorted(
            [m for m in engine.nodes_meta.values() if m["label"] in {"Plateforme", "Entrepot"}],
            key=lambda x: x["id"],
        )
        hub_labels = {h["id"]: f"{h['id']} — {h['nom']} ({h['ville']})" for h in hubs_list}
        hub_ids = list(hub_labels.keys())

        col_ctrl, col_out = st.columns([1, 2])
        with col_ctrl:
            origin = st.selectbox("Origine", hub_ids, index=hub_ids.index("PLT-001") if "PLT-001" in hub_ids else 0, format_func=lambda x: hub_labels[x])
            target = st.selectbox("Destination", hub_ids, index=hub_ids.index("PLT-021") if "PLT-021" in hub_ids else 5, format_func=lambda x: hub_labels[x])
            criterion = st.radio("Critère principal", ["composite", "cost", "delay", "co2"], horizontal=True)
            w_cost = st.slider("Poids Coût (MAD)", 0.0, 1.0, 0.4, 0.05)
            w_delay = st.slider("Poids Délai (h)", 0.0, 1.0, 0.4, 0.05)
            w_risk = st.slider("Poids Risque (1 - fiabilité)", 0.0, 1.0, 0.2, 0.05)
            modes = st.multiselect("Modes autorisés", ["Routier", "Ferroviaire", "Maritime", "Aérien"], default=["Routier", "Ferroviaire", "Maritime", "Aérien"])
            k_alt = st.slider("Nombre d'alternatives (Yen K-Shortest)", 1, 5, 3)

        res = engine.optimize_route_comparison(
            origin_id=origin,
            target_id=target,
            w_cost=w_cost,
            w_delay=w_delay,
            w_risk=w_risk,
            criterion=criterion,
            k_alternatives=k_alt,
            allowed_modes=set(modes) if modes else None,
        )

        with col_out:
            if not res.get("reachable"):
                st.warning(res.get("reason", "Aucun chemin disponible."))
            else:
                dijk = res["dijkstra"]
                astar = res["astar"]
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Coût optimal", f"{dijk['cout_total_mad']:,.0f} MAD")
                m2.metric("Délai optimal", f"{dijk['delai_total_h']} h")
                m3.metric("Fiabilité globale", f"{dijk['fiabilite_globale'] * 100:.1f}%")
                m4.metric("Émissions CO₂", f"{dijk['co2_total_kg']} kg")

                highlight = [
                    {
                        "name": f"Alt #{alt['rank']} ({alt['cout_total_mad']:.0f} MAD | {alt['delai_total_h']}h)",
                        "coordinates": alt["coordinates"],
                        "dash": "solid" if alt["rank"] == 1 else "dash",
                    }
                    for alt in res["yen_k_shortest"]["alternatives"]
                ]
                st.plotly_chart(build_network_map(engine, highlight_paths=highlight), use_container_width=True)

                st.markdown("#### Comparaison Dijkstra vs A* (heuristique Haversine) vs Critères purs")
                comp_rows = [
                    {
                        "Approche": f"Dijkstra ({criterion})",
                        "Étapes": " → ".join(dijk["steps_readable"]),
                        "Modes": ", ".join(dijk["modes"]),
                        "Coût (MAD)": dijk["cout_total_mad"],
                        "Délai (h)": dijk["delai_total_h"],
                        "CO₂ (kg)": dijk["co2_total_kg"],
                        "Temps (ms)": dijk["execution_ms"],
                    },
                    {
                        "Approche": f"A* Haversine ({criterion})",
                        "Étapes": " → ".join(astar["steps_readable"]),
                        "Modes": ", ".join(astar["modes"]),
                        "Coût (MAD)": astar["cout_total_mad"],
                        "Délai (h)": astar["delai_total_h"],
                        "CO₂ (kg)": astar["co2_total_kg"],
                        "Temps (ms)": astar["execution_ms"],
                    },
                ]
                for crit_name, p_obj in res["single_objective_benchmarks"].items():
                    if p_obj:
                        comp_rows.append(
                            {
                                "Approche": f"Optimum pur : {crit_name.upper()}",
                                "Étapes": " → ".join(p_obj["steps_readable"]),
                                "Modes": ", ".join(p_obj["modes"]),
                                "Coût (MAD)": p_obj["cout_total_mad"],
                                "Délai (h)": p_obj["delai_total_h"],
                                "CO₂ (kg)": p_obj["co2_total_kg"],
                                "Temps (ms)": "-",
                            }
                        )
                st.dataframe(pd.DataFrame(comp_rows), hide_index=True, use_container_width=True)

    # ------------------------------------------------------------------
    # TAB 3 : DISRUPTION SIMULATION
    # ------------------------------------------------------------------
    with tabs[2]:
        st.subheader("Simulation de rupture d'une ou plusieurs plateformes")
        plateformes = sorted(
            [m for m in engine.nodes_meta.values() if m["label"] in {"Plateforme", "Entrepot"}],
            key=lambda x: x["id"],
        )
        p_labels = {p["id"]: f"{p['id']} — {p['nom']} ({p['ville']})" for p in plateformes}
        failed = st.multiselect(
            "Sélectionner les plateformes / entrepôts en rupture",
            options=list(p_labels.keys()),
            default=["PLT-006"] if "PLT-006" in p_labels else [plateformes[0]["id"]],
            format_func=lambda x: p_labels[x],
        )

        if failed:
            sim = engine.simulate_disruption(failed_nodes=failed)
            s = sim["summary"]
            k1, k2, k3, k4, k5 = st.columns(5)
            k1.metric("Score Résilience", f"{s['score_resilience_pct']}/100")
            k2.metric("Corridors rompus", s["corridors_rompus"])
            k3.metric("Corridors reroutés", s["corridors_reroutes"])
            k4.metric("Surcoût moyen", f"+{s['surcout_moyen_mad']:,.0f} MAD")
            k5.metric("CA exposé", f"{s['ca_expose_mad']:,.0f} MAD")

            # Visualize first rerouted corridor before vs after
            highlight_sim = []
            for imp in sim["corridor_impacts"]:
                if imp["status"] == "REROUTE":
                    highlight_sim.append({"name": f"Avant ({imp['origin_ville']}→{imp['target_ville']})", "coordinates": imp["before"]["coordinates"], "color": "#dc2626", "dash": "dot"})
                    highlight_sim.append({"name": f"Contournement ({imp['origin_ville']}→{imp['target_ville']})", "coordinates": imp["after"]["coordinates"], "color": "#10b981", "dash": "solid"})
                    break
            st.plotly_chart(build_network_map(engine, highlight_paths=highlight_sim, failed_nodes=set(failed)), use_container_width=True)

            impact_df = pd.DataFrame(
                [
                    {
                        "Corridor": f"{i['origin_ville']} → {i['target_ville']}",
                        "Statut": i["status"],
                        "Coût avant (MAD)": i["before"]["cout_total_mad"],
                        "Coût après (MAD)": i["after"]["cout_total_mad"] if i["after"] else None,
                        "Δ Coût (MAD)": i["delta_cost_mad"],
                        "Δ Délai (h)": i["delta_delay_h"],
                        "Nouvel itinéraire": " → ".join(i["after"]["steps_readable"]) if i["after"] else "AUCUNE ALTERNATIVE",
                    }
                    for i in sim["corridor_impacts"]
                ]
            )
            st.dataframe(impact_df, hide_index=True, use_container_width=True)

    # ------------------------------------------------------------------
    # TAB 4 : CRITICAL HUBS & ALGORITHMS COMPARISON
    # ------------------------------------------------------------------
    with tabs[3]:
        st.subheader("Comparaison des algorithmes de détection des points de fragilité")
        with st.spinner("Calcul de Betweenness Centrality, PageRank, Points d'articulation et Impact réel de rupture..."):
            crit = engine.analyze_critical_hubs(top_k=15)
            comms = engine.detect_logistics_communities()

        corr = crit["correlations"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Corrélation Betweenness ↔ Impact Réel", f"{corr['betweenness_vs_fragility_spearman']:.3f}")
        c2.metric("Corrélation PageRank ↔ Impact Réel", f"{corr['pagerank_vs_fragility_spearman']:.3f}")
        c3.metric("Points d'articulation (SPOF)", len(crit["articulation_points"]))
        c4.metric("Communautés Louvain (Modularité)", f"{comms['num_communities']} ({comms['modularity']})")

        df_hubs = pd.DataFrame(crit["top_critical_hubs"])
        col_chart1, col_chart2 = st.columns(2)
        with col_chart1:
            fig_bar = px.bar(
                df_hubs.head(12),
                x="nom",
                y="fragility_index",
                color="is_articulation_point",
                title="Top 12 Plateformes Critiques (Indice de Fragilité Réel)",
                labels={"fragility_index": "Indice de fragilité", "nom": "Hub", "is_articulation_point": "Point d'articulation"},
            )
            st.plotly_chart(fig_bar, use_container_width=True)
        with col_chart2:
            fig_sc = px.scatter(
                df_hubs,
                x="betweenness",
                y="pagerank",
                size="fragility_index",
                color="pct_pairs_impacted",
                hover_name="nom",
                title="Betweenness Centrality vs PageRank (taille = Fragilité réelle)",
                labels={"betweenness": "Betweenness Centrality", "pagerank": "PageRank", "pct_pairs_impacted": "% paires impactées"},
            )
            st.plotly_chart(fig_sc, use_container_width=True)

        st.dataframe(
            df_hubs[["id", "nom", "ville", "degree", "betweenness", "pagerank", "is_articulation_point", "pct_pairs_broken", "pct_pairs_impacted", "avg_delay_increase_h", "fragility_index"]],
            hide_index=True,
            use_container_width=True,
        )

        st.markdown("#### Communautés Logistiques (Algorithme de Louvain)")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Cluster": c["community_id"],
                        "Nb sites": c["size"],
                        "Régions": ", ".join(c["regions"]),
                        "Villes clés": ", ".join(c["sample_cities"]),
                    }
                    for c in comms["communities"]
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )

    # ------------------------------------------------------------------
    # TAB 5 : MONGODB & CYPHER EXPLORER + BENCHMARKS
    # ------------------------------------------------------------------
    with tabs[4]:
        col_m, col_c = st.columns(2)
        with col_m:
            st.subheader("Requêtes MongoDB (M1–M10)")
            m_cat = get_mongo_queries_catalog()
            m_choice = st.selectbox("Choisir une requête MongoDB", [q["id"] for q in m_cat], format_func=lambda qid: f"{qid} — {next(q['title'] for q in m_cat if q['id'] == qid)}")
            meta_m = next(q for q in m_cat if q["id"] == m_choice)
            st.caption(f"**{meta_m['type']}** — {meta_m['description']}")
            rows_m = run_mongo_query(db, m_choice, limit=15)
            if m_choice == "M9" and rows_m:
                st.json(rows_m[0])
            else:
                st.dataframe(pd.json_normalize(rows_m), hide_index=True, use_container_width=True)

        with col_c:
            st.subheader("Requêtes Cypher Neo4j (C1–C12)")
            c_cat = get_cypher_queries_catalog()
            c_choice = st.selectbox("Choisir une requête Cypher", [q["id"] for q in c_cat], format_func=lambda qid: f"{qid} — {next(q['title'] for q in c_cat if q['id'] == qid)}")
            meta_c = next(q for q in c_cat if q["id"] == c_choice)
            st.caption(f"**{meta_c['category']}** — {meta_c['description']}")
            rows_c = run_cypher_query(neo4j_driver, c_choice)
            st.dataframe(pd.DataFrame(rows_c), hide_index=True, use_container_width=True)

        st.divider()
        st.subheader("Benchmarks Avant / Après Indexation (explain & PROFILE)")
        bench_path = REPORTS_DIR / "performance_benchmarks.json"
        if bench_path.exists():
            bench = json.loads(bench_path.read_text(encoding="utf-8"))
            b1, b2 = st.columns(2)
            with b1:
                st.markdown("**MongoDB — `explain('executionStats')`**")
                st.dataframe(pd.DataFrame(bench["mongodb_explain"]), hide_index=True, use_container_width=True)
            with b2:
                st.markdown("**Neo4j — `PROFILE` (dbHits)**")
                st.dataframe(pd.DataFrame(bench["neo4j_profile"]), hide_index=True, use_container_width=True)
        else:
            st.info("Exécutez `python -m src.benchmarks.run_benchmarks` pour générer les résultats de benchmark.")

    # ------------------------------------------------------------------
    # TAB 6 : BONUS ML DELAY PREDICTOR
    # ------------------------------------------------------------------
    with tabs[5]:
        st.subheader("Bonus ML — Prédiction des délais de livraison et du risque de retard SLA")
        m = ml_model.metrics
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Régression (Délai réel en heures)**")
            st.dataframe(pd.DataFrame(m["regression_comparison"]).T, use_container_width=True)
        with c2:
            st.markdown("**Classification (Risque de dépassement SLA)**")
            st.dataframe(pd.DataFrame(m["classification_comparison"]).T, use_container_width=True)

        fig_fi = px.bar(
            pd.DataFrame(m["top_feature_importances"]),
            x="importance",
            y="feature",
            orientation="h",
            title="Importance des variables prédictives du délai de livraison",
        )
        fig_fi.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig_fi, use_container_width=True)

        st.markdown("#### Simulateur de risque pour une nouvelle expédition")
        f1, f2, f3 = st.columns(3)
        with f1:
            dist = st.number_input("Distance estimée (km)", 20.0, 2500.0, 480.0)
            poids = st.number_input("Poids total (kg)", 10.0, 15000.0, 650.0)
            nb_lignes = st.number_input("Nombre de lignes produit", 1, 10, 3)
        with f2:
            mode = st.selectbox("Mode de transport", ["Routier", "Ferroviaire", "Maritime", "Aérien"])
            priorite = st.selectbox("Priorité commande", ["URGENTE", "HAUTE", "NORMALE"])
            delai_max = st.number_input("SLA délai max (h)", 6.0, 120.0, 24.0)
        with f3:
            occ = st.slider("Taux d'occupation entrepôt", 0.3, 0.99, 0.84)
            transit = st.slider("Temps transit entrepôt (h)", 1.0, 12.0, 4.5)
            cold = st.checkbox("Chaîne du froid requise", value=True)
            mois = st.slider("Mois d'expédition", 1, 12, 3)

        pred = ml_model.predict(
            {
                "distance_estimee_km": dist,
                "poids_total_kg": poids,
                "nb_lignes": nb_lignes,
                "delai_max_h": delai_max,
                "chaine_froid": int(cold),
                "taux_occupation_entrepot": occ,
                "temps_transit_entrepot_h": transit,
                "entrepot_non_actif": 0,
                "mois_commande": mois,
                "mode_transport": mode,
                "priorite": priorite,
            }
        )
        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Délai prédit", f"{pred['delai_predit_h']} h")
        p2.metric("Probabilité de retard", f"{pred['probabilite_retard_pct']}%")
        p3.metric("Niveau de risque SLA", pred["risque_sla"])
        p4.metric("Marge SLA", f"{pred['marge_sla_h']:+.1f} h")


if __name__ == "__main__":
    main()

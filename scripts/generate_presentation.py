"""Generate a polished 13-slide defense deck (docs/presentation_projet4.pptx)
populated directly from live reports (analytics_snapshot.json & performance_benchmarks.json).

Run:
    python -m scripts.generate_presentation
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from src.config import DOCS_DIR, REPORTS_DIR

NAVY = RGBColor(15, 23, 42)       # #0F172A
BLUE = RGBColor(37, 99, 235)      # #2563EB
TEAL = RGBColor(13, 148, 136)     # #0D9488
AMBER = RGBColor(217, 119, 6)     # #D97706
SLATE = RGBColor(71, 85, 105)     # #475569
LIGHT_BG = RGBColor(248, 250, 252)
WHITE = RGBColor(255, 255, 255)
ROW_ALT = RGBColor(241, 245, 249)


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_header(slide, title: str, subtitle: str = "", page_num: int = 0) -> None:
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.15))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(1.15), Inches(13.333), Inches(0.06))
    accent.fill.solid()
    accent.fill.fore_color.rgb = BLUE
    accent.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.18), Inches(11.5), Inches(0.55))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = WHITE

    if subtitle:
        tb2 = slide.shapes.add_textbox(Inches(0.55), Inches(0.72), Inches(11.5), Inches(0.35))
        p2 = tb2.text_frame.paragraphs[0]
        p2.text = subtitle
        p2.font.size = Pt(12)
        p2.font.color.rgb = RGBColor(148, 163, 184)

    if page_num > 0:
        ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.05), Inches(12.2), Inches(0.32))
        pf = ft.text_frame.paragraphs[0]
        pf.text = f"EMSI 4IIR — Projet 4 NoSQL : Optimisation d'une chaîne logistique (MongoDB + Neo4j)     |     Slide {page_num}"
        pf.font.size = Pt(9.5)
        pf.font.color.rgb = SLATE
        pf.alignment = PP_ALIGN.RIGHT


def _add_bullets(slide, left: float, top: float, width: float, height: float, items: list[tuple[str, str]], font_size: int = 14) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = p.add_run()
        r1.text = f"▪ {lead} : " if lead else "▪ "
        r1.font.bold = True
        r1.font.size = Pt(font_size)
        r1.font.color.rgb = NAVY
        r2 = p.add_run()
        r2.text = body
        r2.font.size = Pt(font_size)
        r2.font.color.rgb = SLATE


def _add_kpi_card(slide, left: float, top: float, width: float, height: float, label: str, value: str, accent: RGBColor = BLUE) -> None:
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    box.fill.solid()
    box.fill.fore_color.rgb = WHITE
    box.line.color.rgb = RGBColor(203, 213, 225)
    box.line.width = Pt(1)

    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.1))
    strip.fill.solid()
    strip.fill.fore_color.rgb = accent
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.15), Inches(top + 0.2), Inches(width - 0.3), Inches(height - 0.25))
    tf = tb.text_frame
    tf.word_wrap = True
    p_val = tf.paragraphs[0]
    p_val.text = value
    p_val.font.size = Pt(24)
    p_val.font.bold = True
    p_val.font.color.rgb = accent
    p_val.alignment = PP_ALIGN.CENTER

    p_lbl = tf.add_paragraph()
    p_lbl.text = label
    p_lbl.font.size = Pt(11.5)
    p_lbl.font.color.rgb = SLATE
    p_lbl.alignment = PP_ALIGN.CENTER


def _add_table(slide, left: float, top: float, width: float, height: float, headers: list[str], rows: list[list[str]], font_size: int = 11) -> None:
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    table = tbl_shape.table

    for c_idx, h in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        p = cell.text_frame.paragraphs[0]
        p.text = h
        p.font.bold = True
        p.font.size = Pt(font_size)
        p.font.color.rgb = WHITE

    for r_idx, row in enumerate(rows, start=1):
        bg = WHITE if r_idx % 2 == 1 else ROW_ALT
        for c_idx, val in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            p = cell.text_frame.paragraphs[0]
            p.text = str(val)
            p.font.size = Pt(font_size)
            p.font.color.rgb = NAVY


def build_presentation() -> Path:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    snap = json.loads((REPORTS_DIR / "analytics_snapshot.json").read_text(encoding="utf-8"))
    bench = json.loads((REPORTS_DIR / "performance_benchmarks.json").read_text(encoding="utf-8"))

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # --- SLIDE 1: Cover ---
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1, NAVY)
    band = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(5.7), Inches(13.333), Inches(0.08))
    band.fill.solid()
    band.fill.fore_color.rgb = BLUE
    band.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.9), Inches(1.4), Inches(11.5), Inches(2.5))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = "EMSI 4IIR  •  PROJET NoSQL : DOCUMENTS & GRAPHES"
    p0.font.size = Pt(14)
    p0.font.bold = True
    p0.font.color.rgb = RGBColor(96, 165, 250)

    p1 = tf.add_paragraph()
    p1.text = "Projet 4 — Optimisation d'une Chaîne Logistique"
    p1.space_before = Pt(14)
    p1.font.size = Pt(38)
    p1.font.bold = True
    p1.font.color.rgb = WHITE

    p2 = tf.add_paragraph()
    p2.text = "Architecture hybride MongoDB + Neo4j pour l'optimisation d'itinéraires multicritères,\nla simulation de ruptures et la détection des plateformes critiques"
    p2.space_before = Pt(16)
    p2.font.size = Pt(18)
    p2.font.color.rgb = RGBColor(203, 213, 225)

    tb_team = s1.shapes.add_textbox(Inches(0.9), Inches(6.0), Inches(11.5), Inches(1.1))
    pt = tb_team.text_frame.paragraphs[0]
    pt.text = "Réalisé par (Équipe de 3) :  [Membre 1]  •  [Membre 2]  •  [Membre 3]"
    pt.font.size = Pt(15)
    pt.font.bold = True
    pt.font.color.rgb = WHITE
    pt2 = tb_team.text_frame.add_paragraph()
    pt2.text = "Dépôt GitHub : github.com/Spoon007/logistique-CH   |   Année universitaire 2025-2026"
    pt2.font.size = Pt(12)
    pt2.font.color.rgb = RGBColor(148, 163, 184)

    # --- SLIDE 2: Problématique & Périmètre ---
    s2 = prs.slides.add_slide(blank)
    _set_bg(s2, LIGHT_BG)
    _add_header(s2, "1. Problématique & Contexte Métier", "Réseau logistique Euro-Méditerranéen & Maroc", 2)
    _add_bullets(
        s2, 0.6, 1.5, 12.1, 3.3,
        [
            ("Problématique centrale", "Comment optimiser les itinéraires multicritères (coût, délai, fiabilité, CO₂) et repérer les points de fragilité d'un réseau logistique ?"),
            ("Réseau modélisé", "Ports & hubs majeurs marocains (Tanger Med, Casablanca Port/Zenata/Nouaceur, Agadir, Nador, Laâyoune, Dakhla) reliés aux gateways internationaux (Algésiras, Marseille, Rotterdam, Valence, Gênes, Dakar)."),
            ("Double défi technique", "Gérer des documents métier riches et hétérogènes (commandes, stocks multi-lots, SLA fournisseurs/clients) tout en exécutant des parcours multi-sauts, simulations de pannes et analyses de centralité."),
            ("Réponse architecturale", "Persistance polyglotte : MongoDB (système d'enregistrement documentaire) synchronisé de façon idempotente vers Neo4j (moteur graphe), exposés via Python + FastAPI + Streamlit."),
        ],
        font_size=14,
    )
    _add_kpi_card(s2, 0.6, 5.15, 2.8, 1.5, "Documents MongoDB", f"{snap['mongodb_total_docs']:,}", BLUE)
    _add_kpi_card(s2, 3.7, 5.15, 2.8, 1.5, "Nœuds Neo4j (6 labels)", f"{snap['neo4j_summary']['total_nodes']:,}", TEAL)
    _add_kpi_card(s2, 6.8, 5.15, 2.8, 1.5, "Relations Neo4j (7 types)", f"{snap['neo4j_summary']['total_relationships']:,}", AMBER)
    _add_kpi_card(s2, 9.9, 5.15, 2.8, 1.5, "Requêtes documentées", "10 Mongo + 12 Cypher", NAVY)

    # --- SLIDE 3: Justification des choix de modèles ---
    s3 = prs.slides.add_slide(blank)
    _set_bg(s3, LIGHT_BG)
    _add_header(s3, "2. Justification des Modèles : Relationnel vs MongoDB vs Neo4j", "Choix argumenté pour chaque besoin métier", 3)
    _add_table(
        s3, 0.5, 1.45, 12.3, 5.2,
        ["Besoin métier", "Limites du Relationnel (SQL)", "MongoDB (Documents)", "Neo4j (Graphe)", "Base retenue"],
        [
            ["Commandes + lignes + historique SLA", "Jointures multiples (4 tables), rigidité schéma", "Imbrication naturelle, lecture atomique", "Non conçu pour payloads riches", "MongoDB"],
            ["Fiches fournisseurs & équipements variables", "Colonnes NULL ou tables EAV complexes", "Attributs optionnels (chaîne froid, incoterm)", "Propriétés limitées", "MongoDB"],
            ["Agrégations CA, stocks, pénalités SLA", "GROUP BY + JOIN coûteux à grande échelle", "Pipelines $unwind, $lookup, $facet rapides", "Moins adapté aux KPIs tabulaires", "MongoDB"],
            ["Itinéraires multicritères (1..5 sauts)", "CTE récursives lentes, explosion combinatoire", "$graphLookup sans pondération native", "Traversée O(1) index-free adjacency", "Neo4j"],
            ["Simulation rupture & hubs critiques", "Re-calcul global très complexe en SQL", "Ne modélise pas nativement la topologie", "Exclusion nœuds, Betweenness, PageRank", "Neo4j"],
            ["Traçabilité Fournisseur→Client & ruptures", "5+ jointures coûteuses", "Multiples $lookup séquentiels", "Motifs multi-sauts naturels en Cypher", "Neo4j"],
        ],
        font_size=11,
    )

    # --- SLIDE 4: Modélisation MongoDB ---
    s4 = prs.slides.add_slide(blank)
    _set_bg(s4, LIGHT_BG)
    _add_header(s4, "3. Modélisation MongoDB ($jsonSchema, Imbrication vs Référence)", "5 collections validées en mode strict + 13 index (6 uniques, 7 composés)", 4)
    _add_table(
        s4, 0.5, 1.45, 12.3, 4.1,
        ["Collection", "Volume", "Documents imbriqués (justifiés)", "Références (justifiées)", "Index clés"],
        [
            ["fournisseurs", f"{snap['mongodb_counts']['fournisseurs']}", "contact, sla, coordonnees, conformite_chaine_froid (1:1)", "—", "ux_fournisseur_id, ix_frn_pays_statut_fiabilite"],
            ["entrepots", f"{snap['mongodb_counts']['entrepots']}", "coordonnees, equipements (accès 1:1 atomique)", "—", "ux_entrepot_id, ix_ent_type_region_statut"],
            ["clients", f"{snap['mongodb_counts']['clients']}", "adresse, contraintes_sla, coordonnees (1:1)", "entrepot_rattache_id (N:1)", "ux_client_id, ix_cli_tier_region"],
            ["stocks", f"{snap['mongodb_counts']['stocks']}", "produit (snapshot), lots[] (borné 1..3 lots)", "entrepot_id, fournisseur_id (MÀJ indépendantes)", "ux_stock_id, ux_stock_entrepot_produit, ix_stock_statut_cat_qty"],
            ["commandes", f"{snap['mongodb_counts']['commandes']}", "lignes_commande[], contraintes_livraison, historique_statuts[]", "client_id, entrepot_origine_id, fournisseur_principal_id", "ux_commande_id, ix_cmd_statut_priorite_date, ix_cmd_client_retard"],
        ],
        font_size=10.5,
    )
    _add_bullets(
        s4, 0.6, 5.7, 12.0, 1.2,
        [
            ("Validation stricte", "Toutes les collections appliquent $jsonSchema (regex IDs métier, enums de statuts, bornes numériques >= 0) — vérifié par tests automatisés."),
        ],
        font_size=12.5,
    )

    # --- SLIDE 5: Modélisation Neo4j & Synchronisation ---
    s5 = prs.slides.add_slide(blank)
    _set_bg(s5, LIGHT_BG)
    _add_header(s5, "4. Modélisation Neo4j & Synchronisation Idempotente", "6 catégories de nœuds, 7 types de relations, script rejouable via MERGE", 5)
    n_lbl = snap["neo4j_summary"]["nodes_by_label"]
    r_typ = snap["neo4j_summary"]["relationships_by_type"]
    _add_table(
        s5, 0.5, 1.45, 5.8, 3.6,
        ["Label de Nœud", "Volume", "Contrainte UNIQUE"],
        [[k, str(v), f"ux_{k.lower()}_id"] for k, v in n_lbl.items()],
        font_size=11,
    )
    _add_table(
        s5, 6.6, 1.45, 6.2, 4.1,
        ["Type de Relation", "Volume", "Rôle métier"],
        [
            ["ROUTE_VERS", str(r_typ.get("ROUTE_VERS", 0)), "Corridor multimodal (coût, délai, fiabilité, CO₂)"],
            ["CONTIENT", str(r_typ.get("CONTIENT", 0)), "Lignes produits par commande"],
            ["PASSE_COMMANDE", str(r_typ.get("PASSE_COMMANDE", 0)), "Lien Client → Commande"],
            ["EXPEDIEE_DE", str(r_typ.get("EXPEDIEE_DE", 0)), "Origine d'expédition Commande → Entrepôt"],
            ["STOCKE", str(r_typ.get("STOCKE", 0)), "Inventaire Entrepôt → Produit (statut, seuil)"],
            ["FOURNIT_PRODUIT", str(r_typ.get("FOURNIT_PRODUIT", 0)), "Catalogue Fournisseur → Produit"],
            ["APPROVISIONNE", str(r_typ.get("APPROVISIONNE", 0)), "Flux d'approvisionnement Fournisseur → Entrepôt"],
        ],
        font_size=10.5,
    )
    _add_bullets(
        s5, 0.5, 5.4, 12.2, 1.5,
        [
            ("Synchronisation MongoDB → Neo4j", "Script Python par lots (UNWIND $batch + MERGE) garantissant zéro doublon lors des rejeux successifs."),
            ("Preuve d'idempotence", f"Passe 1 = Passe 2 = exactement {snap['neo4j_summary']['total_nodes']} nœuds et {snap['neo4j_summary']['total_relationships']} relations (test automatisé pytest)."),
        ],
        font_size=13,
    )

    # --- SLIDE 6: Requêtes avancées MongoDB & Cypher ---
    s6 = prs.slides.add_slide(blank)
    _set_bg(s6, LIGHT_BG)
    _add_header(s6, "5. Requêtes Avancées MongoDB (M1–M10) & Cypher (C1–C12)", "Exploitation complète des pipelines d'agrégation et des parcours multi-sauts", 6)
    _add_bullets(
        s6, 0.55, 1.45, 5.9, 5.3,
        [
            ("M1–M5 (Filtres composés)", "Commandes chaîne du froid, stocks critiques, fournisseurs à risque, clients PLATINUM, plateformes saturées."),
            ("M6 ($group)", "Coût moyen, délai moyen et taux de retard par mode de transport et priorité."),
            ("M7 ($lookup + $group)", "Jointure commandes↔clients pour calculer l'exposition financière aux pénalités SLA."),
            ("M8 ($unwind + $group)", "Dépliage de lignes_commande[] : CA, tonnage et taux de retard par catégorie produit."),
            ("M9 ($facet + $lookup)", "Dashboard stocks multi-axes en un seul pipeline (par statut, par catégorie, top entrepôts exposés)."),
            ("M10 ($lookup + $group)", "Audit des fournisseurs générateurs de ruptures de stock."),
        ],
        font_size=12,
    )
    _add_bullets(
        s6, 6.75, 1.45, 6.0, 5.3,
        [
            ("C1 (Longueur variable *1..4)", "Itinéraires multicritères optimaux (coût, délai, fiabilité, score composite) sans cycle."),
            ("C2 (Simulation rupture)", "Exclusion d'une plateforme (PLT-006) et calcul des meilleurs chemins de contournement."),
            ("C3–C4 (Cascade & Hubs)", "Classement de connectivité multimodale + impact en cascade sur entrepôts, clients et CA."),
            ("C5–C6 (Traçabilité)", "Clients à faible redondance d'accès & chaîne complète Fournisseur→Entrepôt→Commande→Client."),
            ("C7–C8 (Ruptures & Transfert)", "Propagation des ruptures vers commandes actives + recommandation d'entrepôt voisin pour rééquilibrage."),
            ("C9–C12 (Réseau & Congestion)", "Comparaison multimodale, risque single-sourcing, goulots portuaires & corridors congestionnés."),
        ],
        font_size=12,
    )

    # --- SLIDE 7: Algorithmes 1 — Optimisation d'itinéraires multicritères ---
    s7 = prs.slides.add_slide(blank)
    _set_bg(s7, LIGHT_BG)
    _add_header(s7, "6. Algorithmes de Routage : Dijkstra vs A* vs Yen K-Shortest", "Cas d'étude : Tanger Med (PLT-001) → Agadir Souss (PLT-021)", 7)
    rd = snap["route_demo_tanger_agadir"]
    rows_r = [
        [
            "Dijkstra (Composite)",
            " → ".join(rd["dijkstra"]["steps_readable"]),
            ", ".join(rd["dijkstra"]["modes"]),
            f"{rd['dijkstra']['cout_total_mad']:,.0f}",
            f"{rd['dijkstra']['delai_total_h']}",
            f"{rd['dijkstra']['co2_total_kg']}",
            f"{rd['dijkstra']['execution_ms']} ms",
        ],
        [
            "A* (Haversine)",
            " → ".join(rd["astar"]["steps_readable"]),
            ", ".join(rd["astar"]["modes"]),
            f"{rd['astar']['cout_total_mad']:,.0f}",
            f"{rd['astar']['delai_total_h']}",
            f"{rd['astar']['co2_total_kg']}",
            f"{rd['astar']['execution_ms']} ms",
        ],
    ]
    for crit_k, lbl in [("cost", "Optimum pur Coût"), ("delay", "Optimum pur Délai"), ("co2", "Optimum pur CO₂")]:
        p = rd["single_objective_benchmarks"].get(crit_k)
        if p:
            rows_r.append([
                lbl,
                " → ".join(p["steps_readable"]),
                ", ".join(p["modes"]),
                f"{p['cout_total_mad']:,.0f}",
                f"{p['delai_total_h']}",
                f"{p['co2_total_kg']}",
                "—",
            ])
    _add_table(s7, 0.45, 1.45, 12.4, 3.6, ["Approche", "Itinéraire", "Modes", "Coût (MAD)", "Délai (h)", "CO₂ (kg)", "Temps"], rows_r, font_size=10)
    _add_bullets(
        s7, 0.55, 5.25, 12.2, 1.6,
        [
            ("Optimum garanti", f"A* avec heuristique géographique Haversine admissible retrouve exactement le même optimum que Dijkstra (match={rd['astar']['matches_dijkstra_optimum']})."),
            ("Compromis Pareto", "Le critère pur Délai privilégie l'Aérien (rapide mais coûteux et carboné), le critère Coût/CO₂ privilégie Maritime/Ferroviaire, tandis que le score composite équilibre coût, délai et fiabilité."),
            ("Résilience (Yen K-Shortest)", f"Génère {rd['yen_k_shortest']['k']} alternatives distinctes en {rd['yen_k_shortest']['execution_ms']} ms pour bascule immédiate en cas d'incident."),
        ],
        font_size=12,
    )

    # --- SLIDE 8: Algorithmes 2 — Plateformes critiques & Fragilité ---
    s8 = prs.slides.add_slide(blank)
    _set_bg(s8, LIGHT_BG)
    _add_header(s8, "7. Points de Fragilité : Betweenness vs PageRank vs Impact Réel", "Comparaison critique de 3 méthodes de détection des hubs critiques", 8)
    ch = snap["critical_hubs"]
    top_h = ch["top_critical_hubs"][:8]
    _add_table(
        s8, 0.45, 1.4, 12.4, 3.85,
        ["Hub", "Ville", "Degré", "Betweenness", "PageRank", "SPOF ?", "% Paires impactées", "+Délai (h)", "Fragilité"],
        [
            [
                h["id"], h["ville"], str(h["degree"]), f"{h['betweenness']:.4f}", f"{h['pagerank']:.4f}",
                "OUI" if h["is_articulation_point"] else "Non", f"{h['pct_pairs_impacted']}%",
                f"+{h['avg_delay_increase_h']}", f"{h['fragility_index']}",
            ]
            for h in top_h
        ],
        font_size=10.5,
    )
    corr = ch["correlations"]
    _add_bullets(
        s8, 0.55, 5.4, 12.2, 1.5,
        [
            ("Analyse comparative (Spearman)", f"Corrélation Betweenness ↔ Fragilité réelle = {corr['betweenness_vs_fragility_spearman']} vs PageRank ↔ Fragilité réelle = {corr['pagerank_vs_fragility_spearman']}."),
            ("Enseignement clé", f"Betweenness capture mieux les goulets de transit que PageRank ; l'analyse des points d'articulation ({len(ch['articulation_points'])} détectés) et Louvain ({snap['communities']['num_communities']} clusters, modularité={snap['communities']['modularity']}) révèlent les corridors régionaux sans redondance."),
        ],
        font_size=12,
    )

    # --- SLIDE 9: Simulation de Rupture ---
    s9 = prs.slides.add_slide(blank)
    _set_bg(s9, LIGHT_BG)
    _add_header(s9, "8. Simulation de Rupture : Panne de Casablanca Port (PLT-004)", "Évaluation quantitative de la résilience et recalcul automatique", 9)
    sd = snap["disruption_demo_casa_port"]["summary"]
    _add_kpi_card(s9, 0.5, 1.45, 2.35, 1.35, "Score Résilience", f"{sd['score_resilience_pct']}/100", TEAL)
    _add_kpi_card(s9, 3.0, 1.45, 2.35, 1.35, "Corridors Reroutés", f"{sd['corridors_reroutes']}/{sd['corridors_evalues']}", AMBER)
    _add_kpi_card(s9, 5.5, 1.45, 2.35, 1.35, "Corridors Rompus", str(sd["corridors_rompus"]), RGBColor(220, 38, 38))
    _add_kpi_card(s9, 8.0, 1.45, 2.35, 1.35, "Surcoût Moyen", f"+{sd['surcout_moyen_mad']:,.0f} MAD", BLUE)
    _add_kpi_card(s9, 10.5, 1.45, 2.35, 1.35, "CA Exposé", f"{sd['ca_expose_mad']/1e6:.1f} M MAD", NAVY)

    imp_rows = []
    for imp in snap["disruption_demo_casa_port"]["corridor_impacts"][:7]:
        imp_rows.append([
            f"{imp['origin_ville']} → {imp['target_ville']}",
            imp["status"],
            f"{imp['before']['cout_total_mad']:,.0f}",
            f"{imp['after']['cout_total_mad']:,.0f}" if imp["after"] else "ROMPU",
            f"{imp['delta_cost_mad']:+.0f}" if imp["delta_cost_mad"] is not None else "—",
            f"{imp['delta_delay_h']:+.1f} h" if imp["delta_delay_h"] is not None else "—",
        ])
    _add_table(s9, 0.5, 3.05, 12.3, 3.7, ["Corridor stratégique", "Statut", "Coût Avant (MAD)", "Coût Après (MAD)", "Δ Coût", "Δ Délai"], imp_rows, font_size=11)

    # --- SLIDE 10: Benchmarks Performance ---
    s10 = prs.slides.add_slide(blank)
    _set_bg(s10, LIGHT_BG)
    _add_header(s10, "9. Benchmarks de Performance : Avant vs Après Indexation", "Mesures réelles MongoDB explain('executionStats') et Neo4j PROFILE", 10)
    m_rows = [
        [r["query"].split(":")[0], r["collection"], r["before_stage"], r["after_stage"], str(r["before_docs_examined"]), str(r["after_docs_examined"]), f"-{r['docs_reduction_pct']}%"]
        for r in bench["mongodb_explain"]
    ]
    _add_table(s10, 0.45, 1.4, 12.4, 2.45, ["Test MongoDB", "Collection", "Avant", "Après", "Docs Avant", "Docs Après", "Gain"], m_rows, font_size=10)

    n_rows = [
        [r["query"].split(":")[0], r["before_operator"], r["after_operator"], str(r["before_db_hits"]), str(r["after_db_hits"]), f"-{r['db_hits_reduction_pct']}%"]
        for r in bench["neo4j_profile"]
    ]
    _add_table(s10, 0.45, 4.1, 12.4, 2.55, ["Test Neo4j PROFILE", "Opérateur Avant", "Opérateur Après", "dbHits Avant", "dbHits Après", "Gain dbHits"], n_rows, font_size=10)

    # --- SLIDE 11: Architecture Applicative & Bonus (API REST, Dashboard, ML) ---
    s11 = prs.slides.add_slide(blank)
    _set_bg(s11, LIGHT_BG)
    _add_header(s11, "10. Application Python, Dashboard Interactif & Bonus ML / API REST", "Intégration complète MongoDB + Neo4j + FastAPI + Streamlit + scikit-learn", 11)
    ml = snap["ml_metrics"]
    rf_reg = ml["regression_comparison"]["RandomForestRegressor"]
    gb_reg = ml["regression_comparison"]["GradientBoostingRegressor"]
    rf_clf = ml["classification_comparison"]["RandomForestClassifier"]
    gb_clf = ml["classification_comparison"]["GradientBoostingClassifier"]

    _add_bullets(
        s11, 0.55, 1.45, 6.1, 5.2,
        [
            ("API REST (FastAPI — Bonus)", "10 endpoints OpenAPI (/health, requêtes M1–M10, C1–C12, routage multicritère, simulation de rupture, hubs critiques, prédiction ML)."),
            ("Dashboard Streamlit + Plotly Geo", "6 onglets interactifs : KPIs hybrides, carte géographique Euro-Maroc, sliders de poids multicritères, simulateur de panne en direct, benchmarks & simulateur ML."),
            ("Reproductibilité & Tests", "docker-compose.yml + bootstrap 1 commande + suite pytest (12 tests vérifiant $jsonSchema, volumes, idempotence MERGE, requêtes, algorithmes, API)."),
        ],
        font_size=12.5,
    )
    _add_table(
        s11, 6.85, 1.5, 5.95, 2.7,
        ["Modèle ML (Bonus)", "MAE / Acc", "RMSE / F1", "R² / AUC"],
        [
            ["RandomForest (Délai h)", f"{rf_reg['mae_h']} h", f"{rf_reg['rmse_h']} h", f"R² = {rf_reg['r2']}"],
            ["GradBoost (Délai h)", f"{gb_reg['mae_h']} h", f"{gb_reg['rmse_h']} h", f"R² = {gb_reg['r2']}"],
            ["RandomForest (Retard)", f"{rf_clf['accuracy']:.3f}", f"{rf_clf['f1_score']:.3f}", f"AUC = {rf_clf['roc_auc']}"],
            ["GradBoost (Retard)", f"{gb_clf['accuracy']:.3f}", f"{gb_clf['f1_score']:.3f}", f"AUC = {gb_clf['roc_auc']}"],
        ],
        font_size=10.5,
    )
    top_feats = ", ".join(f"{f['feature']} ({f['importance']:.2f})" for f in ml["top_feature_importances"][:4])
    _add_bullets(
        s11, 6.85, 4.45, 5.95, 2.0,
        [
            ("Variables déterminantes", top_feats),
            ("Usage opérationnel", "Alerte proactive avant expédition lorsqu'une commande dépasse 65% de risque de retard SLA."),
        ],
        font_size=12,
    )

    # --- SLIDE 12: Évaluation, Validation & Limites ---
    s12 = prs.slides.add_slide(blank)
    _set_bg(s12, LIGHT_BG)
    _add_header(s12, "11. Évaluation, Validation des Résultats & Analyse des Limites", "Regard critique et pistes d'amélioration industrielle", 12)
    _add_bullets(
        s12, 0.6, 1.45, 12.0, 5.3,
        [
            ("Validation rigoureuse", "12 tests automatisés pytest réussis à 100% : rejet des documents invalides par $jsonSchema, unicité métier, idempotence de la synchro MERGE, cohérence Dijkstra == A*, métriques ML validées en hold-out (22%)."),
            ("Limite 1 — Données synthétiques", "Les coûts, délais et incidents sont générés de façon déterministe (seed=42) ; en production, il faudrait ingérer des flux temps réel (GPS/IoT, API météo, données portuaires AIS)."),
            ("Limite 2 — Synchronisation batch", "Le script MongoDB → Neo4j est idempotent en mode batch ; une architecture temps réel utiliserait MongoDB Change Streams + Kafka Connect pour une latence < 1s."),
            ("Limite 3 — Capacités dynamiques", "Le routage multicritère optimise chaque expédition indépendamment ; un problème de flot multi-commodités (Linear Programming) serait nécessaire pour éviter la congestion simultanée."),
            ("Perspectives", "Intégration de Neo4j GDS natif en cluster, prévision de demande par séries temporelles et rééquilibrage automatique des stocks par apprentissage par renforcement."),
        ],
        font_size=13.5,
    )

    # --- SLIDE 13: Conclusion & Merci ---
    s13 = prs.slides.add_slide(blank)
    _set_bg(s13, NAVY)
    tb_end = s13.shapes.add_textbox(Inches(1.0), Inches(2.2), Inches(11.3), Inches(3.2))
    tf_e = tb_end.text_frame
    tf_e.word_wrap = True
    pe1 = tf_e.paragraphs[0]
    pe1.text = "Merci pour votre attention !"
    pe1.font.size = Pt(40)
    pe1.font.bold = True
    pe1.font.color.rgb = WHITE
    pe1.alignment = PP_ALIGN.CENTER

    pe2 = tf_e.add_paragraph()
    pe2.text = "Place à la démonstration interactive (Dashboard Streamlit + API FastAPI + Neo4j)"
    pe2.space_before = Pt(18)
    pe2.font.size = Pt(18)
    pe2.font.color.rgb = RGBColor(96, 165, 250)
    pe2.alignment = PP_ALIGN.CENTER

    pe3 = tf_e.add_paragraph()
    pe3.text = "\n[Membre 1]  •  [Membre 2]  •  [Membre 3]\ngithub.com/Spoon007/logistique-CH"
    pe3.space_before = Pt(24)
    pe3.font.size = Pt(14)
    pe3.font.color.rgb = RGBColor(203, 213, 225)
    pe3.alignment = PP_ALIGN.CENTER

    out_path = DOCS_DIR / "presentation_projet4.pptx"
    prs.save(str(out_path))
    print(f"Presentation generated successfully: {out_path}")
    return out_path


if __name__ == "__main__":
    build_presentation()

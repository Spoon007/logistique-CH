"""Deterministic synthetic dataset generator for Projet 4: Optimisation d'une chaîne logistique.

Generates realistic Moroccan + Euro-Mediterranean supply chain datasets exported in BOTH JSON and CSV:
  - fournisseurs (60 docs)
  - entrepots (100 docs: 45 warehouses + 55 transit platforms/ports/hubs)
  - clients (180 docs)
  - stocks (500 docs covering 120 unique products with embedded lots & product metadata)
  - commandes (800 docs with embedded order lines, delivery constraints, status history)
  - routes (~1,200+ directed multi-modal logistics routes for Neo4j)

Total MongoDB documents: 1,640 (>= 1,000 required).
Total Neo4j graph: ~1,260 nodes (>= 500 required) and ~5,000+ relationships (>= 1,500 required).
"""

from __future__ import annotations

import csv
import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from src.config import DATA_DIR

SEED = 42

# Moroccan cities & international logistics gateways (name, region, country, lat, lon, tier)
MOROCCAN_HUBS = [
    ("Tanger Med", "Tanger-Tétouan-Al Hoceïma", "Maroc", 35.8811, -5.5050, "PORT_MAJEUR"),
    ("Tanger Ville", "Tanger-Tétouan-Al Hoceïma", "Maroc", 35.7595, -5.8340, "HUB_REGIONAL"),
    ("Tétouan", "Tanger-Tétouan-Al Hoceïma", "Maroc", 35.5889, -5.3626, "REGIONAL"),
    ("Casablanca Port", "Casablanca-Settat", "Maroc", 33.6069, -7.6114, "PORT_MAJEUR"),
    ("Casablanca Nouaceur", "Casablanca-Settat", "Maroc", 33.3675, -7.5899, "HUB_AERIEN"),
    ("Casablanca Zenata", "Casablanca-Settat", "Maroc", 33.6350, -7.4750, "HUB_CENTRAL"),
    ("Mohammédia", "Casablanca-Settat", "Maroc", 33.6866, -7.3829, "HUB_REGIONAL"),
    ("El Jadida Jorf Lasfar", "Casablanca-Settat", "Maroc", 33.1167, -8.6333, "PORT_REGIONAL"),
    ("Settat", "Casablanca-Settat", "Maroc", 33.0010, -7.6166, "REGIONAL"),
    ("Rabat Salé", "Rabat-Salé-Kénitra", "Maroc", 34.0209, -6.8416, "HUB_REGIONAL"),
    ("Kénitra Atlantic FZ", "Rabat-Salé-Kénitra", "Maroc", 34.2610, -6.5802, "HUB_INDUSTRIEL"),
    ("Marrakech Sidi Ghanem", "Marrakech-Safi", "Maroc", 31.6697, -8.0347, "HUB_REGIONAL"),
    ("Safi Port", "Marrakech-Safi", "Maroc", 32.2994, -9.2372, "PORT_REGIONAL"),
    ("Essaouira", "Marrakech-Safi", "Maroc", 31.5085, -9.7595, "PERIPHERIQUE"),
    ("Fès Saïss", "Fès-Meknès", "Maroc", 34.0331, -5.0003, "HUB_REGIONAL"),
    ("Meknès Agropolis", "Fès-Meknès", "Maroc", 33.8935, -5.5473, "HUB_REGIONAL"),
    ("Taza", "Fès-Meknès", "Maroc", 34.2133, -4.0103, "CORRIDOR"),
    ("Oujda Technopole", "Oriental", "Maroc", 34.6814, -1.9086, "HUB_REGIONAL"),
    ("Nador West Med", "Oriental", "Maroc", 35.1681, -2.9335, "PORT_REGIONAL"),
    ("Berkane", "Oriental", "Maroc", 34.9200, -2.3200, "PERIPHERIQUE"),
    ("Agadir Souss", "Souss-Massa", "Maroc", 30.4278, -9.5981, "PORT_REGIONAL"),
    ("Tiznit", "Souss-Massa", "Maroc", 29.6974, -9.7316, "PERIPHERIQUE"),
    ("Béni Mellal", "Béni Mellal-Khénifra", "Maroc", 32.3373, -6.3498, "HUB_REGIONAL"),
    ("Khouribga", "Béni Mellal-Khénifra", "Maroc", 32.8811, -6.9063, "REGIONAL"),
    ("Errachidia", "Drâa-Tafilalet", "Maroc", 31.9314, -4.4266, "PERIPHERIQUE"),
    ("Ouarzazate", "Drâa-Tafilalet", "Maroc", 30.9189, -6.8936, "PERIPHERIQUE"),
    ("Guelmim", "Guelmim-Oued Noun", "Maroc", 28.9870, -10.0574, "CORRIDOR"),
    ("Laâyoune Port", "Laâyoune-Sakia El Hamra", "Maroc", 27.1536, -13.2033, "PORT_REGIONAL"),
    ("Dakhla Atlantique", "Dakhla-Oued Ed-Dahab", "Maroc", 23.6848, -15.9570, "PERIPHERIQUE"),
]

INTERNATIONAL_HUBS = [
    ("Algésiras Port", "Andalousie", "Espagne", 36.1408, -5.4562, "PORT_INTERNATIONAL"),
    ("Valence Port", "Communauté valencienne", "Espagne", 39.4460, -0.3220, "PORT_INTERNATIONAL"),
    ("Marseille Fos", "Provence-Alpes-Côte d'Azur", "France", 43.3026, 5.3691, "PORT_INTERNATIONAL"),
    ("Rotterdam Europort", "Hollande-Méridionale", "Pays-Bas", 51.9244, 4.4777, "PORT_INTERNATIONAL"),
    ("Gênes Port", "Ligurie", "Italie", 44.4056, 8.9463, "PORT_INTERNATIONAL"),
    ("Dakar Port", "Dakar", "Sénégal", 14.6928, -17.4467, "PORT_INTERNATIONAL"),
]

PRODUCT_CATEGORIES = {
    "Agroalimentaire": {
        "cold_chain": True,
        "hazardous": False,
        "price_range": (25, 220),
        "weight_range": (5.0, 40.0),
        "prefixes": ["Huile d'olive", "Agrumes export", "Conserves poissons", "Produits laitiers", "Tomates cerises", "Farine blé dur", "Dattes Majhoul", "Thé vert premium"],
    },
    "Automobile": {
        "cold_chain": False,
        "hazardous": False,
        "price_range": (350, 4800),
        "weight_range": (8.0, 95.0),
        "prefixes": ["Faisceau câblage", "Disque frein", "Alternateur", "Siège assemblé", "Optique LED", "Calculateur ECU", "Batterie AGM", "Kit embrayage"],
    },
    "Pharmaceutique": {
        "cold_chain": True,
        "hazardous": False,
        "price_range": (180, 2900),
        "weight_range": (1.0, 15.0),
        "prefixes": ["Lot vaccins", "Antibiotiques", "Insuline réfrigérée", "Réactifs labo", "Sérum stérile", "Matériel chirurgical", "Analgésiques", "Dispositifs diagnostic"],
    },
    "Électronique": {
        "cold_chain": False,
        "hazardous": False,
        "price_range": (450, 7500),
        "weight_range": (1.5, 25.0),
        "prefixes": ["Serveur rack", "Capteur IoT", "Module photovoltaïque", "Onduleur industriel", "Switch réseau", "Écran tactile", "Automate PLC", "Carte contrôleur"],
    },
    "Textile": {
        "cold_chain": False,
        "hazardous": False,
        "price_range": (60, 420),
        "weight_range": (3.0, 28.0),
        "prefixes": ["Rouleau denim", "Lots prêt-à-porter", "Tissu technique", "Fil coton bio", "Vêtements travail", "Cuir traité", "Accessoires mode", "Linge hôtelier"],
    },
    "Matériaux BTP": {
        "cold_chain": False,
        "hazardous": True,
        "price_range": (90, 1400),
        "weight_range": (25.0, 180.0),
        "prefixes": ["Ciment CPJ45", "Acier rond béton", "Résine époxy", "Panneau isolant", "Céramique grès", "Peinture industrielle", "Tube PVC pression", "Adjuvant béton"],
    },
}

CERTIFICATIONS = ["ISO 9001", "ISO 14001", "ISO 28000", "OEA Douane", "HACCP", "GDP Pharma", "IATF 16949"]
CLIENT_SECTORS = ["Grande Distribution", "Industrie Automobile", "Santé & Pharma", "Export Agro", "E-Commerce", "BTP & Énergie"]
CLIENT_TIERS = ["PLATINUM", "GOLD", "STANDARD"]
ORDER_STATUSES = ["LIVREE", "EN_TRANSIT", "EN_PREPARATION", "RETARDEE", "PLANIFIEE"]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)


def jitter(val: float, spread: float, rng: random.Random) -> float:
    return round(val + rng.uniform(-spread, spread), 4)


def generate_all(output_dir: Path = DATA_DIR) -> dict[str, Any]:
    """Generate all collections + graph routes and write JSON and CSV files."""
    rng = random.Random(SEED)
    output_dir.mkdir(parents=True, exist_ok=True)
    base_date = datetime(2026, 1, 15, 8, 0, 0)

    # ------------------------------------------------------------------
    # 1. PRODUITS (120 distinct SKUs — embedded in stocks/commandes & nodes in Neo4j)
    # ------------------------------------------------------------------
    produits: list[dict[str, Any]] = []
    sku_idx = 1
    for cat, cfg in PRODUCT_CATEGORIES.items():
        for i in range(20):
            prefix = cfg["prefixes"][i % len(cfg["prefixes"])]
            variant = ["Pro", "Standard", "Export", "Industriel", "Eco"][i // len(cfg["prefixes"]) % 5]
            produits.append(
                {
                    "produit_id": f"PROD-{sku_idx:03d}",
                    "sku": f"SKU-{cat[:3].upper()}-{sku_idx:03d}",
                    "nom": f"{prefix} {variant} #{i + 1}",
                    "categorie": cat,
                    "prix_unitaire_mad": round(rng.uniform(*cfg["price_range"]), 2),
                    "poids_kg": round(rng.uniform(*cfg["weight_range"]), 2),
                    "chaine_froid": cfg["cold_chain"] and (rng.random() < 0.75),
                    "matiere_dangereuse": cfg["hazardous"] and (rng.random() < 0.35),
                }
            )
            sku_idx += 1

    # ------------------------------------------------------------------
    # 2. ENTREPOTS & PLATEFORMES (100 facilities: 55 Plateformes + 45 Entrepots)
    # ------------------------------------------------------------------
    entrepots: list[dict[str, Any]] = []
    # First 35 canonical hubs from MOROCCAN_HUBS + INTERNATIONAL_HUBS as Plateformes
    all_cities = MOROCCAN_HUBS + INTERNATIONAL_HUBS
    plat_counter = 1
    for city, region, country, lat, lon, tier in all_cities:
        is_port = "PORT" in tier
        is_air = "AERIEN" in tier
        entrepots.append(
            {
                "entrepot_id": f"PLT-{plat_counter:03d}",
                "nom": f"Plateforme {city}",
                "type_site": "PLATEFORME",
                "sous_type": tier,
                "ville": city,
                "region": region,
                "pays": country,
                "coordonnees": {"lat": lat, "lon": lon},
                "capacite_tonnes": rng.randint(4000, 18000) if is_port or tier == "HUB_CENTRAL" else rng.randint(1500, 6000),
                "taux_occupation": round(rng.uniform(0.45, 0.92), 2),
                "cout_traitement_mad_t": round(rng.uniform(45, 140), 2),
                "temps_transit_h": round(rng.uniform(2.0, 10.0), 1),
                "equipements": {
                    "chambre_froide": is_port or rng.random() < 0.65,
                    "dedouanement": is_port or is_air or country != "Maroc",
                    "quais_chargement": rng.randint(10, 45),
                    "acces_ferroviaire": city in {"Tanger Med", "Casablanca Port", "Casablanca Zenata", "Kénitra Atlantic FZ", "Rabat Salé", "Fès Saïss", "Meknès Agropolis", "Marrakech Sidi Ghanem", "Oujda Technopole", "Nador West Med", "El Jadida Jorf Lasfar"},
                },
                "statut": "ACTIF",
                "fiabilite_site": round(rng.uniform(0.86, 0.99), 3),
            }
        )
        plat_counter += 1

    # Add 20 more regional cross-dock platforms (total 55 Plateformes)
    while plat_counter <= 55:
        city, region, country, lat, lon, tier = rng.choice(MOROCCAN_HUBS[:24])
        entrepots.append(
            {
                "entrepot_id": f"PLT-{plat_counter:03d}",
                "nom": f"Hub Cross-Dock {city} #{plat_counter - 35}",
                "type_site": "PLATEFORME",
                "sous_type": "CROSS_DOCK",
                "ville": city,
                "region": region,
                "pays": country,
                "coordonnees": {"lat": jitter(lat, 0.12, rng), "lon": jitter(lon, 0.12, rng)},
                "capacite_tonnes": rng.randint(1000, 4500),
                "taux_occupation": round(rng.uniform(0.40, 0.90), 2),
                "cout_traitement_mad_t": round(rng.uniform(35, 115), 2),
                "temps_transit_h": round(rng.uniform(1.5, 6.5), 1),
                "equipements": {
                    "chambre_froide": rng.random() < 0.55,
                    "dedouanement": rng.random() < 0.25,
                    "quais_chargement": rng.randint(6, 22),
                    "acces_ferroviaire": rng.random() < 0.25,
                },
                "statut": "ACTIF" if rng.random() < 0.94 else "CONGESTIONNE",
                "fiabilite_site": round(rng.uniform(0.82, 0.98), 3),
            }
        )
        plat_counter += 1

    # Add 45 Entrepots (storage/fulfillment warehouses) across Morocco
    for i in range(1, 46):
        city, region, country, lat, lon, tier = MOROCCAN_HUBS[(i - 1) % len(MOROCCAN_HUBS)]
        entrepots.append(
            {
                "entrepot_id": f"ENT-{i:03d}",
                "nom": f"Entrepôt {city} Zone {((i - 1) // len(MOROCCAN_HUBS)) + 1}",
                "type_site": "ENTREPOT",
                "sous_type": rng.choice(["DISTRIBUTION", "STOCKAGE_MASSIF", "FRIGORIFIQUE", "FULFILLMENT"]),
                "ville": city,
                "region": region,
                "pays": country,
                "coordonnees": {"lat": jitter(lat, 0.08, rng), "lon": jitter(lon, 0.08, rng)},
                "capacite_tonnes": rng.randint(800, 5000),
                "taux_occupation": round(rng.uniform(0.35, 0.95), 2),
                "cout_traitement_mad_t": round(rng.uniform(30, 95), 2),
                "temps_transit_h": round(rng.uniform(1.0, 5.0), 1),
                "equipements": {
                    "chambre_froide": rng.random() < 0.60,
                    "dedouanement": rng.random() < 0.20,
                    "quais_chargement": rng.randint(4, 18),
                    "acces_ferroviaire": rng.random() < 0.15,
                },
                "statut": "ACTIF" if rng.random() < 0.95 else "MAINTENANCE",
                "fiabilite_site": round(rng.uniform(0.85, 0.99), 3),
            }
        )

    plateformes = [e for e in entrepots if e["type_site"] == "PLATEFORME"]
    warehouses = [e for e in entrepots if e["type_site"] == "ENTREPOT"]

    # ------------------------------------------------------------------
    # 3. FOURNISSEURS (60 suppliers — rich variable attributes)
    # ------------------------------------------------------------------
    fournisseurs: list[dict[str, Any]] = []
    supplier_prefixes = [
        "Atlas", "Maghreb", "MedTech", "Souss", "Rif", "Chergui", "Oum Er-Rbia",
        "EuroMed", "Iberia", "Casablanca", "Tanger", "Oriental", "Sahara", "Anfa", "Noor",
    ]
    supplier_suffixes = ["Industries", "Logistics Supply", "AgroGroup", "Components", "PharmaLab", "Materials", "Global Trade", "Manufacturing"]

    for i in range(1, 61):
        pool = INTERNATIONAL_HUBS if i <= 18 else MOROCCAN_HUBS[:20]
        city, region, country, lat, lon, _ = pool[(i - 1) % len(pool)]
        main_cat = list(PRODUCT_CATEGORIES.keys())[(i - 1) % len(PRODUCT_CATEGORIES)]
        extra_cats = [main_cat] + rng.sample([c for c in PRODUCT_CATEGORIES if c != main_cat], k=rng.randint(0, 2))
        certs = rng.sample(CERTIFICATIONS, k=rng.randint(2, 4))
        doc: dict[str, Any] = {
            "fournisseur_id": f"FRN-{i:03d}",
            "nom": f"{supplier_prefixes[i % len(supplier_prefixes)]} {supplier_suffixes[i % len(supplier_suffixes)]} #{i}",
            "pays": country,
            "ville": city,
            "region": region,
            "coordonnees": {"lat": jitter(lat, 0.06, rng), "lon": jitter(lon, 0.06, rng)},
            "categories_produits": extra_cats,
            "certifications": certs,
            "contact": {
                "responsable": f"Responsable Supply {i}",
                "email": f"contact{i}@supplier-chain.ma",
                "telephone": f"+212-5{rng.randint(20, 39)}-{rng.randint(100000, 999999)}",
            },
            "sla": {
                "delai_moyen_jours": round(rng.uniform(1.5, 14.0) if country != "Maroc" else rng.uniform(0.5, 5.0), 1),
                "taux_fiabilite": round(rng.uniform(0.78, 0.99), 3),
                "taux_conformite": round(rng.uniform(0.88, 0.995), 3),
            },
            "conditions_paiement": rng.choice(["30j fin de mois", "60j net", "Comptant -2%", "45j net"]),
            "score_risque": round(rng.uniform(0.05, 0.55), 2),
            "statut": "ACTIF" if rng.random() < 0.93 else "SOUS_SURVEILLANCE",
        }
        # Demonstrate flexible document schema: add domain-specific optional fields
        if "Pharmaceutique" in extra_cats or "Agroalimentaire" in extra_cats:
            doc["conformite_chaine_froid"] = {
                "temperature_min_c": 2.0,
                "temperature_max_c": 8.0,
                "capteurs_iot": rng.random() < 0.8,
            }
        if country != "Maroc":
            doc["incoterm_defaut"] = rng.choice(["FOB", "CIF", "DAP", "EXW"])
        fournisseurs.append(doc)

    # ------------------------------------------------------------------
    # 4. CLIENTS (180 B2B clients across all Moroccan regions)
    # ------------------------------------------------------------------
    clients: list[dict[str, Any]] = []
    client_names = [
        "Marjane", "Label'Vie", "Aswak", "PharmaDist", "AutoParts", "SoussAgro",
        "AtlasBuild", "TechMaroc", "NovaRetail", "MedLog", "MaghrebSteel", "CasaFresh",
    ]
    for i in range(1, 181):
        city, region, country, lat, lon, _ = MOROCCAN_HUBS[(i - 1) % len(MOROCCAN_HUBS)]
        tier = rng.choices(CLIENT_TIERS, weights=[0.2, 0.35, 0.45])[0]
        sector = CLIENT_SECTORS[(i - 1) % len(CLIENT_SECTORS)]
        # Nearest warehouse in same city or globally nearest
        nearest_wh = min(warehouses, key=lambda w: haversine_km(lat, lon, w["coordonnees"]["lat"], w["coordonnees"]["lon"]))
        clients.append(
            {
                "client_id": f"CLI-{i:03d}",
                "nom": f"{client_names[i % len(client_names)]} {city.split()[0]} #{i}",
                "secteur": sector,
                "segment_tier": tier,
                "adresse": {
                    "rue": f"Zone Industrielle Lot {rng.randint(1, 250)}",
                    "ville": city,
                    "region": region,
                    "pays": country,
                },
                "coordonnees": {"lat": jitter(lat, 0.09, rng), "lon": jitter(lon, 0.09, rng)},
                "entrepot_rattache_id": nearest_wh["entrepot_id"],
                "contraintes_sla": {
                    "delai_max_h": 24 if tier == "PLATINUM" else (48 if tier == "GOLD" else 72),
                    "penalite_retard_mad_h": 850.0 if tier == "PLATINUM" else (400.0 if tier == "GOLD" else 150.0),
                    "creneau_livraison": rng.choice(["06h-12h", "08h-18h", "24h/24", "14h-20h"]),
                },
                "volume_annuel_estime_mad": round(rng.uniform(250_000, 12_000_000), 2),
                "statut": "ACTIF",
            }
        )

    # ------------------------------------------------------------------
    # 5. STOCKS (500 inventory docs linking Entrepots, Produits & Fournisseurs)
    # ------------------------------------------------------------------
    stocks: list[dict[str, Any]] = []
    stock_pairs: set[tuple[str, str]] = set()
    stock_idx = 1

    # Ensure every warehouse has multiple products and every product exists in at least 3 warehouses
    for prod in produits:
        cat_suppliers = [f for f in fournisseurs if prod["categorie"] in f["categories_produits"]] or fournisseurs
        chosen_whs = rng.sample(warehouses, k=3)
        for wh in chosen_whs:
            if (wh["entrepot_id"], prod["produit_id"]) in stock_pairs:
                continue
            stock_pairs.add((wh["entrepot_id"], prod["produit_id"]))
            sup = rng.choice(cat_suppliers)
            seuil = rng.randint(40, 180)
            r_state = rng.random()
            if r_state < 0.08:
                qty = rng.randint(0, max(1, seuil // 4))
                statut_stock = "RUPTURE" if qty == 0 else "CRITIQUE"
            elif r_state < 0.24:
                qty = rng.randint(seuil // 3, seuil)
                statut_stock = "ALERTE"
            else:
                qty = rng.randint(seuil + 20, seuil * 6)
                statut_stock = "OK"

            num_lots = rng.randint(1, 3) if qty > 0 else 0
            lots = []
            rem = qty
            for l_idx in range(num_lots):
                lot_q = rem if l_idx == num_lots - 1 else rng.randint(1, max(1, rem // 2))
                rem = max(0, rem - lot_q)
                entry_dt = base_date - timedelta(days=rng.randint(5, 120))
                lots.append(
                    {
                        "numero_lot": f"LOT-{stock_idx:04d}-{l_idx + 1}",
                        "quantite": lot_q,
                        "date_entree": entry_dt.strftime("%Y-%m-%d"),
                        "date_peremption": (entry_dt + timedelta(days=rng.randint(90, 540))).strftime("%Y-%m-%d")
                        if prod["chaine_froid"]
                        else None,
                    }
                )

            stocks.append(
                {
                    "stock_id": f"STK-{stock_idx:04d}",
                    "entrepot_id": wh["entrepot_id"],
                    "fournisseur_id": sup["fournisseur_id"],
                    "produit": prod,
                    "quantite_disponible": qty,
                    "quantite_reservee": min(qty, rng.randint(0, max(1, qty // 4))),
                    "seuil_alerte": seuil,
                    "statut_stock": statut_stock,
                    "valeur_stock_mad": round(qty * prod["prix_unitaire_mad"], 2),
                    "lots": lots,
                    "derniere_maj": (base_date + timedelta(days=rng.randint(0, 60))).isoformat(),
                }
            )
            stock_idx += 1

    # Fill up to exactly 500 stock documents
    while len(stocks) < 500:
        wh = rng.choice(warehouses)
        prod = rng.choice(produits)
        if (wh["entrepot_id"], prod["produit_id"]) in stock_pairs:
            continue
        stock_pairs.add((wh["entrepot_id"], prod["produit_id"]))
        cat_suppliers = [f for f in fournisseurs if prod["categorie"] in f["categories_produits"]] or fournisseurs
        sup = rng.choice(cat_suppliers)
        seuil = rng.randint(40, 180)
        qty = rng.randint(seuil, seuil * 5) if rng.random() > 0.2 else rng.randint(0, seuil)
        statut_stock = "RUPTURE" if qty == 0 else ("ALERTE" if qty <= seuil else "OK")
        stocks.append(
            {
                "stock_id": f"STK-{stock_idx:04d}",
                "entrepot_id": wh["entrepot_id"],
                "fournisseur_id": sup["fournisseur_id"],
                "produit": prod,
                "quantite_disponible": qty,
                "quantite_reservee": min(qty, rng.randint(0, max(1, qty // 5))),
                "seuil_alerte": seuil,
                "statut_stock": statut_stock,
                "valeur_stock_mad": round(qty * prod["prix_unitaire_mad"], 2),
                "lots": [
                    {
                        "numero_lot": f"LOT-{stock_idx:04d}-1",
                        "quantite": qty,
                        "date_entree": (base_date - timedelta(days=rng.randint(5, 90))).strftime("%Y-%m-%d"),
                        "date_peremption": None,
                    }
                ]
                if qty > 0
                else [],
                "derniere_maj": (base_date + timedelta(days=rng.randint(0, 60))).isoformat(),
            }
        )
        stock_idx += 1

    # ------------------------------------------------------------------
    # 6. ROUTES LOGISTIQUES (Directed multi-modal network for Neo4j)
    # ------------------------------------------------------------------
    # Carefully engineered realistic topology with:
    # - Major hubs (PLT-001 Tanger Med, PLT-004 Casablanca Port, PLT-006 Casablanca Zenata, PLT-010 Rabat, PLT-012 Marrakech, PLT-015 Fès, PLT-018 Oujda, PLT-021 Agadir)
    # - Regional corridors & peripheral single/low-redundancy bridges (e.g. Errachidia, Ouarzazate, Guelmim -> Laâyoune -> Dakhla)
    routes: list[dict[str, Any]] = []
    seen_routes: set[tuple[str, str, str]] = set()
    route_idx = 1

    def add_route(src: dict[str, Any], src_label: str, dst: dict[str, Any], dst_label: str, mode: str) -> None:
        nonlocal route_idx
        src_id = src.get("entrepot_id") or src.get("fournisseur_id") or src.get("client_id")
        dst_id = dst.get("entrepot_id") or dst.get("fournisseur_id") or dst.get("client_id")
        if src_id == dst_id or (src_id, dst_id, mode) in seen_routes:
            return
        seen_routes.add((src_id, dst_id, mode))

        raw_dist = max(8.0, haversine_km(src["coordonnees"]["lat"], src["coordonnees"]["lon"], dst["coordonnees"]["lat"], dst["coordonnees"]["lon"]))
        mode_params = {
            "Routier": {"tortuosity": 1.22, "speed_kmh": 68.0, "cost_per_km": 9.5, "fixed_cost": 350.0, "cap": 28, "rel": (0.86, 0.97), "co2_per_km": 0.85},
            "Ferroviaire": {"tortuosity": 1.15, "speed_kmh": 85.0, "cost_per_km": 6.2, "fixed_cost": 900.0, "cap": 180, "rel": (0.91, 0.985), "co2_per_km": 0.28},
            "Maritime": {"tortuosity": 1.30, "speed_kmh": 34.0, "cost_per_km": 3.8, "fixed_cost": 1800.0, "cap": 650, "rel": (0.82, 0.95), "co2_per_km": 0.16},
            "Aérien": {"tortuosity": 1.05, "speed_kmh": 620.0, "cost_per_km": 32.0, "fixed_cost": 4500.0, "cap": 18, "rel": (0.93, 0.995), "co2_per_km": 2.40},
        }[mode]

        dist = round(raw_dist * mode_params["tortuosity"], 1)
        transit_extra = rng.uniform(1.0, 4.0) if mode in {"Maritime", "Ferroviaire"} else rng.uniform(0.3, 1.5)
        delai_h = round(dist / mode_params["speed_kmh"] + transit_extra, 2)
        cout_mad = round((mode_params["fixed_cost"] + dist * mode_params["cost_per_km"]) * rng.uniform(0.90, 1.12), 2)
        fiabilite = round(rng.uniform(*mode_params["rel"]), 3)
        co2_kg = round(dist * mode_params["co2_per_km"], 1)
        statut = "ACTIF" if rng.random() < 0.93 else "CONGESTIONNE"

        routes.append(
            {
                "route_id": f"RTE-{route_idx:04d}",
                "source_id": src_id,
                "source_label": src_label,
                "target_id": dst_id,
                "target_label": dst_label,
                "mode_transport": mode,
                "distance_km": dist,
                "cout_mad": cout_mad,
                "delai_h": delai_h,
                "capacite_tonnes": mode_params["cap"],
                "fiabilite": fiabilite,
                "co2_kg": co2_kg,
                "statut": statut,
            }
        )
        route_idx += 1

    plt_by_city = {p["ville"]: p for p in plateformes[:35]}

    # 6a. International gateways -> Moroccan major ports/airports (Maritime + Aérien)
    intl_plts = [p for p in plateformes if p["pays"] != "Maroc"]
    moroccan_ports = [plt_by_city[c] for c in ["Tanger Med", "Casablanca Port", "Nador West Med", "Agadir Souss"]]
    air_hub = plt_by_city["Casablanca Nouaceur"]
    for ip in intl_plts:
        for mp in moroccan_ports[:3]:
            add_route(ip, "Plateforme", mp, "Plateforme", "Maritime")
            add_route(mp, "Plateforme", ip, "Plateforme", "Maritime")
        add_route(ip, "Plateforme", air_hub, "Plateforme", "Aérien")

    # 6b. Moroccan backbone corridors (bidirectional road + rail where equipped)
    backbone_pairs = [
        ("Tanger Med", "Tanger Ville"),
        ("Tanger Med", "Tétouan"),
        ("Tanger Med", "Kénitra Atlantic FZ"),
        ("Tanger Med", "Nador West Med"),
        ("Tanger Med", "Casablanca Port"),
        ("Tanger Ville", "Kénitra Atlantic FZ"),
        ("Tanger Ville", "Tétouan"),
        ("Tétouan", "Fès Saïss"),
        ("Kénitra Atlantic FZ", "Rabat Salé"),
        ("Kénitra Atlantic FZ", "Meknès Agropolis"),
        ("Rabat Salé", "Mohammédia"),
        ("Rabat Salé", "Casablanca Zenata"),
        ("Rabat Salé", "Meknès Agropolis"),
        ("Mohammédia", "Casablanca Port"),
        ("Mohammédia", "Casablanca Zenata"),
        ("Casablanca Port", "Casablanca Zenata"),
        ("Casablanca Port", "El Jadida Jorf Lasfar"),
        ("Casablanca Port", "Agadir Souss"),
        ("Casablanca Zenata", "Casablanca Nouaceur"),
        ("Casablanca Zenata", "Settat"),
        ("Casablanca Zenata", "Khouribga"),
        ("Casablanca Nouaceur", "Settat"),
        ("Casablanca Nouaceur", "Marrakech Sidi Ghanem"),
        ("Casablanca Nouaceur", "Agadir Souss"),
        ("Casablanca Nouaceur", "Laâyoune Port"),
        ("Casablanca Nouaceur", "Dakhla Atlantique"),
        ("El Jadida Jorf Lasfar", "Safi Port"),
        ("Settat", "Marrakech Sidi Ghanem"),
        ("Settat", "Khouribga"),
        ("Khouribga", "Béni Mellal"),
        ("Béni Mellal", "Marrakech Sidi Ghanem"),
        ("Béni Mellal", "Meknès Agropolis"),
        ("Meknès Agropolis", "Fès Saïss"),
        ("Fès Saïss", "Taza"),
        ("Taza", "Oujda Technopole"),
        ("Taza", "Nador West Med"),
        ("Nador West Med", "Oujda Technopole"),
        ("Oujda Technopole", "Berkane"),
        ("Fès Saïss", "Errachidia"),
        ("Marrakech Sidi Ghanem", "Safi Port"),
        ("Marrakech Sidi Ghanem", "Essaouira"),
        ("Marrakech Sidi Ghanem", "Agadir Souss"),
        ("Marrakech Sidi Ghanem", "Ouarzazate"),
        ("Ouarzazate", "Errachidia"),
        ("Agadir Souss", "Tiznit"),
        ("Tiznit", "Guelmim"),
        ("Guelmim", "Laâyoune Port"),
        ("Laâyoune Port", "Dakhla Atlantique"),
    ]
    for c1, c2 in backbone_pairs:
        p1, p2 = plt_by_city[c1], plt_by_city[c2]
        # Road for all terrestrial corridors (skip long coastal ocean pairs handled by Maritime/Air)
        dist_pair = haversine_km(p1["coordonnees"]["lat"], p1["coordonnees"]["lon"], p2["coordonnees"]["lat"], p2["coordonnees"]["lon"])
        if not (c1 == "Casablanca Nouaceur" and c2 in {"Laâyoune Port", "Dakhla Atlantique"}):
            add_route(p1, "Plateforme", p2, "Plateforme", "Routier")
            add_route(p2, "Plateforme", p1, "Plateforme", "Routier")
        if p1["equipements"]["acces_ferroviaire"] and p2["equipements"]["acces_ferroviaire"] and dist_pair < 500:
            add_route(p1, "Plateforme", p2, "Plateforme", "Ferroviaire")
            add_route(p2, "Plateforme", p1, "Plateforme", "Ferroviaire")
        if "PORT" in p1["sous_type"] and "PORT" in p2["sous_type"]:
            add_route(p1, "Plateforme", p2, "Plateforme", "Maritime")
            add_route(p2, "Plateforme", p1, "Plateforme", "Maritime")
        if c1 == "Casablanca Nouaceur" and c2 in {"Marrakech Sidi Ghanem", "Agadir Souss", "Laâyoune Port", "Dakhla Atlantique"}:
            add_route(p1, "Plateforme", p2, "Plateforme", "Aérien")
            add_route(p2, "Plateforme", p1, "Plateforme", "Aérien")

    # 6c. Cross-dock platforms (PLT-036..055) connected to 3 nearest main platforms
    main_moroccan_plts = [p for p in plateformes[:35] if p["pays"] == "Maroc"]
    for cd in plateformes[35:]:
        nearest_plts = sorted(
            main_moroccan_plts,
            key=lambda p: haversine_km(cd["coordonnees"]["lat"], cd["coordonnees"]["lon"], p["coordonnees"]["lat"], p["coordonnees"]["lon"]),
        )[:3]
        for mp in nearest_plts:
            add_route(mp, "Plateforme", cd, "Plateforme", "Routier")
            add_route(cd, "Plateforme", mp, "Plateforme", "Routier")

    # 6d. Warehouses (ENT-001..045) <-> 2-3 nearest Platforms + 1-2 nearest Warehouses
    for wh in warehouses:
        nearest_plts = sorted(
            plateformes,
            key=lambda p: haversine_km(wh["coordonnees"]["lat"], wh["coordonnees"]["lon"], p["coordonnees"]["lat"], p["coordonnees"]["lon"]),
        )[:3]
        for mp in nearest_plts:
            add_route(mp, "Plateforme", wh, "Entrepot", "Routier")
            add_route(wh, "Entrepot", mp, "Plateforme", "Routier")
        nearest_whs = sorted(
            [w for w in warehouses if w["entrepot_id"] != wh["entrepot_id"]],
            key=lambda w: haversine_km(wh["coordonnees"]["lat"], wh["coordonnees"]["lon"], w["coordonnees"]["lat"], w["coordonnees"]["lon"]),
        )[:2]
        for nw in nearest_whs:
            add_route(wh, "Entrepot", nw, "Entrepot", "Routier")

    # 6e. Suppliers -> 2 nearest Platforms or Warehouses
    for sup in fournisseurs:
        if sup["pays"] != "Maroc":
            nearest = sorted(
                intl_plts,
                key=lambda p: haversine_km(sup["coordonnees"]["lat"], sup["coordonnees"]["lon"], p["coordonnees"]["lat"], p["coordonnees"]["lon"]),
            )[:2]
            for np in nearest:
                add_route(sup, "Fournisseur", np, "Plateforme", "Routier")
        else:
            nearest_p = sorted(
                main_moroccan_plts,
                key=lambda p: haversine_km(sup["coordonnees"]["lat"], sup["coordonnees"]["lon"], p["coordonnees"]["lat"], p["coordonnees"]["lon"]),
            )[:2]
            for np in nearest_p:
                add_route(sup, "Fournisseur", np, "Plateforme", "Routier")
            nearest_w = min(
                warehouses,
                key=lambda w: haversine_km(sup["coordonnees"]["lat"], sup["coordonnees"]["lon"], w["coordonnees"]["lat"], w["coordonnees"]["lon"]),
            )
            add_route(sup, "Fournisseur", nearest_w, "Entrepot", "Routier")

    # 6f. Warehouses / Platforms -> Clients (last-mile delivery: 2 options per client for resilience!)
    for cli in clients:
        nearest_whs = sorted(
            warehouses,
            key=lambda w: haversine_km(cli["coordonnees"]["lat"], cli["coordonnees"]["lon"], w["coordonnees"]["lat"], w["coordonnees"]["lon"]),
        )[:2]
        for nw in nearest_whs:
            add_route(nw, "Entrepot", cli, "Client", "Routier")
        nearest_p = min(
            main_moroccan_plts,
            key=lambda p: haversine_km(cli["coordonnees"]["lat"], cli["coordonnees"]["lon"], p["coordonnees"]["lat"], p["coordonnees"]["lon"]),
        )
        add_route(nearest_p, "Plateforme", cli, "Client", "Routier")

    # ------------------------------------------------------------------
    # 7. COMMANDES (800 orders with embedded lines, SLA constraints & realistic ML features)
    # ------------------------------------------------------------------
    commandes: list[dict[str, Any]] = []
    stocks_by_wh: dict[str, list[dict[str, Any]]] = {}
    for s in stocks:
        stocks_by_wh.setdefault(s["entrepot_id"], []).append(s)

    wh_by_id = {w["entrepot_id"]: w for w in warehouses}
    modes_choice = ["Routier", "Ferroviaire", "Maritime", "Aérien"]

    for i in range(1, 801):
        cli = rng.choice(clients)
        # 70% fulfilled from attached warehouse, 30% from another warehouse (cross-region)
        if rng.random() < 0.70:
            wh = wh_by_id[cli["entrepot_rattache_id"]]
        else:
            wh = rng.choice(warehouses)

        wh_stocks = stocks_by_wh.get(wh["entrepot_id"]) or stocks[:10]
        chosen_stocks = rng.sample(wh_stocks, k=min(len(wh_stocks), rng.randint(1, 4)))

        lignes = []
        montant_total = 0.0
        poids_total = 0.0
        needs_cold = False
        main_supplier = chosen_stocks[0]["fournisseur_id"]

        for st in chosen_stocks:
            prod = st["produit"]
            qty = rng.randint(2, 45)
            sub = round(qty * prod["prix_unitaire_mad"], 2)
            lignes.append(
                {
                    "produit_id": prod["produit_id"],
                    "sku": prod["sku"],
                    "nom": prod["nom"],
                    "categorie": prod["categorie"],
                    "quantite": qty,
                    "prix_unitaire_mad": prod["prix_unitaire_mad"],
                    "sous_total_mad": sub,
                    "poids_kg": round(qty * prod["poids_kg"], 2),
                }
            )
            montant_total += sub
            poids_total += qty * prod["poids_kg"]
            if prod["chaine_froid"]:
                needs_cold = True

        priorite = rng.choices(["URGENTE", "HAUTE", "NORMALE"], weights=[0.22, 0.33, 0.45])[0]
        delai_max_h = 18 if priorite == "URGENTE" else (36 if priorite == "HAUTE" else cli["contraintes_sla"]["delai_max_h"])
        dist_est = max(12.0, haversine_km(wh["coordonnees"]["lat"], wh["coordonnees"]["lon"], cli["coordonnees"]["lat"], cli["coordonnees"]["lon"]) * 1.25)
        mode = "Aérien" if (priorite == "URGENTE" and dist_est > 500) else rng.choices(modes_choice, weights=[0.68, 0.18, 0.09, 0.05])[0]

        # Generate realistic delivery delay (correlated with distance, warehouse load, mode, priority, cold chain, seasonality)
        order_dt = base_date + timedelta(days=rng.randint(0, 150), hours=rng.randint(0, 23))
        month = order_dt.month
        peak_season = 1 if month in {3, 4, 6} else 0
        speed = {"Routier": 58.0, "Ferroviaire": 75.0, "Maritime": 32.0, "Aérien": 450.0}[mode]
        base_h = (
            dist_est / speed
            + wh["temps_transit_h"] * (1.0 + 1.4 * max(0.0, wh["taux_occupation"] - 0.65))
            + (4.5 if needs_cold else 0.0)
            + (3.8 if peak_season else 0.0)
            + (0.0025 * poids_total)
            + (6.0 if wh["statut"] != "ACTIF" else 0.0)
            + (2.5 if mode == "Maritime" else 0.0)
            - (2.0 if priorite == "URGENTE" else 0.0)
        )
        delai_reel_h = round(max(2.0, base_h + rng.gauss(0, 2.8)), 2)
        en_retard = delai_reel_h > delai_max_h
        cout_transport = round((380 + dist_est * (8.5 if mode == "Routier" else (5.8 if mode == "Ferroviaire" else (4.2 if mode == "Maritime" else 26.0)))) * (1.18 if needs_cold else 1.0), 2)

        statut = "RETARDEE" if (en_retard and rng.random() < 0.55) else rng.choices(["LIVREE", "EN_TRANSIT", "EN_PREPARATION", "PLANIFIEE"], weights=[0.58, 0.22, 0.12, 0.08])[0]
        historique = [
            {"statut": "CREEE", "timestamp": order_dt.isoformat(), "lieu": wh["ville"]},
            {"statut": "PREPAREE", "timestamp": (order_dt + timedelta(hours=2)).isoformat(), "lieu": wh["ville"]},
        ]
        if statut in {"EN_TRANSIT", "LIVREE", "RETARDEE"}:
            historique.append({"statut": "EXPEDIEE", "timestamp": (order_dt + timedelta(hours=4)).isoformat(), "lieu": wh["ville"]})
        if statut == "LIVREE":
            historique.append({"statut": "LIVREE", "timestamp": (order_dt + timedelta(hours=delai_reel_h)).isoformat(), "lieu": cli["adresse"]["ville"]})

        commandes.append(
            {
                "commande_id": f"CMD-{i:04d}",
                "date_commande": order_dt.isoformat(),
                "client_id": cli["client_id"],
                "entrepot_origine_id": wh["entrepot_id"],
                "fournisseur_principal_id": main_supplier,
                "lignes_commande": lignes,
                "montant_total_mad": round(montant_total, 2),
                "poids_total_kg": round(poids_total, 2),
                "cout_transport_mad": cout_transport,
                "distance_estimee_km": round(dist_est, 1),
                "mode_transport": mode,
                "contraintes_livraison": {
                    "priorite": priorite,
                    "delai_max_h": delai_max_h,
                    "chaine_froid_requise": needs_cold,
                },
                "delai_reel_h": delai_reel_h,
                "en_retard": en_retard,
                "statut": statut,
                "historique_statuts": historique,
            }
        )

    # ------------------------------------------------------------------
    # Write JSON and CSV exports
    # ------------------------------------------------------------------
    datasets = {
        "fournisseurs": fournisseurs,
        "entrepots": entrepots,
        "clients": clients,
        "stocks": stocks,
        "commandes": commandes,
        "produits": produits,
        "routes": routes,
    }

    for name, records in datasets.items():
        json_path = output_dir / f"{name}.json"
        with json_path.open("w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)

        csv_path = output_dir / f"{name}.csv"
        if records:
            # Flatten nested dicts/lists as JSON strings for clean tabular CSV import
            fieldnames = sorted({k for r in records for k in r.keys()})
            with csv_path.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for rec in records:
                    flat = {
                        k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
                        for k, v in rec.items()
                    }
                    writer.writerow(flat)

    summary = {name: len(recs) for name, recs in datasets.items()}
    summary["total_mongodb_documents"] = (
        len(fournisseurs) + len(entrepots) + len(clients) + len(stocks) + len(commandes)
    )
    return summary


if __name__ == "__main__":
    stats = generate_all()
    print("Dataset generation complete:")
    for k, v in stats.items():
        print(f"  - {k}: {v}")

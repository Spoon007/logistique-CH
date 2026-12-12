"""MongoDB connection manager, $jsonSchema initialization, indexing, and JSON/CSV import."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from src.config import DATA_DIR, settings


def get_mongo_client() -> MongoClient:
    return MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000)


def get_mongo_db(client: MongoClient | None = None) -> Database:
    cli = client or get_mongo_client()
    return cli[settings.MONGO_DB]


# $jsonSchema validators for all 5 collections (matching scripts/mongodb/01_init_schemas.js)
COLLECTION_VALIDATORS: dict[str, dict[str, Any]] = {
    "fournisseurs": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["fournisseur_id", "nom", "pays", "ville", "categories_produits", "sla", "statut"],
            "properties": {
                "fournisseur_id": {"bsonType": "string", "pattern": "^FRN-[0-9]{3,}$"},
                "nom": {"bsonType": "string", "minLength": 2},
                "pays": {"bsonType": "string"},
                "ville": {"bsonType": "string"},
                "region": {"bsonType": "string"},
                "categories_produits": {"bsonType": "array", "minItems": 1, "items": {"bsonType": "string"}},
                "certifications": {"bsonType": "array", "items": {"bsonType": "string"}},
                "sla": {
                    "bsonType": "object",
                    "required": ["delai_moyen_jours", "taux_fiabilite"],
                    "properties": {
                        "delai_moyen_jours": {"bsonType": ["double", "int"], "minimum": 0},
                        "taux_fiabilite": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 1},
                    },
                },
                "score_risque": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 1},
                "statut": {"enum": ["ACTIF", "SOUS_SURVEILLANCE", "INACTIF"]},
            },
        }
    },
    "entrepots": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["entrepot_id", "nom", "type_site", "ville", "region", "coordonnees", "capacite_tonnes", "statut"],
            "properties": {
                "entrepot_id": {"bsonType": "string", "pattern": "^(ENT|PLT)-[0-9]{3,}$"},
                "nom": {"bsonType": "string", "minLength": 2},
                "type_site": {"enum": ["ENTREPOT", "PLATEFORME"]},
                "ville": {"bsonType": "string"},
                "region": {"bsonType": "string"},
                "pays": {"bsonType": "string"},
                "coordonnees": {
                    "bsonType": "object",
                    "required": ["lat", "lon"],
                    "properties": {
                        "lat": {"bsonType": ["double", "int"], "minimum": -90, "maximum": 90},
                        "lon": {"bsonType": ["double", "int"], "minimum": -180, "maximum": 180},
                    },
                },
                "capacite_tonnes": {"bsonType": ["int", "double"], "minimum": 1},
                "taux_occupation": {"bsonType": ["double", "int"], "minimum": 0, "maximum": 1},
                "statut": {"enum": ["ACTIF", "CONGESTIONNE", "MAINTENANCE", "FERME"]},
            },
        }
    },
    "clients": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["client_id", "nom", "secteur", "segment_tier", "adresse", "entrepot_rattache_id", "contraintes_sla"],
            "properties": {
                "client_id": {"bsonType": "string", "pattern": "^CLI-[0-9]{3,}$"},
                "nom": {"bsonType": "string", "minLength": 2},
                "secteur": {"bsonType": "string"},
                "segment_tier": {"enum": ["PLATINUM", "GOLD", "STANDARD"]},
                "entrepot_rattache_id": {"bsonType": "string", "pattern": "^ENT-[0-9]{3,}$"},
                "adresse": {
                    "bsonType": "object",
                    "required": ["ville", "region", "pays"],
                    "properties": {
                        "ville": {"bsonType": "string"},
                        "region": {"bsonType": "string"},
                        "pays": {"bsonType": "string"},
                    },
                },
                "contraintes_sla": {
                    "bsonType": "object",
                    "required": ["delai_max_h", "penalite_retard_mad_h"],
                    "properties": {
                        "delai_max_h": {"bsonType": ["int", "double"], "minimum": 1},
                        "penalite_retard_mad_h": {"bsonType": ["int", "double"], "minimum": 0},
                    },
                },
            },
        }
    },
    "stocks": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["stock_id", "entrepot_id", "fournisseur_id", "produit", "quantite_disponible", "seuil_alerte", "statut_stock"],
            "properties": {
                "stock_id": {"bsonType": "string", "pattern": "^STK-[0-9]{4,}$"},
                "entrepot_id": {"bsonType": "string", "pattern": "^ENT-[0-9]{3,}$"},
                "fournisseur_id": {"bsonType": "string", "pattern": "^FRN-[0-9]{3,}$"},
                "produit": {
                    "bsonType": "object",
                    "required": ["produit_id", "sku", "nom", "categorie", "prix_unitaire_mad"],
                    "properties": {
                        "produit_id": {"bsonType": "string"},
                        "sku": {"bsonType": "string"},
                        "categorie": {"bsonType": "string"},
                        "prix_unitaire_mad": {"bsonType": ["double", "int"], "minimum": 0},
                    },
                },
                "quantite_disponible": {"bsonType": ["int", "double"], "minimum": 0},
                "seuil_alerte": {"bsonType": ["int", "double"], "minimum": 0},
                "statut_stock": {"enum": ["OK", "ALERTE", "CRITIQUE", "RUPTURE"]},
                "lots": {"bsonType": "array"},
            },
        }
    },
    "commandes": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "commande_id",
                "date_commande",
                "client_id",
                "entrepot_origine_id",
                "lignes_commande",
                "montant_total_mad",
                "contraintes_livraison",
                "statut",
            ],
            "properties": {
                "commande_id": {"bsonType": "string", "pattern": "^CMD-[0-9]{4,}$"},
                "client_id": {"bsonType": "string", "pattern": "^CLI-[0-9]{3,}$"},
                "entrepot_origine_id": {"bsonType": "string", "pattern": "^ENT-[0-9]{3,}$"},
                "lignes_commande": {
                    "bsonType": "array",
                    "minItems": 1,
                    "items": {
                        "bsonType": "object",
                        "required": ["produit_id", "quantite", "prix_unitaire_mad"],
                        "properties": {
                            "produit_id": {"bsonType": "string"},
                            "quantite": {"bsonType": ["int", "double"], "minimum": 1},
                            "prix_unitaire_mad": {"bsonType": ["double", "int"], "minimum": 0},
                        },
                    },
                },
                "montant_total_mad": {"bsonType": ["double", "int"], "minimum": 0},
                "delai_reel_h": {"bsonType": ["double", "int"], "minimum": 0},
                "en_retard": {"bsonType": "bool"},
                "statut": {"enum": ["LIVREE", "EN_TRANSIT", "EN_PREPARATION", "RETARDEE", "PLANIFIEE"]},
            },
        }
    },
}


def init_collections_and_indexes(db: Database, drop_existing: bool = True) -> None:
    """Create the 5 collections with strict $jsonSchema validation and all indexes."""
    existing = set(db.list_collection_names())
    for col_name, validator in COLLECTION_VALIDATORS.items():
        if drop_existing and col_name in existing:
            db.drop_collection(col_name)
        if drop_existing or col_name not in existing:
            db.create_collection(
                col_name,
                validator=validator,
                validationLevel="strict",
                validationAction="error",
            )

    create_unique_indexes(db)
    create_secondary_indexes(db)


def create_unique_indexes(db: Database) -> None:
    db.fournisseurs.create_index([("fournisseur_id", ASCENDING)], unique=True, name="ux_fournisseur_id")
    db.entrepots.create_index([("entrepot_id", ASCENDING)], unique=True, name="ux_entrepot_id")
    db.clients.create_index([("client_id", ASCENDING)], unique=True, name="ux_client_id")
    db.stocks.create_index([("stock_id", ASCENDING)], unique=True, name="ux_stock_id")
    db.stocks.create_index(
        [("entrepot_id", ASCENDING), ("produit.produit_id", ASCENDING)],
        unique=True,
        name="ux_stock_entrepot_produit",
    )
    db.commandes.create_index([("commande_id", ASCENDING)], unique=True, name="ux_commande_id")


def create_secondary_indexes(db: Database) -> None:
    db.commandes.create_index(
        [("statut", ASCENDING), ("contraintes_livraison.priorite", ASCENDING), ("date_commande", DESCENDING)],
        name="ix_cmd_statut_priorite_date",
    )
    db.commandes.create_index([("client_id", ASCENDING), ("en_retard", ASCENDING)], name="ix_cmd_client_retard")
    db.commandes.create_index(
        [("entrepot_origine_id", ASCENDING), ("mode_transport", ASCENDING)],
        name="ix_cmd_entrepot_mode",
    )
    db.stocks.create_index(
        [("statut_stock", ASCENDING), ("produit.categorie", ASCENDING), ("quantite_disponible", ASCENDING)],
        name="ix_stock_statut_cat_qty",
    )
    db.fournisseurs.create_index(
        [("pays", ASCENDING), ("statut", ASCENDING), ("sla.taux_fiabilite", DESCENDING)],
        name="ix_frn_pays_statut_fiabilite",
    )
    db.clients.create_index([("segment_tier", ASCENDING), ("adresse.region", ASCENDING)], name="ix_cli_tier_region")
    db.entrepots.create_index(
        [("type_site", ASCENDING), ("region", ASCENDING), ("statut", ASCENDING)],
        name="ix_ent_type_region_statut",
    )


def drop_secondary_indexes(db: Database) -> None:
    """Drop non-unique compound indexes (used during before/after explain benchmarks)."""
    secondary = {
        "commandes": ["ix_cmd_statut_priorite_date", "ix_cmd_client_retard", "ix_cmd_entrepot_mode"],
        "stocks": ["ix_stock_statut_cat_qty"],
        "fournisseurs": ["ix_frn_pays_statut_fiabilite"],
        "clients": ["ix_cli_tier_region"],
        "entrepots": ["ix_ent_type_region_statut"],
    }
    for col_name, idx_names in secondary.items():
        existing = set(db[col_name].index_information().keys())
        for name in idx_names:
            if name in existing:
                db[col_name].drop_index(name)


def load_json_into_mongodb(data_dir: Path = DATA_DIR, drop_existing: bool = True) -> dict[str, int]:
    """Initialize $jsonSchema collections and bulk-import all 5 JSON datasets."""
    client = get_mongo_client()
    try:
        db = get_mongo_db(client)
        init_collections_and_indexes(db, drop_existing=drop_existing)
        counts: dict[str, int] = {}
        for col_name in COLLECTION_VALIDATORS:
            json_path = data_dir / f"{col_name}.json"
            with json_path.open("r", encoding="utf-8") as f:
                docs = json.load(f)
            if docs:
                db[col_name].insert_many(docs, ordered=True)
            counts[col_name] = db[col_name].count_documents({})
        return counts
    finally:
        client.close()


if __name__ == "__main__":
    result = load_json_into_mongodb()
    print("MongoDB import complete:")
    for k, v in result.items():
        print(f"  - {k}: {v} documents")
    print(f"  Total: {sum(result.values())} documents")

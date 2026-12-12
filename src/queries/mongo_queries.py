"""10 documented MongoDB queries (including 5 advanced aggregation pipelines using
$group, $lookup, $unwind, and $facet) for Projet 4: Optimisation d'une chaîne logistique.
"""

from __future__ import annotations

from typing import Any
from pymongo.database import Database


def get_mongo_queries_catalog() -> list[dict[str, str]]:
    """Return metadata for all 10 documented MongoDB queries."""
    return [
        {
            "id": "M1",
            "title": "Commandes urgentes ou retardées nécessitant une chaîne du froid",
            "type": "find + filtre composé",
            "description": "Filtre les commandes à priorité URGENTE ou en statut RETARDEE avec contrainte chaîne du froid, triées par date décroissante.",
        },
        {
            "id": "M2",
            "title": "Stocks en rupture ou alerte critique",
            "type": "find + projection",
            "description": "Identifie les références en RUPTURE, CRITIQUE ou ALERTE triées par quantité disponible croissante.",
        },
        {
            "id": "M3",
            "title": "Fournisseurs internationaux à haut risque ou fiabilité < 0.88",
            "type": "find + critères SLA",
            "description": "Liste les fournisseurs hors Maroc ayant un taux de fiabilité inférieur à 0.88 ou sous surveillance.",
        },
        {
            "id": "M4",
            "title": "Clients PLATINUM avec pénalités de retard élevées",
            "type": "find + tri",
            "description": "Sélectionne les comptes clés PLATINUM triés par volume annuel estimé décroissant.",
        },
        {
            "id": "M5",
            "title": "Plateformes saturées (taux d'occupation >= 80%) équipées rail/douane",
            "type": "find + document imbriqué",
            "description": "Détecte les plateformes proches de la saturation disposant d'équipements stratégiques (dédouanement ou rail).",
        },
        {
            "id": "M6",
            "title": "Performance logistique par mode de transport et priorité ($group)",
            "type": "Pipeline d'agrégation ($group)",
            "description": "Calcule le volume de commandes, coût moyen, délai moyen et taux de retard par mode de transport et priorité.",
        },
        {
            "id": "M7",
            "title": "Analyse des pénalités SLA et retards par client et région ($lookup + $group)",
            "type": "Pipeline d'agrégation ($lookup + $group)",
            "description": "Joint commandes et clients via $lookup pour estimer l'exposition financière aux pénalités de retard par client.",
        },
        {
            "id": "M8",
            "title": "Chiffre d'affaires, poids et retards par catégorie produit ($unwind + $group)",
            "type": "Pipeline d'agrégation ($unwind + $group)",
            "description": "Déplie les lignes_commande imbriquées ($unwind) pour analyser la demande, le tonnage et la fréquence de retard par catégorie.",
        },
        {
            "id": "M9",
            "title": "Tableau de bord consolidé multi-axes des stocks et ruptures ($facet + $lookup)",
            "type": "Pipeline d'agrégation ($facet + $lookup)",
            "description": "Produit en un seul passage : répartition par statut de stock, valeur par catégorie et top entrepôts les plus exposés aux ruptures.",
        },
        {
            "id": "M10",
            "title": "Audit fournisseurs : stocks critiques et fiabilité par pays ($lookup + $group)",
            "type": "Pipeline d'agrégation ($lookup + $group)",
            "description": "Relie stocks en alerte/rupture aux fiches fournisseurs pour repérer les fournisseurs générateurs de ruptures.",
        },
    ]


def run_mongo_query(db: Database, query_id: str, limit: int = 20) -> list[dict[str, Any]]:
    """Execute one of the 10 documented MongoDB queries by ID (M1..M10)."""
    qid = query_id.upper()

    if qid == "M1":
        cursor = (
            db.commandes.find(
                {
                    "statut": {"$in": ["RETARDEE", "EN_TRANSIT", "EN_PREPARATION"]},
                    "contraintes_livraison.priorite": {"$in": ["URGENTE", "HAUTE"]},
                    "contraintes_livraison.chaine_froid_requise": True,
                },
                {
                    "_id": 0,
                    "commande_id": 1,
                    "client_id": 1,
                    "entrepot_origine_id": 1,
                    "mode_transport": 1,
                    "statut": 1,
                    "delai_reel_h": 1,
                    "contraintes_livraison": 1,
                    "date_commande": 1,
                },
            )
            .sort("date_commande", -1)
            .limit(limit)
        )
        return list(cursor)

    if qid == "M2":
        cursor = (
            db.stocks.find(
                {"statut_stock": {"$in": ["RUPTURE", "CRITIQUE", "ALERTE"]}},
                {
                    "_id": 0,
                    "stock_id": 1,
                    "entrepot_id": 1,
                    "fournisseur_id": 1,
                    "produit.produit_id": 1,
                    "produit.nom": 1,
                    "produit.categorie": 1,
                    "quantite_disponible": 1,
                    "seuil_alerte": 1,
                    "statut_stock": 1,
                },
            )
            .sort("quantite_disponible", 1)
            .limit(limit)
        )
        return list(cursor)

    if qid == "M3":
        cursor = (
            db.fournisseurs.find(
                {
                    "$or": [
                        {"pays": {"$ne": "Maroc"}, "sla.taux_fiabilite": {"$lt": 0.90}},
                        {"statut": "SOUS_SURVEILLANCE"},
                    ]
                },
                {
                    "_id": 0,
                    "fournisseur_id": 1,
                    "nom": 1,
                    "pays": 1,
                    "ville": 1,
                    "statut": 1,
                    "sla": 1,
                    "score_risque": 1,
                },
            )
            .sort("sla.taux_fiabilite", 1)
            .limit(limit)
        )
        return list(cursor)

    if qid == "M4":
        cursor = (
            db.clients.find(
                {"segment_tier": "PLATINUM"},
                {
                    "_id": 0,
                    "client_id": 1,
                    "nom": 1,
                    "secteur": 1,
                    "adresse.ville": 1,
                    "adresse.region": 1,
                    "entrepot_rattache_id": 1,
                    "contraintes_sla": 1,
                    "volume_annuel_estime_mad": 1,
                },
            )
            .sort("volume_annuel_estime_mad", -1)
            .limit(limit)
        )
        return list(cursor)

    if qid == "M5":
        cursor = (
            db.entrepots.find(
                {
                    "type_site": "PLATEFORME",
                    "taux_occupation": {"$gte": 0.78},
                    "$or": [{"equipements.dedouanement": True}, {"equipements.acces_ferroviaire": True}],
                },
                {
                    "_id": 0,
                    "entrepot_id": 1,
                    "nom": 1,
                    "ville": 1,
                    "region": 1,
                    "sous_type": 1,
                    "taux_occupation": 1,
                    "capacite_tonnes": 1,
                    "equipements": 1,
                },
            )
            .sort("taux_occupation", -1)
            .limit(limit)
        )
        return list(cursor)

    if qid == "M6":
        pipeline = [
            {
                "$group": {
                    "_id": {
                        "mode_transport": "$mode_transport",
                        "priorite": "$contraintes_livraison.priorite",
                    },
                    "nb_commandes": {"$sum": 1},
                    "cout_transport_moyen_mad": {"$avg": "$cout_transport_mad"},
                    "delai_moyen_h": {"$avg": "$delai_reel_h"},
                    "nb_retards": {"$sum": {"$cond": ["$en_retard", 1, 0]}},
                    "ca_total_mad": {"$sum": "$montant_total_mad"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "mode_transport": "$_id.mode_transport",
                    "priorite": "$_id.priorite",
                    "nb_commandes": 1,
                    "cout_transport_moyen_mad": {"$round": ["$cout_transport_moyen_mad", 2]},
                    "delai_moyen_h": {"$round": ["$delai_moyen_h", 2]},
                    "taux_retard_pct": {
                        "$round": [{"$multiply": [{"$divide": ["$nb_retards", "$nb_commandes"]}, 100]}, 1]
                    },
                    "ca_total_mad": {"$round": ["$ca_total_mad", 2]},
                }
            },
            {"$sort": {"taux_retard_pct": -1, "nb_commandes": -1}},
        ]
        return list(db.commandes.aggregate(pipeline))

    if qid == "M7":
        pipeline = [
            {"$match": {"en_retard": True}},
            {
                "$lookup": {
                    "from": "clients",
                    "localField": "client_id",
                    "foreignField": "client_id",
                    "as": "client_info",
                }
            },
            {"$unwind": "$client_info"},
            {
                "$addFields": {
                    "heures_retard": {
                        "$max": [0, {"$subtract": ["$delai_reel_h", "$contraintes_livraison.delai_max_h"]}]
                    }
                }
            },
            {
                "$group": {
                    "_id": "$client_id",
                    "client_nom": {"$first": "$client_info.nom"},
                    "segment_tier": {"$first": "$client_info.segment_tier"},
                    "region": {"$first": "$client_info.adresse.region"},
                    "nb_commandes_retard": {"$sum": 1},
                    "total_heures_retard": {"$sum": "$heures_retard"},
                    "penalite_estimee_mad": {
                        "$sum": {
                            "$multiply": ["$heures_retard", "$client_info.contraintes_sla.penalite_retard_mad_h"]
                        }
                    },
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "client_id": "$_id",
                    "client_nom": 1,
                    "segment_tier": 1,
                    "region": 1,
                    "nb_commandes_retard": 1,
                    "total_heures_retard": {"$round": ["$total_heures_retard", 1]},
                    "penalite_estimee_mad": {"$round": ["$penalite_estimee_mad", 2]},
                }
            },
            {"$sort": {"penalite_estimee_mad": -1}},
            {"$limit": limit},
        ]
        return list(db.commandes.aggregate(pipeline))

    if qid == "M8":
        pipeline = [
            {"$unwind": "$lignes_commande"},
            {
                "$group": {
                    "_id": "$lignes_commande.categorie",
                    "nb_lignes": {"$sum": 1},
                    "quantite_totale": {"$sum": "$lignes_commande.quantite"},
                    "poids_total_kg": {"$sum": "$lignes_commande.poids_kg"},
                    "chiffre_affaires_mad": {"$sum": "$lignes_commande.sous_total_mad"},
                    "nb_lignes_retard": {"$sum": {"$cond": ["$en_retard", 1, 0]}},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "categorie": "$_id",
                    "nb_lignes": 1,
                    "quantite_totale": 1,
                    "poids_total_tonnes": {"$round": [{"$divide": ["$poids_total_kg", 1000]}, 2]},
                    "chiffre_affaires_mad": {"$round": ["$chiffre_affaires_mad", 2]},
                    "taux_retard_pct": {
                        "$round": [{"$multiply": [{"$divide": ["$nb_lignes_retard", "$nb_lignes"]}, 100]}, 1]
                    },
                }
            },
            {"$sort": {"chiffre_affaires_mad": -1}},
        ]
        return list(db.commandes.aggregate(pipeline))

    if qid == "M9":
        pipeline = [
            {
                "$facet": {
                    "par_statut": [
                        {
                            "$group": {
                                "_id": "$statut_stock",
                                "nb_refs": {"$sum": 1},
                                "valeur_totale_mad": {"$sum": "$valeur_stock_mad"},
                            }
                        },
                        {
                            "$project": {
                                "_id": 0,
                                "statut_stock": "$_id",
                                "nb_refs": 1,
                                "valeur_totale_mad": {"$round": ["$valeur_totale_mad", 2]},
                            }
                        },
                        {"$sort": {"nb_refs": -1}},
                    ],
                    "par_categorie": [
                        {
                            "$group": {
                                "_id": "$produit.categorie",
                                "nb_refs": {"$sum": 1},
                                "refs_critiques": {
                                    "$sum": {
                                        "$cond": [{"$in": ["$statut_stock", ["RUPTURE", "CRITIQUE", "ALERTE"]]}, 1, 0]
                                    }
                                },
                                "valeur_totale_mad": {"$sum": "$valeur_stock_mad"},
                            }
                        },
                        {
                            "$project": {
                                "_id": 0,
                                "categorie": "$_id",
                                "nb_refs": 1,
                                "refs_critiques": 1,
                                "valeur_totale_mad": {"$round": ["$valeur_totale_mad", 2]},
                            }
                        },
                        {"$sort": {"refs_critiques": -1}},
                    ],
                    "top_entrepots_exposes": [
                        {"$match": {"statut_stock": {"$in": ["RUPTURE", "CRITIQUE", "ALERTE"]}}},
                        {"$group": {"_id": "$entrepot_id", "nb_alertes": {"$sum": 1}}},
                        {
                            "$lookup": {
                                "from": "entrepots",
                                "localField": "_id",
                                "foreignField": "entrepot_id",
                                "as": "entrepot",
                            }
                        },
                        {"$unwind": "$entrepot"},
                        {
                            "$project": {
                                "_id": 0,
                                "entrepot_id": "$_id",
                                "nom": "$entrepot.nom",
                                "ville": "$entrepot.ville",
                                "region": "$entrepot.region",
                                "nb_alertes": 1,
                            }
                        },
                        {"$sort": {"nb_alertes": -1}},
                        {"$limit": 8},
                    ],
                }
            }
        ]
        return list(db.stocks.aggregate(pipeline))

    if qid == "M10":
        pipeline = [
            {"$match": {"statut_stock": {"$in": ["RUPTURE", "CRITIQUE", "ALERTE"]}}},
            {
                "$lookup": {
                    "from": "fournisseurs",
                    "localField": "fournisseur_id",
                    "foreignField": "fournisseur_id",
                    "as": "fournisseur",
                }
            },
            {"$unwind": "$fournisseur"},
            {
                "$group": {
                    "_id": "$fournisseur_id",
                    "fournisseur_nom": {"$first": "$fournisseur.nom"},
                    "pays": {"$first": "$fournisseur.pays"},
                    "taux_fiabilite": {"$first": "$fournisseur.sla.taux_fiabilite"},
                    "nb_stocks_alerte": {"$sum": 1},
                    "categories_touchees": {"$addToSet": "$produit.categorie"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "fournisseur_id": "$_id",
                    "fournisseur_nom": 1,
                    "pays": 1,
                    "taux_fiabilite": 1,
                    "nb_stocks_alerte": 1,
                    "categories_touchees": 1,
                }
            },
            {"$sort": {"nb_stocks_alerte": -1, "taux_fiabilite": 1}},
            {"$limit": limit},
        ]
        return list(db.stocks.aggregate(pipeline))

    raise ValueError(f"Unknown MongoDB query ID: {query_id}. Expected M1..M10.")

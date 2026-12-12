// =============================================================================
// Projet 4 — Optimisation d'une chaîne logistique
// 10 Requêtes MongoDB documentées (dont 5 pipelines d'agrégation avancés :
// $group, $lookup, $unwind, $facet)
// Exécution : mongosh logistique_ch scripts/mongodb/02_queries.js
// =============================================================================

const dbRef = db.getSiblingDB("logistique_ch");

// M1 — Commandes urgentes/retardées nécessitant la chaîne du froid
print("\n=== M1 : Commandes prioritaires chaîne du froid ===");
printjson(
  dbRef.commandes.find(
    {
      statut: { $in: ["RETARDEE", "EN_TRANSIT", "EN_PREPARATION"] },
      "contraintes_livraison.priorite": { $in: ["URGENTE", "HAUTE"] },
      "contraintes_livraison.chaine_froid_requise": true
    },
    { _id: 0, commande_id: 1, client_id: 1, statut: 1, delai_reel_h: 1, contraintes_livraison: 1 }
  ).sort({ date_commande: -1 }).limit(5).toArray()
);

// M2 — Stocks en rupture ou alerte critique
print("\n=== M2 : Stocks en rupture ou alerte ===");
printjson(
  dbRef.stocks.find(
    { statut_stock: { $in: ["RUPTURE", "CRITIQUE", "ALERTE"] } },
    { _id: 0, stock_id: 1, entrepot_id: 1, "produit.nom": 1, quantite_disponible: 1, seuil_alerte: 1, statut_stock: 1 }
  ).sort({ quantite_disponible: 1 }).limit(5).toArray()
);

// M3 — Fournisseurs internationaux à risque ou sous surveillance
print("\n=== M3 : Fournisseurs à risque ===");
printjson(
  dbRef.fournisseurs.find(
    { $or: [{ pays: { $ne: "Maroc" }, "sla.taux_fiabilite": { $lt: 0.90 } }, { statut: "SOUS_SURVEILLANCE" }] },
    { _id: 0, fournisseur_id: 1, nom: 1, pays: 1, statut: 1, sla: 1 }
  ).sort({ "sla.taux_fiabilite": 1 }).limit(5).toArray()
);

// M4 — Clients PLATINUM par volume annuel estimé
print("\n=== M4 : Clients PLATINUM ===");
printjson(
  dbRef.clients.find(
    { segment_tier: "PLATINUM" },
    { _id: 0, client_id: 1, nom: 1, "adresse.ville": 1, volume_annuel_estime_mad: 1, contraintes_sla: 1 }
  ).sort({ volume_annuel_estime_mad: -1 }).limit(5).toArray()
);

// M5 — Plateformes saturées (>= 78%) avec douane ou accès ferroviaire
print("\n=== M5 : Plateformes saturées stratégiques ===");
printjson(
  dbRef.entrepots.find(
    {
      type_site: "PLATEFORME",
      taux_occupation: { $gte: 0.78 },
      $or: [{ "equipements.dedouanement": true }, { "equipements.acces_ferroviaire": true }]
    },
    { _id: 0, entrepot_id: 1, nom: 1, ville: 1, taux_occupation: 1, equipements: 1 }
  ).sort({ taux_occupation: -1 }).limit(5).toArray()
);

// M6 — Pipeline d'agrégation ($group) : performance par mode de transport & priorité
print("\n=== M6 : Agrégation ($group) — Performance par mode & priorité ===");
printjson(
  dbRef.commandes.aggregate([
    {
      $group: {
        _id: { mode_transport: "$mode_transport", priorite: "$contraintes_livraison.priorite" },
        nb_commandes: { $sum: 1 },
        cout_moyen_mad: { $avg: "$cout_transport_mad" },
        delai_moyen_h: { $avg: "$delai_reel_h" },
        nb_retards: { $sum: { $cond: ["$en_retard", 1, 0] } }
      }
    },
    {
      $project: {
        _id: 0,
        mode_transport: "$_id.mode_transport",
        priorite: "$_id.priorite",
        nb_commandes: 1,
        cout_moyen_mad: { $round: ["$cout_moyen_mad", 2] },
        delai_moyen_h: { $round: ["$delai_moyen_h", 2] },
        taux_retard_pct: { $round: [{ $multiply: [{ $divide: ["$nb_retards", "$nb_commandes"] }, 100] }, 1] }
      }
    },
    { $sort: { taux_retard_pct: -1 } }
  ]).toArray()
);

// M7 — Pipeline d'agrégation ($lookup + $group) : exposition aux pénalités SLA par client
print("\n=== M7 : Agrégation ($lookup + $group) — Pénalités SLA par client ===");
printjson(
  dbRef.commandes.aggregate([
    { $match: { en_retard: true } },
    { $lookup: { from: "clients", localField: "client_id", foreignField: "client_id", as: "client_info" } },
    { $unwind: "$client_info" },
    { $addFields: { heures_retard: { $max: [0, { $subtract: ["$delai_reel_h", "$contraintes_livraison.delai_max_h"] }] } } },
    {
      $group: {
        _id: "$client_id",
        client_nom: { $first: "$client_info.nom" },
        segment_tier: { $first: "$client_info.segment_tier" },
        nb_retards: { $sum: 1 },
        penalite_estimee_mad: { $sum: { $multiply: ["$heures_retard", "$client_info.contraintes_sla.penalite_retard_mad_h"] } }
      }
    },
    { $sort: { penalite_estimee_mad: -1 } },
    { $limit: 5 }
  ]).toArray()
);

// M8 — Pipeline d'agrégation ($unwind + $group) : CA, tonnage & retards par catégorie produit
print("\n=== M8 : Agrégation ($unwind + $group) — Analyse par catégorie produit ===");
printjson(
  dbRef.commandes.aggregate([
    { $unwind: "$lignes_commande" },
    {
      $group: {
        _id: "$lignes_commande.categorie",
        nb_lignes: { $sum: 1 },
        quantite_totale: { $sum: "$lignes_commande.quantite" },
        poids_total_kg: { $sum: "$lignes_commande.poids_kg" },
        ca_mad: { $sum: "$lignes_commande.sous_total_mad" },
        nb_lignes_retard: { $sum: { $cond: ["$en_retard", 1, 0] } }
      }
    },
    {
      $project: {
        _id: 0,
        categorie: "$_id",
        nb_lignes: 1,
        quantite_totale: 1,
        poids_tonnes: { $round: [{ $divide: ["$poids_total_kg", 1000] }, 2] },
        ca_mad: { $round: ["$ca_mad", 2] },
        taux_retard_pct: { $round: [{ $multiply: [{ $divide: ["$nb_lignes_retard", "$nb_lignes"] }, 100] }, 1] }
      }
    },
    { $sort: { ca_mad: -1 } }
  ]).toArray()
);

// M9 — Pipeline d'agrégation ($facet + $lookup) : vue multi-axes des stocks et ruptures
print("\n=== M9 : Agrégation ($facet + $lookup) — Tableau de bord stocks ===");
printjson(
  dbRef.stocks.aggregate([
    {
      $facet: {
        par_statut: [
          { $group: { _id: "$statut_stock", nb_refs: { $sum: 1 }, valeur_mad: { $sum: "$valeur_stock_mad" } } },
          { $sort: { nb_refs: -1 } }
        ],
        top_entrepots_alertes: [
          { $match: { statut_stock: { $in: ["RUPTURE", "CRITIQUE", "ALERTE"] } } },
          { $group: { _id: "$entrepot_id", nb_alertes: { $sum: 1 } } },
          { $lookup: { from: "entrepots", localField: "_id", foreignField: "entrepot_id", as: "entrepot" } },
          { $unwind: "$entrepot" },
          { $project: { _id: 0, entrepot_id: "$_id", nom: "$entrepot.nom", ville: "$entrepot.ville", nb_alertes: 1 } },
          { $sort: { nb_alertes: -1 } },
          { $limit: 5 }
        ]
      }
    }
  ]).toArray()
);

// M10 — Pipeline d'agrégation ($lookup + $group) : fournisseurs associés aux stocks en alerte
print("\n=== M10 : Agrégation ($lookup + $group) — Audit fournisseurs sur ruptures ===");
printjson(
  dbRef.stocks.aggregate([
    { $match: { statut_stock: { $in: ["RUPTURE", "CRITIQUE", "ALERTE"] } } },
    { $lookup: { from: "fournisseurs", localField: "fournisseur_id", foreignField: "fournisseur_id", as: "fournisseur" } },
    { $unwind: "$fournisseur" },
    {
      $group: {
        _id: "$fournisseur_id",
        nom: { $first: "$fournisseur.nom" },
        pays: { $first: "$fournisseur.pays" },
        fiabilite: { $first: "$fournisseur.sla.taux_fiabilite" },
        nb_stocks_alerte: { $sum: 1 }
      }
    },
    { $sort: { nb_stocks_alerte: -1, fiabilite: 1 } },
    { $limit: 5 }
  ]).toArray()
);

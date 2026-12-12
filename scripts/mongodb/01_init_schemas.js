// =============================================================================
// Projet 4 — Optimisation d'une chaîne logistique
// Script MongoDB : Création des 5 collections avec validation $jsonSchema,
// index uniques (intégrité métier) et index composés (performance).
// Exécution : mongosh logistique_ch scripts/mongodb/01_init_schemas.js
// =============================================================================

const dbName = "logistique_ch";
const dbRef = db.getSiblingDB(dbName);

const collections = ["fournisseurs", "entrepots", "clients", "stocks", "commandes"];
collections.forEach((c) => {
  if (dbRef.getCollectionNames().includes(c)) {
    dbRef.getCollection(c).drop();
  }
});

// 1. Collection FOURNISSEURS (imbrication justifiée : contact, sla, coordonnees, certifications)
dbRef.createCollection("fournisseurs", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["fournisseur_id", "nom", "pays", "ville", "categories_produits", "sla", "statut"],
      properties: {
        fournisseur_id: { bsonType: "string", pattern: "^FRN-[0-9]{3,}$" },
        nom: { bsonType: "string", minLength: 2 },
        pays: { bsonType: "string" },
        ville: { bsonType: "string" },
        region: { bsonType: "string" },
        categories_produits: { bsonType: "array", minItems: 1, items: { bsonType: "string" } },
        certifications: { bsonType: "array", items: { bsonType: "string" } },
        sla: {
          bsonType: "object",
          required: ["delai_moyen_jours", "taux_fiabilite"],
          properties: {
            delai_moyen_jours: { bsonType: ["double", "int"], minimum: 0 },
            taux_fiabilite: { bsonType: ["double", "int"], minimum: 0, maximum: 1 }
          }
        },
        score_risque: { bsonType: ["double", "int"], minimum: 0, maximum: 1 },
        statut: { enum: ["ACTIF", "SOUS_SURVEILLANCE", "INACTIF"] }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

// 2. Collection ENTREPOTS (entrepôts de stockage + plateformes logistiques, équipements imbriqués)
dbRef.createCollection("entrepots", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["entrepot_id", "nom", "type_site", "ville", "region", "coordonnees", "capacite_tonnes", "statut"],
      properties: {
        entrepot_id: { bsonType: "string", pattern: "^(ENT|PLT)-[0-9]{3,}$" },
        nom: { bsonType: "string", minLength: 2 },
        type_site: { enum: ["ENTREPOT", "PLATEFORME"] },
        ville: { bsonType: "string" },
        region: { bsonType: "string" },
        pays: { bsonType: "string" },
        coordonnees: {
          bsonType: "object",
          required: ["lat", "lon"],
          properties: {
            lat: { bsonType: ["double", "int"], minimum: -90, maximum: 90 },
            lon: { bsonType: ["double", "int"], minimum: -180, maximum: 180 }
          }
        },
        capacite_tonnes: { bsonType: ["int", "double"], minimum: 1 },
        taux_occupation: { bsonType: ["double", "int"], minimum: 0, maximum: 1 },
        statut: { enum: ["ACTIF", "CONGESTIONNE", "MAINTENANCE", "FERME"] }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

// 3. Collection CLIENTS (adresse et contraintes SLA imbriquées ; référence vers entrepot_rattache_id)
dbRef.createCollection("clients", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["client_id", "nom", "secteur", "segment_tier", "adresse", "entrepot_rattache_id", "contraintes_sla"],
      properties: {
        client_id: { bsonType: "string", pattern: "^CLI-[0-9]{3,}$" },
        nom: { bsonType: "string", minLength: 2 },
        secteur: { bsonType: "string" },
        segment_tier: { enum: ["PLATINUM", "GOLD", "STANDARD"] },
        entrepot_rattache_id: { bsonType: "string", pattern: "^ENT-[0-9]{3,}$" },
        adresse: {
          bsonType: "object",
          required: ["ville", "region", "pays"],
          properties: {
            ville: { bsonType: "string" },
            region: { bsonType: "string" },
            pays: { bsonType: "string" }
          }
        },
        contraintes_sla: {
          bsonType: "object",
          required: ["delai_max_h", "penalite_retard_mad_h"],
          properties: {
            delai_max_h: { bsonType: ["int", "double"], minimum: 1 },
            penalite_retard_mad_h: { bsonType: ["int", "double"], minimum: 0 }
          }
        }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

// 4. Collection STOCKS (référence entrepot_id + fournisseur_id ; produit et lots imbriqués)
dbRef.createCollection("stocks", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["stock_id", "entrepot_id", "fournisseur_id", "produit", "quantite_disponible", "seuil_alerte", "statut_stock"],
      properties: {
        stock_id: { bsonType: "string", pattern: "^STK-[0-9]{4,}$" },
        entrepot_id: { bsonType: "string", pattern: "^ENT-[0-9]{3,}$" },
        fournisseur_id: { bsonType: "string", pattern: "^FRN-[0-9]{3,}$" },
        produit: {
          bsonType: "object",
          required: ["produit_id", "sku", "nom", "categorie", "prix_unitaire_mad"],
          properties: {
            produit_id: { bsonType: "string" },
            sku: { bsonType: "string" },
            categorie: { bsonType: "string" },
            prix_unitaire_mad: { bsonType: ["double", "int"], minimum: 0 }
          }
        },
        quantite_disponible: { bsonType: ["int", "double"], minimum: 0 },
        seuil_alerte: { bsonType: ["int", "double"], minimum: 0 },
        statut_stock: { enum: ["OK", "ALERTE", "CRITIQUE", "RUPTURE"] },
        lots: { bsonType: "array" }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

// 5. Collection COMMANDES (lignes_commande, contraintes_livraison, historique_statuts imbriqués ; client/entrepôt référencés)
dbRef.createCollection("commandes", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "commande_id", "date_commande", "client_id", "entrepot_origine_id",
        "lignes_commande", "montant_total_mad", "contraintes_livraison", "statut"
      ],
      properties: {
        commande_id: { bsonType: "string", pattern: "^CMD-[0-9]{4,}$" },
        client_id: { bsonType: "string", pattern: "^CLI-[0-9]{3,}$" },
        entrepot_origine_id: { bsonType: "string", pattern: "^ENT-[0-9]{3,}$" },
        lignes_commande: {
          bsonType: "array",
          minItems: 1,
          items: {
            bsonType: "object",
            required: ["produit_id", "quantite", "prix_unitaire_mad"],
            properties: {
              produit_id: { bsonType: "string" },
              quantite: { bsonType: ["int", "double"], minimum: 1 },
              prix_unitaire_mad: { bsonType: ["double", "int"], minimum: 0 }
            }
          }
        },
        montant_total_mad: { bsonType: ["double", "int"], minimum: 0 },
        delai_reel_h: { bsonType: ["double", "int"], minimum: 0 },
        en_retard: { bsonType: "bool" },
        statut: { enum: ["LIVREE", "EN_TRANSIT", "EN_PREPARATION", "RETARDEE", "PLANIFIEE"] }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

// Index uniques (intégrité métier)
dbRef.fournisseurs.createIndex({ fournisseur_id: 1 }, { unique: true, name: "ux_fournisseur_id" });
dbRef.entrepots.createIndex({ entrepot_id: 1 }, { unique: true, name: "ux_entrepot_id" });
dbRef.clients.createIndex({ client_id: 1 }, { unique: true, name: "ux_client_id" });
dbRef.stocks.createIndex({ stock_id: 1 }, { unique: true, name: "ux_stock_id" });
dbRef.stocks.createIndex({ entrepot_id: 1, "produit.produit_id": 1 }, { unique: true, name: "ux_stock_entrepot_produit" });
dbRef.commandes.createIndex({ commande_id: 1 }, { unique: true, name: "ux_commande_id" });

// Index composés (optimisation des requêtes métier et agrégations)
dbRef.commandes.createIndex({ statut: 1, "contraintes_livraison.priorite": 1, date_commande: -1 }, { name: "ix_cmd_statut_priorite_date" });
dbRef.commandes.createIndex({ client_id: 1, en_retard: 1 }, { name: "ix_cmd_client_retard" });
dbRef.commandes.createIndex({ entrepot_origine_id: 1, mode_transport: 1 }, { name: "ix_cmd_entrepot_mode" });
dbRef.stocks.createIndex({ statut_stock: 1, "produit.categorie": 1, quantite_disponible: 1 }, { name: "ix_stock_statut_cat_qty" });
dbRef.fournisseurs.createIndex({ pays: 1, statut: 1, "sla.taux_fiabilite": -1 }, { name: "ix_frn_pays_statut_fiabilite" });
dbRef.clients.createIndex({ segment_tier: 1, "adresse.region": 1 }, { name: "ix_cli_tier_region" });
dbRef.entrepots.createIndex({ type_site: 1, region: 1, statut: 1 }, { name: "ix_ent_type_region_statut" });

print("Initialisation des 5 collections MongoDB ($jsonSchema + index) terminée.");

"""Bonus ML Module: Delivery Delay Regression & Late-Delivery Risk Classification.

Combines MongoDB order/warehouse features with scikit-learn (RandomForest vs GradientBoosting)
to predict:
  1. Expected delivery delay in hours (MAE, RMSE, R²)
  2. Probability of SLA breach / late delivery (Accuracy, F1, ROC-AUC)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from pymongo.database import Database
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, r2_score, roc_auc_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


FEATURE_COLS = [
    "distance_estimee_km",
    "poids_total_kg",
    "nb_lignes",
    "delai_max_h",
    "chaine_froid",
    "taux_occupation_entrepot",
    "temps_transit_entrepot_h",
    "entrepot_non_actif",
    "mois_commande",
    "mode_transport",
    "priorite",
]


class DeliveryDelayMLModel:
    """Trains and compares RandomForest and GradientBoosting models on live MongoDB order data."""

    def __init__(self) -> None:
        self.best_regressor: Pipeline | None = None
        self.best_classifier: Pipeline | None = None
        self.metrics: dict[str, Any] = {}
        self.feature_importances: list[dict[str, Any]] = []

    def _build_dataframe(self, db: Database) -> pd.DataFrame:
        warehouses = {w["entrepot_id"]: w for w in db.entrepots.find({}, {"_id": 0})}
        rows = []
        for cmd in db.commandes.find({}, {"_id": 0}):
            wh = warehouses.get(cmd["entrepot_origine_id"], {})
            dt = datetime.fromisoformat(cmd["date_commande"])
            rows.append(
                {
                    "distance_estimee_km": float(cmd["distance_estimee_km"]),
                    "poids_total_kg": float(cmd["poids_total_kg"]),
                    "nb_lignes": len(cmd["lignes_commande"]),
                    "delai_max_h": float(cmd["contraintes_livraison"]["delai_max_h"]),
                    "chaine_froid": int(bool(cmd["contraintes_livraison"]["chaine_froid_requise"])),
                    "taux_occupation_entrepot": float(wh.get("taux_occupation", 0.65)),
                    "temps_transit_entrepot_h": float(wh.get("temps_transit_h", 3.0)),
                    "entrepot_non_actif": int(wh.get("statut", "ACTIF") != "ACTIF"),
                    "mois_commande": dt.month,
                    "mode_transport": cmd["mode_transport"],
                    "priorite": cmd["contraintes_livraison"]["priorite"],
                    "delai_reel_h": float(cmd["delai_reel_h"]),
                    "en_retard": int(bool(cmd["en_retard"])),
                }
            )
        return pd.DataFrame(rows)

    def train(self, db: Database) -> dict[str, Any]:
        df = self._build_dataframe(db)
        X = df[FEATURE_COLS]
        y_reg = df["delai_reel_h"]
        y_clf = df["en_retard"]

        num_cols = [c for c in FEATURE_COLS if c not in {"mode_transport", "priorite"}]
        cat_cols = ["mode_transport", "priorite"]

        preprocessor = ColumnTransformer(
            transformers=[
                ("num", "passthrough", num_cols),
                ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
            ]
        )

        X_train, X_test, y_reg_train, y_reg_test, y_clf_train, y_clf_test = train_test_split(
            X, y_reg, y_clf, test_size=0.22, random_state=42, stratify=y_clf
        )

        # Compare two regression models
        reg_models = {
            "RandomForestRegressor": RandomForestRegressor(n_estimators=160, max_depth=12, random_state=42),
            "GradientBoostingRegressor": GradientBoostingRegressor(n_estimators=140, max_depth=4, learning_rate=0.07, random_state=42),
        }
        reg_results = {}
        best_r2 = -999.0
        for name, est in reg_models.items():
            pipe = Pipeline([("prep", preprocessor), ("model", est)])
            pipe.fit(X_train, y_reg_train)
            preds = pipe.predict(X_test)
            r2 = round(float(r2_score(y_reg_test, preds)), 4)
            reg_results[name] = {
                "mae_h": round(float(mean_absolute_error(y_reg_test, preds)), 2),
                "rmse_h": round(float(root_mean_squared_error(y_reg_test, preds)), 2),
                "r2": r2,
            }
            if r2 > best_r2:
                best_r2 = r2
                self.best_regressor = pipe

        # Compare two classification models
        clf_models = {
            "RandomForestClassifier": RandomForestClassifier(n_estimators=160, max_depth=10, random_state=42),
            "GradientBoostingClassifier": GradientBoostingClassifier(n_estimators=120, max_depth=3, learning_rate=0.08, random_state=42),
        }
        clf_results = {}
        best_auc = -1.0
        for name, est in clf_models.items():
            pipe = Pipeline([("prep", preprocessor), ("model", est)])
            pipe.fit(X_train, y_clf_train)
            preds = pipe.predict(X_test)
            probas = pipe.predict_proba(X_test)[:, 1]
            auc = round(float(roc_auc_score(y_clf_test, probas)), 4)
            clf_results[name] = {
                "accuracy": round(float(accuracy_score(y_clf_test, preds)), 4),
                "f1_score": round(float(f1_score(y_clf_test, preds)), 4),
                "roc_auc": auc,
            }
            if auc > best_auc:
                best_auc = auc
                self.best_classifier = pipe

        # Extract feature importances from best regressor
        prep_fitted = self.best_regressor.named_steps["prep"]
        model_fitted = self.best_regressor.named_steps["model"]
        feat_names = list(prep_fitted.get_feature_names_out())
        importances = model_fitted.feature_importances_
        self.feature_importances = sorted(
            [
                {"feature": fn.replace("num__", "").replace("cat__", ""), "importance": round(float(imp), 4)}
                for fn, imp in zip(feat_names, importances)
            ],
            key=lambda x: x["importance"],
            reverse=True,
        )[:10]

        self.metrics = {
            "dataset_rows": len(df),
            "late_rate_pct": round(float(y_clf.mean() * 100), 1),
            "regression_comparison": reg_results,
            "classification_comparison": clf_results,
            "top_feature_importances": self.feature_importances,
        }
        return self.metrics

    def predict(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.best_regressor is None or self.best_classifier is None:
            raise RuntimeError("Model not trained yet. Call train(db) first.")
        row = pd.DataFrame([{col: payload[col] for col in FEATURE_COLS}])
        pred_hours = round(float(self.best_regressor.predict(row)[0]), 2)
        late_proba = round(float(self.best_classifier.predict_proba(row)[0, 1]), 4)
        sla_max = float(payload["delai_max_h"])
        risk_level = "ELEVE" if late_proba >= 0.65 else ("MODERE" if late_proba >= 0.35 else "FAIBLE")
        return {
            "delai_predit_h": pred_hours,
            "probabilite_retard": late_proba,
            "probabilite_retard_pct": round(late_proba * 100, 1),
            "risque_sla": risk_level,
            "marge_sla_h": round(sla_max - pred_hours, 2),
        }

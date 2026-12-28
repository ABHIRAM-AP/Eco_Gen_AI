"""
Train and predict inference latency (sec) and energy (Wh).

Compares LinearRegression vs RandomForestRegressor on MAE and R^2 for
each target, keeps the better model family, and saves it to joblib.
"""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score


def train(
    X_train,
    X_test,
    y_lat_train,
    y_lat_test,
    y_en_train,
    y_en_test,
    model_path: str | Path,
):
    """Train LR and RF for both targets; save better family to model_path.

    Returns (results_dict, best_family).
    """
    families = {
        "linear_regression": {
            "latency": LinearRegression(),
            "energy": LinearRegression(),
        },
        "random_forest": {
            "latency": RandomForestRegressor(n_estimators=100, random_state=42),
            "energy": RandomForestRegressor(n_estimators=100, random_state=42),
        },
    }

    results = {}
    for family, models in families.items():
        fam = {}
        for target, model in models.items():
            y_train = y_lat_train if target == "latency" else y_en_train
            y_test = y_lat_test if target == "latency" else y_en_test
            model.fit(X_train, y_train)
            pred = model.predict(X_test)
            fam[target] = {
                "mae": float(mean_absolute_error(y_test, pred)),
                "r2": float(r2_score(y_test, pred)),
                "model": model,
            }
        results[family] = fam

    def mean_mae(family: str) -> float:
        return (results[family]["latency"]["mae"] + results[family]["energy"]["mae"]) / 2.0

    best_family = min(families, key=mean_mae)

    payload = {
        "latency_model": results[best_family]["latency"]["model"],
        "energy_model": results[best_family]["energy"]["model"],
        "family": best_family,
    }
    Path(model_path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(payload, model_path)

    return results, best_family


def predict(model_path: str | Path, features_df: pd.DataFrame) -> pd.DataFrame:
    """Load saved model and predict latency_sec + energy_Wh."""
    payload = joblib.load(model_path)
    latency = payload["latency_model"].predict(features_df)
    energy = payload["energy_model"].predict(features_df)
    return pd.DataFrame({"latency_sec": latency, "energy_Wh": energy})


if __name__ == "__main__":
    import argparse
    from .features import prepare

    parser = argparse.ArgumentParser(description="Train latency + energy predictor")
    parser.add_argument("--events", required=True, help="Path to events CSV")
    parser.add_argument("--model", default="model.joblib", help="Output model path")
    args = parser.parse_args()

    X_train, X_test, y_lat_train, y_lat_test, y_en_train, y_en_test = prepare(args.events)
    results, best = train(
        X_train, X_test, y_lat_train, y_lat_test, y_en_train, y_en_test, args.model
    )
    print("Best family:", best)
    for fam, res in results.items():
        print(
            fam,
            {t: (round(v["mae"], 4), round(v["r2"], 4)) for t, v in res.items()},
        )
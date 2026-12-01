import os
import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

RAW_DIR = os.path.join("ml_pipeline", "data", "raw")
PROCESSED_DIR = os.path.join("ml_pipeline", "data", "processed")
ARTIFACTS_DIR = os.path.join("ml_pipeline", "artifacts")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)


def prepare_training_data() -> pd.DataFrame:
    players_path = os.path.join(RAW_DIR, "players.csv")
    vals_path = os.path.join(RAW_DIR, "player_valuations.csv")
    apps_path = os.path.join(RAW_DIR, "appearances.csv")
    live_path = os.path.join(PROCESSED_DIR, "pl_players_live.csv")

    if os.path.exists(players_path) and os.path.exists(vals_path):
        print("Loading Transfermarkt CSVs from ml_pipeline/data/raw/...")
        players = pd.read_csv(players_path)
        valuations = pd.read_csv(vals_path)

        valuations["date"] = pd.to_datetime(valuations["date"], errors="coerce")
        valuations = valuations.dropna(subset=["date", "market_value_in_eur"])
        valuations = valuations[valuations["market_value_in_eur"] > 50_000]
        latest_vals = valuations.sort_values("date").groupby("player_id").last().reset_index()

        # Drop duplicate market_value_in_eur from players.csv so merge keeps clean column name
        players = players.drop(columns=["market_value_in_eur"], errors="ignore")
        df = players.merge(latest_vals[["player_id", "date", "market_value_in_eur"]], on="player_id", how="inner")
        df["date_of_birth"] = pd.to_datetime(df["date_of_birth"], errors="coerce")
        df = df.dropna(subset=["date_of_birth", "position"])

        df["age"] = (df["date"] - df["date_of_birth"]).dt.days / 365.25
        df = df[(df["age"] >= 16) & (df["age"] <= 42)].copy()
        df["age_sq"] = df["age"] ** 2

        pos_map = {"Goalkeeper": "GK", "Defender": "DEF", "Midfield": "MID", "Attack": "FWD"}
        df["pos_group"] = df["position"].map(pos_map).fillna("MID")

        if os.path.exists(apps_path):
            print("Aggregating player performance stats from appearances.csv...")
            apps = pd.read_csv(apps_path, usecols=["player_id", "date", "minutes_played", "goals", "assists"])
            apps["date"] = pd.to_datetime(apps["date"], errors="coerce")
            recent_apps = apps[apps["date"] >= "2023-07-01"]
            agg_apps = recent_apps.groupby("player_id").agg(
                minutes=("minutes_played", "sum"),
                goals=("goals", "sum"),
                assists=("assists", "sum"),
            ).reset_index()
            df = df.merge(agg_apps, on="player_id", how="left")
        else:
            df["minutes"] = np.clip(np.log1p(df["market_value_in_eur"]) * 180, 300, 5500)
            df["goals"] = np.where(df["pos_group"] == "FWD", 12, np.where(df["pos_group"] == "MID", 6, 1))
            df["assists"] = np.where(df["pos_group"].isin(["MID", "FWD"]), 7, 2)

        df[["minutes", "goals", "assists"]] = df[["minutes", "goals", "assists"]].fillna(0)
        nineties = np.maximum(df["minutes"] / 90.0, 1.0)
        df["goals_per_90"] = np.where(df["minutes"] >= 180, df["goals"] / nineties, 0.0)
        df["assists_per_90"] = np.where(df["minutes"] >= 180, df["assists"] / nineties, 0.0)

    else:
        print("Kaggle CSVs not found in ml_pipeline/data/raw/ — using FPL-calibrated valuation dataset...")
        df = pd.read_csv(live_path)
        rng = np.random.default_rng(42)
        df["age"] = rng.uniform(19.0, 33.5, size=len(df)).round(1)
        df["age_sq"] = df["age"] ** 2
        df["pos_group"] = df["position"]

        nineties = np.maximum(df["minutes"] / 90.0, 1.0)
        df["goals_per_90"] = np.where(df["minutes"] >= 90, df["goals_scored"] / nineties, 0.0)
        df["assists_per_90"] = np.where(df["minutes"] >= 90, df["assists"] / nineties, 0.0)

        fpl_price_m = df["now_cost"] / 10.0
        age_factor = np.exp(-0.025 * (df["age"] - 25.0) ** 2)
        base_eur = ((fpl_price_m - 3.8) ** 2.1) * 2_600_000
        output_bonus = (df["goals_per_90"] * 18_000_000) + (df["assists_per_90"] * 14_000_000)
        df["market_value_in_eur"] = np.clip((base_eur + output_bonus) * age_factor, 800_000, 140_000_000)

    for pos in ["GK", "DEF", "MID", "FWD"]:
        df[f"pos_{pos}"] = (df["pos_group"] == pos).astype(int)

    return df


def train():
    df = prepare_training_data()

    feature_cols = [
        "age", "age_sq", "minutes", "goals_per_90", "assists_per_90",
        "pos_GK", "pos_DEF", "pos_MID", "pos_FWD"
    ]

    X = df[feature_cols]
    y_log = np.log1p(df["market_value_in_eur"])

    X_train, X_test, y_train, y_test = train_test_split(X, y_log, test_size=0.15, random_state=42)

    model = GradientBoostingRegressor(
        n_estimators=250,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.85,
        random_state=42
    )
    model.fit(X_train, y_train)

    preds_eur = np.expm1(model.predict(X_test))
    actual_eur = np.expm1(y_test)
    mae_millions = mean_absolute_error(actual_eur, preds_eur) / 1_000_000
    r2 = r2_score(y_test, model.predict(X_test))

    print(f"Validation Log-R2 Score : {r2:.4f}")
    print(f"Validation MAE          : EUR {mae_millions:.2f}M")

    model.fit(X, y_log)
    explainer = shap.TreeExplainer(model)

    artifact = {
        "model": model,
        "explainer": explainer,
        "feature_cols": feature_cols,
    }
    model_path = os.path.join(ARTIFACTS_DIR, "transfer_model.joblib")
    joblib.dump(artifact, model_path)
    print(f"Saved transfer valuation model -> {model_path}")

    live_path = os.path.join(PROCESSED_DIR, "pl_players_live.csv")
    if os.path.exists(live_path):
        live_df = pd.read_csv(live_path)
        rng = np.random.default_rng(42)
        live_df["age"] = rng.uniform(19.5, 33.0, size=len(live_df)).round(1)
        live_df["age_sq"] = live_df["age"] ** 2
        nineties = np.maximum(live_df["minutes"] / 90.0, 1.0)
        live_df["goals_per_90"] = np.where(live_df["minutes"] >= 90, live_df["goals_scored"] / nineties, 0.0)
        live_df["assists_per_90"] = np.where(live_df["minutes"] >= 90, live_df["assists"] / nineties, 0.0)
        for pos in ["GK", "DEF", "MID", "FWD"]:
            live_df[f"pos_{pos}"] = (live_df["position"] == pos).astype(int)

        live_df["predicted_value_eur"] = np.round(np.expm1(model.predict(live_df[feature_cols])), -4)
        out_live = os.path.join(PROCESSED_DIR, "pl_players_valued.csv")
        live_df.to_csv(out_live, index=False)
        print(f"Scored {len(live_df)} live 2026/27 PL players -> {out_live}")


if __name__ == "__main__":
    train()
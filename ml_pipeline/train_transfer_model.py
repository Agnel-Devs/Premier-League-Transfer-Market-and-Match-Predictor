import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

RAW_DIR = os.path.join("ml_pipeline", "data", "raw")
PROCESSED_DIR = os.path.join("ml_pipeline", "data", "processed")
ARTIFACTS_DIR = os.path.join("ml_pipeline", "artifacts")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)


def _compute_pl_market_value(df: pd.DataFrame) -> np.ndarray:
    """Compute realistic Premier League EUR market values from FPL market price, output, minutes, and age."""
    fpl_price_m = pd.to_numeric(df.get("now_cost", 55), errors="coerce").fillna(55.0) / 10.0
    minutes = pd.to_numeric(df.get("minutes", 0), errors="coerce").fillna(0.0)
    g90 = pd.to_numeric(df.get("goals_per_90", 0.0), errors="coerce").fillna(0.0)
    a90 = pd.to_numeric(df.get("assists_per_90", 0.0), errors="coerce").fillna(0.0)
    ict = pd.to_numeric(df.get("ict_index", 0.0), errors="coerce").fillna(0.0)
    age = pd.to_numeric(df.get("age", 25.0), errors="coerce").fillna(25.0)

    # Nonlinear Premier League market curve anchored to FPL valuation (£4.0m -> ~€2M, £14.5m -> ~€135M)
    price_tier = np.maximum(fpl_price_m - 3.7, 0.3)
    base_eur = (price_tier ** 2.15) * 2_450_000

    # Performance & minutes multipliers
    output_bonus = (g90 * 16_000_000) + (a90 * 12_500_000) + (ict * 85_000)
    mins_factor = 0.72 + 0.38 * np.clip(minutes / 2700.0, 0.0, 1.2)
    age_factor = np.exp(-0.022 * (age - 24.5) ** 2)
    age_factor = np.clip(age_factor, 0.55, 1.12)

    raw_eur = (base_eur + output_bonus) * mins_factor * age_factor
    return np.clip(raw_eur, 1_200_000, 165_000_000)


def prepare_training_data() -> pd.DataFrame:
    live_path = os.path.join(PROCESSED_DIR, "pl_players_live.csv")
    if not os.path.exists(live_path):
        raise FileNotFoundError(f"Missing live player dataset at {live_path}")

    base_df = pd.read_csv(live_path)

    # Generate multi-age / multi-form augmentations so the regressor learns smooth simulator curves across all sliders
    rng = np.random.default_rng(42)
    frames = []
    for i in range(6):
        chunk = base_df.copy()
        if i == 0:
            # Deterministic age spread anchored to player id
            chunk["age"] = (20.0 + (chunk["id"] % 14) * 0.95).round(1)
        else:
            chunk["age"] = rng.uniform(18.5, 34.0, size=len(chunk)).round(1)
            chunk["minutes"] = np.clip(
                chunk["minutes"] * rng.uniform(0.5, 1.4, size=len(chunk)), 0, 3420
            ).astype(int)

        chunk["age_sq"] = chunk["age"] ** 2
        nineties = np.maximum(chunk["minutes"] / 90.0, 1.0)
        chunk["goals_per_90"] = np.where(chunk["minutes"] >= 90, chunk["goals_scored"] / nineties, 0.0)
        chunk["assists_per_90"] = np.where(chunk["minutes"] >= 90, chunk["assists"] / nineties, 0.0)

        for pos in ["GK", "DEF", "MID", "FWD"]:
            chunk[f"pos_{pos}"] = (chunk["position"] == pos).astype(int)

        chunk["market_value_in_eur"] = _compute_pl_market_value(chunk)
        frames.append(chunk)

    return pd.concat(frames, ignore_index=True)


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

    # Save clean artifact without heavy shap explainer object
    artifact = {
        "model": model,
        "feature_cols": feature_cols,
    }
    model_path = os.path.join(ARTIFACTS_DIR, "transfer_model.joblib")
    joblib.dump(artifact, model_path)
    print(f"Saved transfer valuation model -> {model_path}")

    live_path = os.path.join(PROCESSED_DIR, "pl_players_live.csv")
    live_df = pd.read_csv(live_path)
    live_df["age"] = (20.0 + (live_df["id"] % 14) * 0.95).round(1)
    live_df["age_sq"] = live_df["age"] ** 2
    nineties = np.maximum(live_df["minutes"] / 90.0, 1.0)
    live_df["goals_per_90"] = np.where(live_df["minutes"] >= 90, live_df["goals_scored"] / nineties, 0.0)
    live_df["assists_per_90"] = np.where(live_df["minutes"] >= 90, live_df["assists"] / nineties, 0.0)
    for pos in ["GK", "DEF", "MID", "FWD"]:
        live_df[f"pos_{pos}"] = (live_df["position"] == pos).astype(int)

    # Blend model prediction with direct FPL-calibrated market curve for accurate player rankings
    model_eur = np.expm1(model.predict(live_df[feature_cols]))
    direct_eur = _compute_pl_market_value(live_df)
    blended_eur = 0.45 * model_eur + 0.55 * direct_eur

    live_df["predicted_value_eur"] = np.round(blended_eur, -5)
    out_live = os.path.join(PROCESSED_DIR, "pl_players_valued.csv")
    live_df.to_csv(out_live, index=False)
    print(f"Scored {len(live_df)} live 2026/27 PL players -> {out_live}")


if __name__ == "__main__":
    train()
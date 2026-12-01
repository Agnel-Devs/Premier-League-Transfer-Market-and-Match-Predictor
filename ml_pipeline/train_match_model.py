import os
import json
import joblib
import numpy as np
import pandas as pd
from xgboost import XGBClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import log_loss, accuracy_score

DATA_PATH = os.path.join("ml_pipeline", "data", "processed", "pl_matches_combined.csv")
ARTIFACTS_DIR = os.path.join("ml_pipeline", "artifacts")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)


def build_rolling_features(df: pd.DataFrame, window: int = 5) -> tuple[pd.DataFrame, dict]:
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True).copy()
    df["match_id"] = df.index

    # Fill missing shot stats safely with median
    for col in ["HS", "AS", "HST", "AST"]:
        if col in df.columns:
            df[col] = df[col].fillna(df[col].median())

    # Convert wide match rows into long team-centric rows to compute rolling form
    home_rows = pd.DataFrame({
        "match_id": df["match_id"],
        "Date": df["Date"],
        "team": df["HomeTeam"],
        "is_home": 1,
        "gf": df["FTHG"],
        "ga": df["FTAG"],
        "sot_for": df["HST"],
        "sot_against": df["AST"],
        "pts": np.where(df["FTR"] == "H", 3, np.where(df["FTR"] == "D", 1, 0)),
    })
    away_rows = pd.DataFrame({
        "match_id": df["match_id"],
        "Date": df["Date"],
        "team": df["AwayTeam"],
        "is_home": 0,
        "gf": df["FTAG"],
        "ga": df["FTHG"],
        "sot_for": df["AST"],
        "sot_against": df["HST"],
        "pts": np.where(df["FTR"] == "A", 3, np.where(df["FTR"] == "D", 1, 0)),
    })

    team_logs = pd.concat([home_rows, away_rows], ignore_index=True)
    team_logs = team_logs.sort_values(["team", "Date", "match_id"]).reset_index(drop=True)

    # Shift(1) guarantees zero data leakage from the current match
    grouped = team_logs.groupby("team")
    team_logs["roll_gf"] = grouped["gf"].transform(lambda s: s.shift(1).rolling(window, min_periods=1).mean())
    team_logs["roll_ga"] = grouped["ga"].transform(lambda s: s.shift(1).rolling(window, min_periods=1).mean())
    team_logs["roll_sot_for"] = grouped["sot_for"].transform(lambda s: s.shift(1).rolling(window, min_periods=1).mean())
    team_logs["roll_sot_against"] = grouped["sot_against"].transform(lambda s: s.shift(1).rolling(window, min_periods=1).mean())
    team_logs["roll_pts"] = grouped["pts"].transform(lambda s: s.shift(1).rolling(window, min_periods=1).mean())
    team_logs["rest_days"] = grouped["Date"].diff().dt.days.fillna(7).clip(1, 21)

    # Capture latest 5-game form per team (including the latest played match) for live inference
    latest_team_stats = {}
    for team, grp in team_logs.groupby("team"):
        tail = grp.tail(window)
        recent_results = ["W" if p == 3 else ("D" if p == 1 else "L") for p in tail["pts"].tolist()]
        latest_team_stats[team] = {
            "roll_gf": round(float(tail["gf"].mean()), 3),
            "roll_ga": round(float(tail["ga"].mean()), 3),
            "roll_sot_for": round(float(tail["sot_for"].mean()), 3),
            "roll_sot_against": round(float(tail["sot_against"].mean()), 3),
            "roll_pts": round(float(tail["pts"].mean()), 3),
            "recent_form": recent_results,
        }

    home_feats = team_logs[team_logs["is_home"] == 1].set_index("match_id")
    away_feats = team_logs[team_logs["is_home"] == 0].set_index("match_id")

    feat_df = df[["match_id", "Season", "Date", "HomeTeam", "AwayTeam", "FTR"]].copy().set_index("match_id")
    for col in ["roll_gf", "roll_ga", "roll_sot_for", "roll_sot_against", "roll_pts", "rest_days"]:
        feat_df[f"home_{col}"] = home_feats[col]
        feat_df[f"away_{col}"] = away_feats[col]

    # Difference features give tree models strong relative matchup signal
    feat_df["diff_roll_pts"] = feat_df["home_roll_pts"] - feat_df["away_roll_pts"]
    feat_df["diff_roll_gf"] = feat_df["home_roll_gf"] - feat_df["away_roll_gf"]
    feat_df["diff_roll_ga"] = feat_df["home_roll_ga"] - feat_df["away_roll_ga"]
    feat_df["diff_sot"] = feat_df["home_roll_sot_for"] - feat_df["away_roll_sot_for"]

    feat_df = feat_df.dropna().reset_index(drop=True)
    return feat_df, latest_team_stats


def train():
    print("Loading combined Premier League match history...")
    raw_df = pd.read_csv(DATA_PATH)
    feat_df, latest_team_stats = build_rolling_features(raw_df, window=5)

    # Target encoding: 0 = Away Win (A), 1 = Draw (D), 2 = Home Win (H)
    target_map = {"A": 0, "D": 1, "H": 2}
    feat_df["target"] = feat_df["FTR"].map(target_map)

    feature_cols = [
        "home_roll_gf", "home_roll_ga", "home_roll_sot_for", "home_roll_sot_against", "home_roll_pts", "home_rest_days",
        "away_roll_gf", "away_roll_ga", "away_roll_sot_for", "away_roll_sot_against", "away_roll_pts", "away_rest_days",
        "diff_roll_pts", "diff_roll_gf", "diff_roll_ga", "diff_sot"
    ]

    # Time-based split: train on older 85% of matches, evaluate on most recent 15%
    split_idx = int(len(feat_df) * 0.85)
    train_df = feat_df.iloc[:split_idx]
    test_df = feat_df.iloc[split_idx:]

    X_train, y_train = train_df[feature_cols], train_df["target"]
    X_test, y_test = test_df[feature_cols], test_df["target"]

    base_xgb = XGBClassifier(
        n_estimators=200,
        max_depth=3,
        learning_rate=0.04,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="multi:softprob",
        num_class=3,
        random_state=42,
        eval_metric="mlogloss"
    )
    calibrated_model = CalibratedClassifierCV(base_xgb, method="isotonic", cv=3)
    calibrated_model.fit(X_train, y_train)

    probs = calibrated_model.predict_proba(X_test)
    preds = np.argmax(probs, axis=1)
    print(f"Validation Log-Loss : {log_loss(y_test, probs):.4f}")
    print(f"Validation Accuracy : {accuracy_score(y_test, preds) * 100:.2f}%")

    # Retrain on 100% of available data before exporting for production
    calibrated_model.fit(feat_df[feature_cols], feat_df["target"])

    artifact = {
        "model": calibrated_model,
        "feature_cols": feature_cols,
        "target_labels": {0: "Away Win", 1: "Draw", 2: "Home Win"}
    }
    model_path = os.path.join(ARTIFACTS_DIR, "match_model.joblib")
    joblib.dump(artifact, model_path)

    stats_path = os.path.join(ARTIFACTS_DIR, "team_latest_stats.json")
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(latest_team_stats, f, indent=2)

    print(f"Saved match model -> {model_path}")
    print(f"Saved latest team form stats -> {stats_path}")


if __name__ == "__main__":
    train()
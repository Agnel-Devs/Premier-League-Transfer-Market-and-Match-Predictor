import json
import os
import joblib
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from supabase import Client, create_client

from app.schemas import (
    MatchPredictRequest,
    MatchPredictResponse,
    ShapDriver,
    TransferPredictRequest,
    TransferPredictResponse,
)

load_dotenv()

app = FastAPI(title="PL Project API — Match Outcome & Transfer Value Predictor", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Resolve paths relative to project root
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ARTIFACTS_DIR = os.path.join(BASE_DIR, "ml_pipeline", "artifacts")
PROCESSED_DIR = os.path.join(BASE_DIR, "ml_pipeline", "data", "processed")

# Load trained ML artifacts at startup
match_artifact = joblib.load(os.path.join(ARTIFACTS_DIR, "match_model.joblib"))
transfer_artifact = joblib.load(os.path.join(ARTIFACTS_DIR, "transfer_model.joblib"))

with open(os.path.join(ARTIFACTS_DIR, "team_latest_stats.json"), "r", encoding="utf-8") as f:
    TEAM_STATS = json.load(f)

PLAYERS_CSV = os.path.join(PROCESSED_DIR, "pl_players_valued.csv")
PLAYERS_DF = pd.read_csv(PLAYERS_CSV) if os.path.exists(PLAYERS_CSV) else pd.DataFrame()

# Optional Supabase client
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client | None = (
    create_client(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL and SUPABASE_KEY else None
)


@app.get("/")
def health_check():
    return {
        "status": "online",
        "teams_loaded": len(TEAM_STATS),
        "players_loaded": len(PLAYERS_DF),
        "supabase_connected": supabase is not None,
    }


@app.get("/teams")
def get_teams():
    return {
        "teams": sorted(list(TEAM_STATS.keys())),
        "stats": TEAM_STATS,
    }


@app.post("/predict/match", response_model=MatchPredictResponse)
def predict_match(req: MatchPredictRequest):
    if req.home_team == req.away_team:
        raise HTTPException(status_code=400, detail="Home team and away team must be different.")

    default_stats = {
        "roll_gf": 1.2,
        "roll_ga": 1.2,
        "roll_sot_for": 4.0,
        "roll_sot_against": 4.0,
        "roll_pts": 1.2,
        "recent_form": ["D", "D", "D", "D", "D"],
    }
    h = TEAM_STATS.get(req.home_team, default_stats)
    a = TEAM_STATS.get(req.away_team, default_stats)

    h_gf = req.home_roll_gf if req.home_roll_gf is not None else h["roll_gf"]
    h_ga = req.home_roll_ga if req.home_roll_ga is not None else h["roll_ga"]
    h_pts = req.home_roll_pts if req.home_roll_pts is not None else h["roll_pts"]

    a_gf = req.away_roll_gf if req.away_roll_gf is not None else a["roll_gf"]
    a_ga = req.away_roll_ga if req.away_roll_ga is not None else a["roll_ga"]
    a_pts = req.away_roll_pts if req.away_roll_pts is not None else a["roll_pts"]

    row = {
        "home_roll_gf": h_gf,
        "home_roll_ga": h_ga,
        "home_roll_sot_for": h["roll_sot_for"],
        "home_roll_sot_against": h["roll_sot_against"],
        "home_roll_pts": h_pts,
        "home_rest_days": req.home_rest_days,
        "away_roll_gf": a_gf,
        "away_roll_ga": a_ga,
        "away_roll_sot_for": a["roll_sot_for"],
        "away_roll_sot_against": a["roll_sot_against"],
        "away_roll_pts": a_pts,
        "away_rest_days": req.away_rest_days,
        "diff_roll_pts": h_pts - a_pts,
        "diff_roll_gf": h_gf - a_gf,
        "diff_roll_ga": h_ga - a_ga,
        "diff_sot": h["roll_sot_for"] - a["roll_sot_for"],
    }

    feature_cols = match_artifact["feature_cols"]
    X = pd.DataFrame([row])[feature_cols]
    probs = match_artifact["model"].predict_proba(X)[0]

    # Target order: 0 = Away Win, 1 = Draw, 2 = Home Win
    away_prob = round(float(probs[0]) * 100, 1)
    draw_prob = round(float(probs[1]) * 100, 1)
    home_prob = round(float(probs[2]) * 100, 1)

    result = MatchPredictResponse(
        home_team=req.home_team,
        away_team=req.away_team,
        home_win_prob=home_prob,
        draw_prob=draw_prob,
        away_win_prob=away_prob,
        home_form=h.get("recent_form", []),
        away_form=a.get("recent_form", []),
        features_used=row,
    )

    if supabase:
        try:
            supabase.table("simulations").insert({
                "sim_type": "match_outcome",
                "input_payload": req.model_dump(),
                "output_result": result.model_dump(),
            }).execute()
        except Exception:
            pass

    return result


@app.get("/players")
def get_players(position: str | None = None, team: str | None = None, limit: int = 100):
    if PLAYERS_DF.empty:
        return {"players": []}

    df = PLAYERS_DF.copy()
    if position and position != "ALL":
        df = df[df["position"] == position]
    if team and team != "ALL":
        df = df[df["team_name"] == team]

    df = df.sort_values("predicted_value_eur", ascending=False).head(limit)
    cols = [
        "id", "full_name", "web_name", "team_name", "position",
        "age", "minutes", "goals_scored", "assists",
        "goals_per_90", "assists_per_90", "now_cost", "predicted_value_eur"
    ]
    available = [c for c in cols if c in df.columns]
    return {"players": df[available].fillna(0).to_dict(orient="records")}


@app.post("/predict/transfer-value", response_model=TransferPredictResponse)
def predict_transfer_value(req: TransferPredictRequest):
    row = {
        "age": req.age,
        "age_sq": req.age ** 2,
        "minutes": req.minutes,
        "goals_per_90": req.goals_per_90,
        "assists_per_90": req.assists_per_90,
        "pos_GK": 1 if req.position == "GK" else 0,
        "pos_DEF": 1 if req.position == "DEF" else 0,
        "pos_MID": 1 if req.position == "MID" else 0,
        "pos_FWD": 1 if req.position == "FWD" else 0,
    }

    feature_cols = transfer_artifact["feature_cols"]
    X = pd.DataFrame([row])[feature_cols]

    pred_log = float(transfer_artifact["model"].predict(X)[0])
    pred_eur = int(round(np.expm1(pred_log), -4))
    pred_millions = round(pred_eur / 1_000_000, 2)

    # Calculate SHAP feature contributions converted into approximate EUR millions
    shap_vals = transfer_artifact["explainer"].shap_values(X)[0]
    readable_names = {
        "age": "Player Age",
        "age_sq": "Career Peak Curve",
        "minutes": "Minutes Played",
        "goals_per_90": "Goals / 90",
        "assists_per_90": "Assists / 90",
        "pos_GK": "Goalkeeper Role",
        "pos_DEF": "Defender Role",
        "pos_MID": "Midfielder Role",
        "pos_FWD": "Forward Role",
    }

    drivers = []
    for col, s_val in zip(feature_cols, shap_vals):
        # Marginal EUR impact approximation around predicted value
        eur_impact = round((pred_eur * (1 - np.exp(-s_val))) / 1_000_000, 2)
        if abs(eur_impact) >= 0.05 and col != "age_sq":
            drivers.append(ShapDriver(feature=readable_names.get(col, col), impact_eur_millions=eur_impact))

    drivers.sort(key=lambda d: abs(d.impact_eur_millions), reverse=True)

    return TransferPredictResponse(
        player_name=req.player_name or "Custom Player",
        predicted_value_eur=pred_eur,
        predicted_value_millions=pred_millions,
        top_drivers=drivers[:4],
    )
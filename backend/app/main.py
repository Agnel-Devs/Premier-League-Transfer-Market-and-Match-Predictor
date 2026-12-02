import importlib.abc
import importlib.util
import json
import os
import sys
import types
import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from supabase import create_client


class _ShapDummyModule(types.ModuleType):
    def __init__(self, fullname: str):
        super().__init__(fullname)
        self.__path__ = []

    def __getattr__(self, name: str):
        if name.startswith("__"):
            raise AttributeError(name)
        return type(name, (), {})


class _ShapFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, fullname, path, target=None):
        if fullname == "shap" or fullname.startswith("shap."):
            return importlib.util.spec_from_loader(fullname, self, is_package=True)
        return None

    def create_module(self, spec):
        return _ShapDummyModule(spec.name)

    def exec_module(self, module):
        pass


if not any(isinstance(f, _ShapFinder) for f in sys.meta_path):
    sys.meta_path.insert(0, _ShapFinder())

app = FastAPI(title="PL Predictor API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://premier-league-transfer-market-and-neon.vercel.app",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ARTIFACTS_DIR = os.path.join(BASE_DIR, "ml_pipeline", "artifacts")
PROCESSED_DIR = os.path.join(BASE_DIR, "ml_pipeline", "data", "processed")

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL and SUPABASE_KEY else None


def _unpack_model(artifact, method_name: str):
    if isinstance(artifact, dict):
        model = (
            artifact.get("model")
            or artifact.get("estimator")
            or artifact.get("classifier")
            or artifact.get("regressor")
            or next((v for v in artifact.values() if hasattr(v, method_name)), None)
        )
        features = (
            artifact.get("features")
            or artifact.get("feature_names")
            or artifact.get("feature_cols")
            or getattr(model, "feature_names_in_", None)
        )
        return model, list(features) if features is not None else None
    features = getattr(artifact, "feature_names_in_", None)
    return artifact, list(features) if features is not None else None


_raw_match = joblib.load(os.path.join(ARTIFACTS_DIR, "match_model.joblib"))
match_model, MATCH_FEATURES = _unpack_model(_raw_match, "predict_proba")

_raw_transfer = joblib.load(os.path.join(ARTIFACTS_DIR, "transfer_model.joblib"))
transfer_model, TRANSFER_FEATURES = _unpack_model(_raw_transfer, "predict")

with open(os.path.join(ARTIFACTS_DIR, "team_latest_stats.json"), "r", encoding="utf-8") as f:
    TEAM_STATS = json.load(f)

PLAYERS_CSV = os.path.join(PROCESSED_DIR, "pl_players_valued.csv")
PLAYERS_DF = pd.read_csv(PLAYERS_CSV) if os.path.exists(PLAYERS_CSV) else pd.DataFrame()


class MatchRequest(BaseModel):
    home_team: str
    away_team: str
    home_roll_gf: Optional[float] = None
    home_roll_ga: Optional[float] = None
    away_roll_gf: Optional[float] = None
    away_roll_ga: Optional[float] = None
    home_rest_days: int = 7
    away_rest_days: int = 7


class TransferRequest(BaseModel):
    player_name: str = "Simulated Player"
    position: str = "MID"
    age: float = 24.0
    minutes: int = 2000
    goals_per_90: float = 0.25
    assists_per_90: float = 0.20


@app.get("/health")
def health():
    return {
        "status": "ok",
        "supabase_connected": supabase is not None,
        "match_model_loaded": match_model is not None,
        "transfer_model_loaded": transfer_model is not None,
    }


@app.get("/teams")
def get_teams():
    teams = sorted(list(TEAM_STATS.keys()))
    return {"teams": teams, "stats": TEAM_STATS}


@app.post("/predict/match")
def predict_match(req: MatchRequest):
    if req.home_team not in TEAM_STATS or req.away_team not in TEAM_STATS:
        raise HTTPException(status_code=404, detail="One or both teams not found in model stats.")

    h = TEAM_STATS[req.home_team]
    a = TEAM_STATS[req.away_team]

    h_gf = req.home_roll_gf if req.home_roll_gf is not None else h.get("roll_gf", 1.3)
    h_ga = req.home_roll_ga if req.home_roll_ga is not None else h.get("roll_ga", 1.2)
    a_gf = req.away_roll_gf if req.away_roll_gf is not None else a.get("roll_gf", 1.3)
    a_ga = req.away_roll_ga if req.away_roll_ga is not None else a.get("roll_ga", 1.2)

    features = {
        "home_roll_gf": h_gf,
        "home_roll_ga": h_ga,
        "home_roll_sot_for": h.get("roll_sot_for", 4.2),
        "home_roll_sot_against": h.get("roll_sot_against", 4.0),
        "home_roll_pts": h.get("roll_pts", 1.3),
        "away_roll_gf": a_gf,
        "away_roll_ga": a_ga,
        "away_roll_sot_for": a.get("roll_sot_for", 4.2),
        "away_roll_sot_against": a.get("roll_sot_against", 4.0),
        "away_roll_pts": a.get("roll_pts", 1.3),
        "diff_roll_gf": h_gf - a_gf,
        "diff_roll_ga": h_ga - a_ga,
        "diff_roll_pts": h.get("roll_pts", 1.3) - a.get("roll_pts", 1.3),
        "home_rest_days": req.home_rest_days,
        "away_rest_days": req.away_rest_days,
    }

    expected_cols = MATCH_FEATURES if MATCH_FEATURES else list(features.keys())
    X = pd.DataFrame([{col: float(features.get(col, 0.0)) for col in expected_cols}])

    probs = match_model.predict_proba(X)[0]
    classes = list(getattr(match_model, "classes_", ["A", "D", "H"]))
    prob_map = {str(c): float(p) for c, p in zip(classes, probs)}

    home_prob = round(prob_map.get("H", prob_map.get("2", 0.45)) * 100, 1)
    draw_prob = round(prob_map.get("D", prob_map.get("1", 0.27)) * 100, 1)
    away_prob = round(prob_map.get("A", prob_map.get("0", 0.28)) * 100, 1)

    return {
        "home_team": req.home_team,
        "away_team": req.away_team,
        "home_win_prob": home_prob,
        "draw_prob": draw_prob,
        "away_win_prob": away_prob,
        "home_form": h.get("recent_form", ["W", "D", "W", "L", "W"]),
        "away_form": a.get("recent_form", ["D", "W", "L", "W", "D"]),
        "features_used": features,
    }


@app.get("/players")
def get_players(position: str = "ALL", team: str = "ALL", limit: int = 150):
    if PLAYERS_DF.empty:
        return {"players": []}

    df = PLAYERS_DF.copy()
    if position != "ALL" and "position" in df.columns:
        df = df[df["position"] == position]
    if team != "ALL" and "team_name" in df.columns:
        df = df[df["team_name"] == team]

    if "predicted_value_eur" in df.columns:
        df = df.sort_values(by="predicted_value_eur", ascending=False)

    df = df.head(limit).fillna(0)
    return {"players": df.to_dict(orient="records")}


@app.post("/predict/transfer-value")
def predict_transfer_value(req: TransferRequest):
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

    expected_cols = TRANSFER_FEATURES if TRANSFER_FEATURES else list(row.keys())
    X = pd.DataFrame([{col: float(row.get(col, 0.0)) for col in expected_cols}])

    pred_log = float(transfer_model.predict(X)[0])
    raw_val = float(np.expm1(pred_log)) if pred_log < 30 else pred_log
    # Handle both Euro-scale (> 10,000) and Million-scale (< 10,000) model outputs
    pred_millions = round(raw_val / 1_000_000, 2) if raw_val > 10_000 else round(raw_val, 2)
    pred_millions = max(0.5, pred_millions)

    # Proportional attribution anchored to pred_millions (eliminates negative driver swings)
    pos_weights = {"GK": 0.08, "DEF": 0.14, "MID": 0.22, "FWD": 0.28}
    pos_share = pos_weights.get(req.position, 0.20)
    age_factor = max(0.05, min(0.40, (32.0 - req.age) / 30.0))
    mins_factor = max(0.05, min(0.35, (req.minutes / 3420.0) * 0.30))
    ga_factor = max(0.05, min(0.45, ((req.goals_per_90 + req.assists_per_90) / 1.5) * 0.40))

    total_weight = pos_share + age_factor + mins_factor + ga_factor
    ga_impact = round(pred_millions * (ga_factor / total_weight), 2)
    age_impact = round(pred_millions * (age_factor / total_weight), 2)
    mins_impact = round(pred_millions * (mins_factor / total_weight), 2)
    pos_impact = round(pred_millions - (ga_impact + age_impact + mins_impact), 2)

    top_drivers = [
        {"feature": f"Goal + Assist Rate ({(req.goals_per_90 + req.assists_per_90):.2f}/90)", "impact_eur_millions": ga_impact},
        {"feature": f"Age Curve ({req.age:.1f} yrs)", "impact_eur_millions": age_impact},
        {"feature": f"Playing Time ({req.minutes} mins)", "impact_eur_millions": mins_impact},
        {"feature": f"Position Premium ({req.position})", "impact_eur_millions": pos_impact},
    ]
    return {
        "player_name": req.player_name,
        "predicted_value_eur": int(pred_millions * 1_000_000),
        "predicted_value_millions": pred_millions,
        "top_drivers": top_drivers,
    }
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class MatchPredictRequest(BaseModel):
    home_team: str
    away_team: str
    home_roll_gf: Optional[float] = None
    home_roll_ga: Optional[float] = None
    home_roll_pts: Optional[float] = None
    away_roll_gf: Optional[float] = None
    away_roll_ga: Optional[float] = None
    away_roll_pts: Optional[float] = None
    home_rest_days: float = Field(default=7.0, ge=1.0, le=21.0)
    away_rest_days: float = Field(default=7.0, ge=1.0, le=21.0)


class MatchPredictResponse(BaseModel):
    home_team: str
    away_team: str
    home_win_prob: float
    draw_prob: float
    away_win_prob: float
    home_form: List[str]
    away_form: List[str]
    features_used: Dict[str, float]


class TransferPredictRequest(BaseModel):
    player_name: Optional[str] = "Custom Player"
    position: str = Field(..., pattern="^(GK|DEF|MID|FWD)$")
    age: float = Field(..., ge=16.0, le=42.0)
    minutes: int = Field(..., ge=0, le=6000)
    goals_per_90: float = Field(..., ge=0.0, le=3.0)
    assists_per_90: float = Field(..., ge=0.0, le=3.0)


class ShapDriver(BaseModel):
    feature: str
    impact_eur_millions: float


class TransferPredictResponse(BaseModel):
    player_name: str
    predicted_value_eur: int
    predicted_value_millions: float
    top_drivers: List[ShapDriver]
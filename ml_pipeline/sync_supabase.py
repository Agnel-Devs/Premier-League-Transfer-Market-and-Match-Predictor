import json
import os
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

ARTIFACTS_DIR = os.path.join("ml_pipeline", "artifacts")
PROCESSED_DIR = os.path.join("ml_pipeline", "data", "processed")


def get_supabase_client():
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError("Missing SUPABASE_URL or SUPABASE_KEY in .env file.")
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def sync_teams(supabase):
    stats_path = os.path.join(ARTIFACTS_DIR, "team_latest_stats.json")
    if not os.path.exists(stats_path):
        print(f"[SKIP] {stats_path} not found.")
        return

    with open(stats_path, "r", encoding="utf-8") as f:
        team_stats = json.load(f)

    rows = []
    for team_name, s in team_stats.items():
        rows.append({
            "name": team_name,
            "roll_gf": float(s.get("roll_gf", 1.2)),
            "roll_ga": float(s.get("roll_ga", 1.2)),
            "roll_sot_for": float(s.get("roll_sot_for", 4.0)),
            "roll_sot_against": float(s.get("roll_sot_against", 4.0)),
            "roll_pts": float(s.get("roll_pts", 1.2)),
            "recent_form": s.get("recent_form", []),
        })

    supabase.table("teams").upsert(rows, on_conflict="name").execute()
    print(f"[OK] Synced {len(rows)} teams to Supabase 'teams' table.")


def sync_players(supabase):
    players_path = os.path.join(PROCESSED_DIR, "pl_players_valued.csv")
    if not os.path.exists(players_path):
        print(f"[SKIP] {players_path} not found.")
        return

    df = pd.read_csv(players_path)
    records = []
    for _, row in df.iterrows():
        records.append({
            "id": int(row["id"]),
            "full_name": str(row.get("full_name", "")),
            "web_name": str(row.get("web_name", "")),
            "team_name": str(row.get("team_name", "")),
            "position": str(row.get("position", "MID")),
            "age": float(row.get("age", 25.0)),
            "minutes": int(row.get("minutes", 0)),
            "goals_scored": int(row.get("goals_scored", 0)),
            "assists": int(row.get("assists", 0)),
            "expected_goals": float(row.get("expected_goals", 0.0)),
            "expected_assists": float(row.get("expected_assists", 0.0)),
            "now_cost": int(row.get("now_cost", 50)),
            "predicted_value_eur": int(row.get("predicted_value_eur", 0)),
        })

    # Upsert in batches of 200 to stay well within free-tier payload limits
    batch_size = 200
    for i in range(0, len(records), batch_size):
        batch = records[i : i + batch_size]
        supabase.table("players").upsert(batch, on_conflict="id").execute()

    print(f"[OK] Synced {len(records)} scored 2026/27 players to Supabase 'players' table.")


def sync_recent_matches(supabase, limit: int = 380):
    matches_path = os.path.join(PROCESSED_DIR, "pl_matches_combined.csv")
    if not os.path.exists(matches_path):
        print(f"[SKIP] {matches_path} not found.")
        return

    df = pd.read_csv(matches_path).tail(limit)
    rows = []
    for _, row in df.iterrows():
        rows.append({
            "season": str(row["Season"]),
            "match_date": str(row["Date"])[:10],
            "home_team": str(row["HomeTeam"]),
            "away_team": str(row["AwayTeam"]),
            "home_goals": int(row["FTHG"]) if pd.notna(row.get("FTHG")) else None,
            "away_goals": int(row["FTAG"]) if pd.notna(row.get("FTAG")) else None,
            "result": str(row["FTR"]) if pd.notna(row.get("FTR")) else None,
        })

    # Deduplicate on (match_date, home_team, away_team)
    unique_rows = list({(r["match_date"], r["home_team"], r["away_team"]): r for r in rows}.values())
    supabase.table("matches").upsert(unique_rows, on_conflict="match_date,home_team,away_team").execute()
    print(f"[OK] Synced {len(unique_rows)} recent matches to Supabase 'matches' table.")


if __name__ == "__main__":
    client = get_supabase_client()
    sync_teams(client)
    sync_players(client)
    sync_recent_matches(client)
    print("Supabase data sync complete!")
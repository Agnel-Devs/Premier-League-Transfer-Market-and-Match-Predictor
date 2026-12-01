import os
import requests
import pandas as pd

RAW_DIR = os.path.join("ml_pipeline", "data", "raw")
PROCESSED_DIR = os.path.join("ml_pipeline", "data", "processed")
os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(PROCESSED_DIR, exist_ok=True)

# Canonical team name mapping across football-data.co.uk and FPL API
TEAM_NAME_MAP = {
    "Man United": "Manchester United",
    "Man Utd": "Manchester United",
    "Man City": "Manchester City",
    "Nott'm Forest": "Nottingham Forest",
    "Sheffield United": "Sheffield Utd",
    "Spurs": "Tottenham",
    "Tottenham Hotspur": "Tottenham",
    "Newcastle": "Newcastle United",
    "Newcastle Utd": "Newcastle United",
    "West Ham": "West Ham United",
    "Wolves": "Wolverhampton Wanderers",
    "Brighton": "Brighton & Hove Albion",
    "Leicester": "Leicester City",
    "Leeds": "Leeds United",
    "Norwich": "Norwich City",
    "Ipswich": "Ipswich Town",
    "Luton": "Luton Town",
}

SEASONS = ["2021", "2122", "2223", "2324", "2425", "2526", "2627"]

CORE_MATCH_COLS = [
    "Season", "Date", "HomeTeam", "AwayTeam",
    "FTHG", "FTAG", "FTR",          # Full-time goals & result (H/D/A)
    "HS", "AS", "HST", "AST",       # Shots & Shots on Target
    "HC", "AC", "HF", "AF",         # Corners & Fouls
    "HY", "AY", "HR", "AR",         # Yellow & Red Cards
    "B365H", "B365D", "B365A"       # Closing odds (strong baseline signal)
]


def normalize_team(name: str) -> str:
    if not isinstance(name, str):
        return name
    cleaned = name.strip()
    return TEAM_NAME_MAP.get(cleaned, cleaned)


def download_match_history() -> pd.DataFrame:
    print("Downloading historical Premier League CSVs from football-data.co.uk...")
    frames = []

    for season in SEASONS:
        url = f"https://www.football-data.co.uk/mmz4281/{season}/E0.csv"
        try:
            df = pd.read_csv(url, encoding="latin1")
            df["Season"] = season
            available_cols = [c for c in CORE_MATCH_COLS if c in df.columns]
            df = df[available_cols].dropna(subset=["HomeTeam", "AwayTeam", "FTR"])

            df["HomeTeam"] = df["HomeTeam"].apply(normalize_team)
            df["AwayTeam"] = df["AwayTeam"].apply(normalize_team)
            df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
            df = df.dropna(subset=["Date"])

            raw_path = os.path.join(RAW_DIR, f"E0_{season}.csv")
            df.to_csv(raw_path, index=False)
            frames.append(df)
            print(f"  [OK] Season {season}: {len(df)} matches")
        except Exception as exc:
            print(f"  [SKIP] Season {season} unavailable ({exc})")

    combined = pd.concat(frames, ignore_index=True).sort_values("Date").reset_index(drop=True)
    out_path = os.path.join(PROCESSED_DIR, "pl_matches_combined.csv")
    combined.to_csv(out_path, index=False)
    print(f"Saved {len(combined)} total historical matches -> {out_path}\n")
    return combined


def download_fpl_players() -> pd.DataFrame:
    print("Fetching live Premier League player stats from FPL API...")
    url = "https://fantasy.premierleague.com/api/bootstrap-static/"
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    payload = resp.json()

    teams_lookup = {t["id"]: normalize_team(t["name"]) for t in payload["teams"]}
    pos_lookup = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

    players_df = pd.DataFrame(payload["elements"])
    players_df["team_name"] = players_df["team"].map(teams_lookup)
    players_df["position"] = players_df["element_type"].map(pos_lookup)
    players_df["full_name"] = players_df["first_name"] + " " + players_df["second_name"]

    keep_cols = [
        "id", "full_name", "web_name", "team_name", "position",
        "minutes", "goals_scored", "assists", "clean_sheets",
        "goals_conceded", "yellow_cards", "red_cards",
        "expected_goals", "expected_assists", "expected_goal_involvements",
        "ict_index", "influence", "creativity", "threat",
        "now_cost", "selected_by_percent", "status"
    ]
    available_cols = [c for c in keep_cols if c in players_df.columns]
    cleaned_players = players_df[available_cols].copy()

    numeric_cols = [
        "expected_goals", "expected_assists", "expected_goal_involvements",
        "ict_index", "influence", "creativity", "threat", "selected_by_percent"
    ]
    for col in numeric_cols:
        if col in cleaned_players.columns:
            cleaned_players[col] = pd.to_numeric(cleaned_players[col], errors="coerce").fillna(0.0)

    out_path = os.path.join(PROCESSED_DIR, "pl_players_live.csv")
    cleaned_players.to_csv(out_path, index=False)
    print(f"Saved {len(cleaned_players)} player records -> {out_path}\n")
    return cleaned_players


if __name__ == "__main__":
    download_match_history()
    download_fpl_players()
    print("Phase 1 data ingestion complete!")
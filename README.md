# Premier League Match & Transfer Market Predictor

A full-stack machine learning web application that forecasts Premier League match outcomes and estimates player fair market valuations (`€M`) with interactive feature-driver breakdowns.

* **Live Frontend (Vercel):** [premier-league-transfer-market-and-neon.vercel.app](https://premier-league-transfer-market-and-neon.vercel.app)
* **Backend API (Render):** [pl-predictor-api-t63n.onrender.com/docs](https://pl-predictor-api-t63n.onrender.com/docs)

---

## Key Features

### 1. Match Outcome Predictor
* Predicts **Home Win**, **Draw**, and **Away Win** probabilities for any Premier League fixture.
* Incorporates rolling team attacking/defensive form (`roll_gf`, `roll_ga`, shots on target, recent points) and squad rest days (`home_rest_days`, `away_rest_days`).
* Displays recent 5-match form indicators alongside live probability distributions.

### 2. Transfer Valuation Simulator & 2026/27 Player Market
* **Interactive Simulator:** Adjust **Position** (`GK`, `DEF`, `MID`, `FWD`), **Age**, **Minutes Played**, **Goals / 90**, and **Assists / 90** to estimate fair market value in `€M` using a log-transformed Gradient Boosting Regressor.
* **Valuation Driver Breakdown:** Decomposes predicted market values across per-90 goal/assist output, age curve, playing time, and positional premium.
* **2026/27 Player Valuations Table:** Searchable and position-filterable rankings across 675 Premier League players (`pl_players_valued.csv`).

### 3. Automated Weekly Data & Valuation Sync
* Configured with a GitHub Actions workflow (`.github/workflows/update_pl_data.yml`) to fetch updated Premier League player metrics, re-score valuations, and trigger automatic Render redeployments.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React, Vite, Tailwind CSS (Deployed on Vercel) |
| **Backend API** | FastAPI, Uvicorn, Pydantic, Python 3.11 (Deployed on Render) |
| **Machine Learning** | scikit-learn, XGBoost, GradientBoostingRegressor, NumPy, Pandas, Joblib |
| **Database & Automation** | Supabase, GitHub Actions |

---

## Project Structure

```text
Premier-League-Transfer-Market-and-Match-Predictor/
├── backend/
│   ├── app/
│   │   └── main.py                  # FastAPI endpoints, model unpacking & inference
│   └── requirements.txt             # Production dependencies (optimized for 512 MB RAM)
├── frontend/                        # React + Vite web interface
├── ml_pipeline/
│   ├── artifacts/
│   │   ├── match_model.joblib       # Trained match outcome classifier bundle
│   │   ├── transfer_model.joblib    # Trained player market value regressor bundle
│   │   └── team_latest_stats.json   # Current club rolling form metrics
│   ├── data/
│   │   └── processed/
│   │       └── pl_players_valued.csv # Scored 2026/27 PL player valuations
│   ├── train_match_model.py         # Match model training script
│   └── train_transfer_model.py      # Transfer valuation training & scoring script
└── .github/workflows/
    └── update_pl_data.yml           # Weekly automated data sync workflow

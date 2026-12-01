import { useEffect, useState } from "react";
import { Sliders, RotateCcw, Trophy } from "lucide-react";
import { fetchTeams, predictMatch } from "../lib/api";
import TeamCrest from "./TeamCrest";

function FormBadge({ result }) {
  const styles = {
    W: "bg-emerald-500/20 text-emerald-400 border-emerald-500/40",
    D: "bg-amber-500/20 text-amber-400 border-amber-500/40",
    L: "bg-rose-500/20 text-rose-400 border-rose-500/40",
  };
  return (
    <span
      className={`inline-flex items-center justify-center w-6 h-6 text-xs font-bold rounded border ${
        styles[result] || "bg-slate-800 text-slate-400 border-slate-700"
      }`}
    >
      {result}
    </span>
  );
}

export default function MatchPredictor() {
  const [teams, setTeams] = useState([]);
  const [teamStats, setTeamStats] = useState({});
  const [homeTeam, setHomeTeam] = useState("Arsenal");
  const [awayTeam, setAwayTeam] = useState("Manchester United");

  // Optional "What-If" overrides
  const [showSliders, setShowSliders] = useState(false);
  const [homeGf, setHomeGf] = useState(1.8);
  const [homeGa, setHomeGa] = useState(0.9);
  const [awayGf, setAwayGf] = useState(1.5);
  const [awayGa, setAwayGa] = useState(1.2);
  const [homeRest, setHomeRest] = useState(7);
  const [awayRest, setAwayRest] = useState(7);

  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchTeams()
      .then((data) => {
        setTeams(data.teams || []);
        setTeamStats(data.stats || {});
        if (data.teams?.length >= 2) {
          const defaultHome = data.teams.includes("Arsenal") ? "Arsenal" : data.teams[0];
          const defaultAway = data.teams.includes("Manchester United")
            ? "Manchester United"
            : data.teams[1];
          setHomeTeam(defaultHome);
          setAwayTeam(defaultAway);
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  // Sync slider defaults whenever selected teams change
  useEffect(() => {
    if (teamStats[homeTeam]) {
      setHomeGf(teamStats[homeTeam].roll_gf);
      setHomeGa(teamStats[homeTeam].roll_ga);
    }
    if (teamStats[awayTeam]) {
      setAwayGf(teamStats[awayTeam].roll_gf);
      setAwayGa(teamStats[awayTeam].roll_ga);
    }
  }, [homeTeam, awayTeam, teamStats]);

  // Run prediction automatically when inputs change
  useEffect(() => {
    if (!homeTeam || !awayTeam || homeTeam === awayTeam) return;
    const timer = setTimeout(() => {
      setLoading(true);
      setError("");
      predictMatch({
        home_team: homeTeam,
        away_team: awayTeam,
        home_roll_gf: showSliders ? Number(homeGf) : null,
        home_roll_ga: showSliders ? Number(homeGa) : null,
        away_roll_gf: showSliders ? Number(awayGf) : null,
        away_roll_ga: showSliders ? Number(awayGa) : null,
        home_rest_days: Number(homeRest),
        away_rest_days: Number(awayRest),
      })
        .then(setPrediction)
        .catch((err) => setError(err.message))
        .finally(() => setLoading(false));
    }, 200);

    return () => clearTimeout(timer);
  }, [homeTeam, awayTeam, showSliders, homeGf, homeGa, awayGf, awayGa, homeRest, awayRest]);

  const resetDefaults = () => {
    if (teamStats[homeTeam]) {
      setHomeGf(teamStats[homeTeam].roll_gf);
      setHomeGa(teamStats[homeTeam].roll_ga);
    }
    if (teamStats[awayTeam]) {
      setAwayGf(teamStats[awayTeam].roll_gf);
      setAwayGa(teamStats[awayTeam].roll_ga);
    }
    setHomeRest(7);
    setAwayRest(7);
  };

  return (
    <div className="space-y-6">
      {/* Team Selector Card */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
          <div>
            <h2 className="text-xl font-bold text-white flex items-center gap-2">
              <Trophy className="w-5 h-5 text-emerald-400" />
              Matchday Outcome Simulator
            </h2>
            <p className="text-sm text-slate-400">
              Calibrated XGBoost model powered by rolling 5-match form & shot metrics
            </p>
          </div>
          <button
            onClick={() => setShowSliders(!showSliders)}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border transition ${
              showSliders
                ? "bg-emerald-500/20 border-emerald-500 text-emerald-300"
                : "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-750"
            }`}
          >
            <Sliders className="w-4 h-4" />
            {showSliders ? "Hide What-If Sliders" : "Tune Form & Rest Sliders"}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-center">
          {/* Home Team */}
          <div className="fixture-side fixture-home bg-slate-950/70 border border-slate-800 rounded-xl p-4">
            <label className="block text-xs uppercase tracking-wider text-emerald-400 font-semibold mb-2">
              Home Team
            </label>
            <div className="team-select-layout">
              <TeamCrest key={homeTeam} team={homeTeam} />
              <select
                value={homeTeam}
                onChange={(e) => setHomeTeam(e.target.value)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2.5 text-white font-medium focus:outline-none focus:border-emerald-500"
                aria-label="Select home team"
              >
                {teams.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            {prediction && (
              <div className="mt-3 flex items-center gap-1.5">
                <span className="text-xs text-slate-400 mr-1">Last 5:</span>
                {prediction.home_form.map((r, i) => (
                  <FormBadge key={i} result={r} />
                ))}
              </div>
            )}
          </div>

          {/* VS Divider */}
          <div className="fixture-divider text-center py-2">
            <span className="fixture-vs inline-block px-4 py-1.5 rounded-full bg-slate-800 border border-slate-700 text-xs font-bold tracking-widest text-slate-300">
              V
            </span>
          </div>

          {/* Away Team */}
          <div className="fixture-side fixture-away bg-slate-950/70 border border-slate-800 rounded-xl p-4">
            <label className="block text-xs uppercase tracking-wider text-sky-400 font-semibold mb-2">
              Away Team
            </label>
            <div className="team-select-layout">
              <TeamCrest key={awayTeam} team={awayTeam} />
              <select
                value={awayTeam}
                onChange={(e) => setAwayTeam(e.target.value)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2.5 text-white font-medium focus:outline-none focus:border-sky-500"
                aria-label="Select away team"
              >
                {teams.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            {prediction && (
              <div className="mt-3 flex items-center gap-1.5">
                <span className="text-xs text-slate-400 mr-1">Last 5:</span>
                {prediction.away_form.map((r, i) => (
                  <FormBadge key={i} result={r} />
                ))}
              </div>
            )}
          </div>
        </div>

        {homeTeam === awayTeam && (
          <p className="mt-4 text-sm text-rose-400">
            Please select two different teams to simulate a fixture.
          </p>
        )}
        {error && <p className="mt-4 text-sm text-rose-400">{error}</p>}

        {/* Probability Output Bar */}
        {prediction && homeTeam !== awayTeam && (
          <div className="mt-8 pt-6 border-t border-slate-800">
            <div className="flex justify-between text-sm font-semibold mb-2">
              <span className="text-emerald-400">
                {prediction.home_team} ({prediction.home_win_prob}%)
              </span>
              <span className="text-slate-300">Draw ({prediction.draw_prob}%)</span>
              <span className="text-sky-400">
                {prediction.away_team} ({prediction.away_win_prob}%)
              </span>
            </div>

            <div className="w-full h-5 rounded-full overflow-hidden flex bg-slate-800 p-0.5 gap-0.5">
              <div
                style={{ width: `${prediction.home_win_prob}%` }}
                className="bg-emerald-500 h-full rounded-l-full transition-all duration-300"
              />
              <div
                style={{ width: `${prediction.draw_prob}%` }}
                className="bg-slate-500 h-full transition-all duration-300"
              />
              <div
                style={{ width: `${prediction.away_win_prob}%` }}
                className="bg-sky-500 h-full rounded-r-full transition-all duration-300"
              />
            </div>

            <div className="mt-3 flex justify-between text-xs text-slate-400">
              <span>{loading ? "Recalculating probabilities..." : "Calibrated probability output"}</span>
              <span>
                Rolling xG/GF Diff: {prediction.features_used.diff_roll_gf?.toFixed(2)} | Pts Diff:{" "}
                {prediction.features_used.diff_roll_pts?.toFixed(2)}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Expandable What-If Sliders */}
      {showSliders && (
        <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-semibold text-white">
              What-If Scenario Overrides (5-Match Rolling Averages)
            </h3>
            <button
              onClick={resetDefaults}
              className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Reset to Actual Form
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-4 bg-slate-950/60 p-4 rounded-xl border border-slate-800">
              <p className="text-sm font-semibold text-emerald-400">{homeTeam} Parameters</p>
              <div>
                <div className="flex justify-between text-xs text-slate-300 mb-1">
                  <span>Goals Scored / Game</span>
                  <span>{Number(homeGf).toFixed(2)}</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="4"
                  step="0.1"
                  value={homeGf}
                  onChange={(e) => setHomeGf(e.target.value)}
                  className="w-full accent-emerald-500"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs text-slate-300 mb-1">
                  <span>Goals Conceded / Game</span>
                  <span>{Number(homeGa).toFixed(2)}</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="4"
                  step="0.1"
                  value={homeGa}
                  onChange={(e) => setHomeGa(e.target.value)}
                  className="w-full accent-emerald-500"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs text-slate-300 mb-1">
                  <span>Rest Days Before Match</span>
                  <span>{homeRest} days</span>
                </div>
                <input
                  type="range"
                  min="2"
                  max="14"
                  step="1"
                  value={homeRest}
                  onChange={(e) => setHomeRest(e.target.value)}
                  className="w-full accent-emerald-500"
                />
              </div>
            </div>

            <div className="space-y-4 bg-slate-950/60 p-4 rounded-xl border border-slate-800">
              <p className="text-sm font-semibold text-sky-400">{awayTeam} Parameters</p>
              <div>
                <div className="flex justify-between text-xs text-slate-300 mb-1">
                  <span>Goals Scored / Game</span>
                  <span>{Number(awayGf).toFixed(2)}</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="4"
                  step="0.1"
                  value={awayGf}
                  onChange={(e) => setAwayGf(e.target.value)}
                  className="w-full accent-sky-500"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs text-slate-300 mb-1">
                  <span>Goals Conceded / Game</span>
                  <span>{Number(awayGa).toFixed(2)}</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="4"
                  step="0.1"
                  value={awayGa}
                  onChange={(e) => setAwayGa(e.target.value)}
                  className="w-full accent-sky-500"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs text-slate-300 mb-1">
                  <span>Rest Days Before Match</span>
                  <span>{awayRest} days</span>
                </div>
                <input
                  type="range"
                  min="2"
                  max="14"
                  step="1"
                  value={awayRest}
                  onChange={(e) => setAwayRest(e.target.value)}
                  className="w-full accent-sky-500"
                />
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
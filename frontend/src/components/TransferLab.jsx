import { useEffect, useState } from "react";
import { BadgeEuro, Search, Sparkles } from "lucide-react";
import { fetchPlayers, predictTransferValue } from "../lib/api";

export default function TransferLab() {
  const [players, setPlayers] = useState([]);
  const [posFilter, setPosFilter] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");

  // Simulator state
  const [playerName, setPlayerName] = useState("Breakout PL Forward");
  const [position, setPosition] = useState("FWD");
  const [age, setAge] = useState(22.5);
  const [minutes, setMinutes] = useState(2400);
  const [goalsPer90, setGoalsPer90] = useState(0.55);
  const [assistsPer90, setAssistsPer90] = useState(0.3);

  const [simResult, setSimResult] = useState(null);

  useEffect(() => {
    fetchPlayers(posFilter, "ALL", 200)
      .then((data) => setPlayers(data.players || []))
      .catch(() => {});
  }, [posFilter]);

  useEffect(() => {
    const timer = setTimeout(() => {
      predictTransferValue({
        player_name: playerName,
        position,
        age: Number(age),
        minutes: Number(minutes),
        goals_per_90: Number(goalsPer90),
        assists_per_90: Number(assistsPer90),
      })
        .then(setSimResult)
        .catch(() => {});
    }, 180);

    return () => clearTimeout(timer);
  }, [playerName, position, age, minutes, goalsPer90, assistsPer90]);

  const loadPlayerIntoSimulator = (p) => {
    setPlayerName(p.full_name || p.web_name);
    setPosition(p.position || "MID");
    setAge(Number(p.age || 25));
    setMinutes(Number(p.minutes || 1500));
    setGoalsPer90(Number((p.goals_per_90 || 0).toFixed(2)));
    setAssistsPer90(Number((p.assists_per_90 || 0).toFixed(2)));
  };

  const filteredPlayers = players.filter((p) =>
    `${p.full_name} ${p.team_name}`.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Top Section: Interactive Valuation Simulator + SHAP Drivers */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-slate-900/90 border border-slate-800 rounded-2xl p-6 shadow-xl">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-xl font-bold text-white flex items-center gap-2">
                <BadgeEuro className="w-5 h-5 text-amber-400" />
                Transfer Valuation Simulator
              </h2>
              <p className="text-sm text-slate-400">
                Adjust age, role, and per-90 output (or click any player below to inspect)
              </p>
            </div>
            <span className="px-3 py-1 rounded-full bg-amber-500/10 border border-amber-500/30 text-xs font-medium text-amber-300">
              {playerName}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div>
              <label className="block text-xs text-slate-400 mb-1.5">Position</label>
              <div className="grid grid-cols-4 gap-2">
                {["GK", "DEF", "MID", "FWD"].map((pos) => (
                  <button
                    key={pos}
                    onClick={() => setPosition(pos)}
                    className={`py-2 rounded-lg text-xs font-bold border transition ${
                      position === pos
                        ? "bg-amber-500 text-slate-950 border-amber-400"
                        : "bg-slate-950 text-slate-300 border-slate-800 hover:border-slate-700"
                    }`}
                  >
                    {pos}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs text-slate-300 mb-1.5">
                <span>Age</span>
                <span className="font-semibold text-amber-400">{Number(age).toFixed(1)} yrs</span>
              </div>
              <input
                type="range"
                min="17"
                max="38"
                step="0.5"
                value={age}
                onChange={(e) => setAge(e.target.value)}
                className="w-full accent-amber-400"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs text-slate-300 mb-1.5">
                <span>Minutes Played</span>
                <span className="font-semibold text-white">{minutes} mins</span>
              </div>
              <input
                type="range"
                min="0"
                max="4500"
                step="90"
                value={minutes}
                onChange={(e) => setMinutes(e.target.value)}
                className="w-full accent-amber-400"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs text-slate-300 mb-1.5">
                <span>Goals / 90</span>
                <span className="font-semibold text-emerald-400">{Number(goalsPer90).toFixed(2)}</span>
              </div>
              <input
                type="range"
                min="0"
                max="1.5"
                step="0.05"
                value={goalsPer90}
                onChange={(e) => setGoalsPer90(e.target.value)}
                className="w-full accent-emerald-400"
              />
            </div>

            <div className="sm:col-span-2">
              <div className="flex justify-between text-xs text-slate-300 mb-1.5">
                <span>Assists / 90</span>
                <span className="font-semibold text-sky-400">{Number(assistsPer90).toFixed(2)}</span>
              </div>
              <input
                type="range"
                min="0"
                max="1.2"
                step="0.05"
                value={assistsPer90}
                onChange={(e) => setAssistsPer90(e.target.value)}
                className="w-full accent-sky-400"
              />
            </div>
          </div>
        </div>

        {/* Predicted Euro Output & SHAP Drivers Card */}
        <div className="bg-gradient-to-br from-slate-900 to-slate-950 border border-slate-800 rounded-2xl p-6 flex flex-col justify-between shadow-xl">
          <div>
            <span className="text-xs uppercase tracking-wider text-slate-400 font-semibold">
              Estimated Fair Market Value
            </span>
            <div className="mt-2 text-4xl font-extrabold text-amber-400">
              €{simResult ? simResult.predicted_value_millions.toFixed(2) : "--"}M
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Log-transformed Gradient Boosting Regressor
            </p>

            <div className="mt-6">
              <h4 className="text-xs uppercase tracking-wider text-slate-400 font-semibold flex items-center gap-1.5 mb-3">
                <Sparkles className="w-3.5 h-3.5 text-amber-400" />
                Top SHAP Valuation Drivers
              </h4>
              <div className="space-y-2">
                {simResult?.top_drivers?.map((d, idx) => {
                  const positive = d.impact_eur_millions >= 0;
                  return (
                    <div
                      key={idx}
                      className="flex items-center justify-between text-xs bg-slate-900/90 border border-slate-800 px-3 py-2 rounded-lg"
                    >
                      <span className="text-slate-300">{d.feature}</span>
                      <span
                        className={`font-bold ${
                          positive ? "text-emerald-400" : "text-rose-400"
                        }`}
                      >
                        {positive ? "+" : ""}€{d.impact_eur_millions.toFixed(2)}M
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Section: Searchable 2026/27 PL Player Valuation Table */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
          <h3 className="text-lg font-bold text-white">2026/27 Premier League Player Valuations</h3>

          <div className="flex flex-wrap items-center gap-3">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                placeholder="Search player or club..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded-lg pl-9 pr-3 py-1.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-amber-400"
              />
            </div>

            <div className="flex gap-1 bg-slate-950 p-1 rounded-lg border border-slate-800">
              {["ALL", "GK", "DEF", "MID", "FWD"].map((pos) => (
                <button
                  key={pos}
                  onClick={() => setPosFilter(pos)}
                  className={`px-2.5 py-1 rounded text-xs font-semibold transition ${
                    posFilter === pos
                      ? "bg-slate-800 text-white"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  {pos}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-800 text-xs uppercase text-slate-400">
                <th className="py-3 px-3">Player</th>
                <th className="py-3 px-3">Club</th>
                <th className="py-3 px-3">Pos</th>
                <th className="py-3 px-3">Mins</th>
                <th className="py-3 px-3">G / A</th>
                <th className="py-3 px-3 text-right">Predicted Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 text-sm">
              {filteredPlayers.slice(0, 30).map((p) => (
                <tr
                  key={p.id}
                  onClick={() => loadPlayerIntoSimulator(p)}
                  className="hover:bg-slate-800/50 cursor-pointer transition"
                >
                  <td className="py-3 px-3 font-medium text-white">{p.full_name}</td>
                  <td className="py-3 px-3 text-slate-400">{p.team_name}</td>
                  <td className="py-3 px-3">
                    <span className="px-2 py-0.5 text-xs font-semibold rounded bg-slate-800 text-slate-300">
                      {p.position}
                    </span>
                  </td>
                  <td className="py-3 px-3 text-slate-300">{p.minutes}</td>
                  <td className="py-3 px-3 text-slate-300">
                    {p.goals_scored}G / {p.assists}A
                  </td>
                  <td className="py-3 px-3 text-right font-bold text-amber-400">
                    €{(p.predicted_value_eur / 1_000_000).toFixed(2)}M
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
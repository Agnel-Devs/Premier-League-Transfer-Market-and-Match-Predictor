import { useState } from "react";
import { Activity, BadgeEuro } from "lucide-react";
import MatchPredictor from "./components/MatchPredictor";
import TransferLab from "./components/TransferLab";

export default function App() {
  const [activeTab, setActiveTab] = useState("match");

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100">
      {/* Top Navbar */}
      <header className="border-b border-slate-800/80 bg-slate-950/80 backdrop-blur sticky top-0 z-20">
        <div className="max-w-6xl mx-auto px-4 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-emerald-500 to-sky-500 flex items-center justify-center font-black text-slate-950 text-sm">
              PL
            </div>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight text-white">
                PL Intelligence Hub
              </h1>
              <p className="text-xs text-slate-400">
                Match Outcome & Transfer Market Predictor
              </p>
            </div>
          </div>

          <nav className="flex gap-2 bg-slate-900 p-1 rounded-xl border border-slate-800">
            <button
              onClick={() => setActiveTab("match")}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition ${
                activeTab === "match"
                  ? "bg-emerald-500 text-slate-950 shadow"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              <Activity className="w-4 h-4" />
              Matchday Predictor
            </button>
            <button
              onClick={() => setActiveTab("transfer")}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition ${
                activeTab === "transfer"
                  ? "bg-amber-400 text-slate-950 shadow"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              <BadgeEuro className="w-4 h-4" />
              Transfer Value Lab
            </button>
          </nav>
        </div>
      </header>

      {/* Main Workspace */}
      <main className="max-w-6xl mx-auto px-4 py-8">
        {activeTab === "match" ? <MatchPredictor /> : <TransferLab />}
      </main>
    </div>
  );
}
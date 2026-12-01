import { useState } from "react";
import { Activity, BadgeEuro, Radio } from "lucide-react";
import MatchPredictor from "./components/MatchPredictor";
import TransferLab from "./components/TransferLab";

export default function App() {
  const [activeTab, setActiveTab] = useState("match");

  return (
    <div className="app-shell min-h-screen">
      <header className="site-header sticky top-0 z-20">
        <div className="header-inner">
          <a className="brand-lockup" href="#" aria-label="Premier League Intelligence home">
            <img className="brand-logo" src="/premier-league-logo.svg" alt="Premier League" />
            <span className="brand-divider" aria-hidden="true" />
            <span className="brand-subtitle">INTELLIGENCE</span>
          </a>

          <nav className="primary-nav" aria-label="Analysis tools">
            <button
              onClick={() => setActiveTab("match")}
              className={`nav-tab ${activeTab === "match" ? "is-active" : ""}`}
              aria-current={activeTab === "match" ? "page" : undefined}
            >
              <Activity size={17} />
              <span className="nav-label-desktop">Match predictor</span>
              <span className="nav-label-mobile">Match</span>
            </button>
            <button
              onClick={() => setActiveTab("transfer")}
              className={`nav-tab ${activeTab === "transfer" ? "is-active" : ""}`}
              aria-current={activeTab === "transfer" ? "page" : undefined}
            >
              <BadgeEuro size={17} />
              <span className="nav-label-desktop">Transfer values</span>
              <span className="nav-label-mobile">Values</span>
            </button>
          </nav>
          <span className="header-live"><span /> Data-led insights</span>
        </div>
      </header>

      <main className="page-content">
        <section className="page-intro">
          <div className="intro-copy">
            <div className="eyebrow"><span className="eyebrow-line" /> THE BEAUTIFUL GAME, BY THE NUMBERS</div>
            <h1>{activeTab === "match" ? <>Every fixture.<br /><span>Seen differently.</span></> : <>Know the value.<br /><span>Back the talent.</span></>}</h1>
            <p>
              {activeTab === "match"
                ? "Explore the numbers behind the next big result. Compare form, tune the details, and see the probabilities shift."
                : "A smarter view of the market. Explore player valuations and model how performance, age, and minutes shape a player's worth."}
            </p>
          </div>
          <div className="intro-aside">
            <div className="aside-topline"><Radio size={14} /> THE ANALYST'S DESK</div>
            <div className="aside-stat"><strong>{activeTab === "match" ? "01" : "02"}</strong><span>TOOLS<br />FOR THE GAME</span></div>
            <div className="aside-caption">Football insight, with the detail turned up.</div>
          </div>
        </section>

        <div className="section-heading">
          <span className="section-marker" />
          <span>{activeTab === "match" ? "MATCH CENTRE" : "TRANSFER MARKET"}</span>
          <span className="section-heading-rule" />
          <span className="section-season">2026 / 27 SEASON</span>
        </div>

        {activeTab === "match" ? <MatchPredictor /> : <TransferLab />}

        <footer className="page-footer">
          <span>PREMIER LEAGUE <b>INTELLIGENCE</b></span>
          <span>Built for the love of the game.</span>
        </footer>
      </main>
    </div>
  );
}

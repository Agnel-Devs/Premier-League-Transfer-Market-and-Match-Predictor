import { useState } from "react";

const TEAM_IDS = {
  arsenal: 359,
  astonvilla: 362,
  bournemouth: 349,
  brentford: 337,
  brightonandhovealbion: 331,
  brighton: 331,
  burnley: 379,
  chelsea: 363,
  crystalpalace: 384,
  coventry: 134,
  everton: 368,
  fulham: 370,
  hull: 300,
  ipswichtown: 373,
  leicestercity: 375,
  leedsunited: 357,
  leeds: 357,
  liverpool: 364,
  lutontown: 389,
  manchestercity: 382,
  mancity: 382,
  manchesterunited: 360,
  manutd: 360,
  newcastleunited: 361,
  newcastle: 361,
  nottinghamforest: 393,
  norwichcity: 381,
  sheffieldutd: 398,
  southampton: 376,
  sunderland: 366,
  tottenhamhotspur: 367,
  tottenham: 367,
  westhamunited: 371,
  watford: 395,
  westbrom: 383,
  wolves: 380,
  wolverhamptonwanderers: 380,
};

function initialsFor(team) {
  return team
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0])
    .join("")
    .toUpperCase();
}

export default function TeamCrest({ team, className = "" }) {
  const [failed, setFailed] = useState(false);
  const normalizedName = team?.toLowerCase().replace(/[^a-z]/g, "") || "";
  const teamId = TEAM_IDS[normalizedName];

  if (!teamId || failed) {
    return (
      <span className={`team-crest-fallback ${className}`} aria-label={`${team} crest`}>
        {initialsFor(team || "PL")}
      </span>
    );
  }

  return (
    <img
      className={`team-crest ${className}`}
      src={`https://a.espncdn.com/i/teamlogos/soccer/500/${teamId}.png`}
      alt={`${team} crest`}
      onError={() => setFailed(true)}
    />
  );
}

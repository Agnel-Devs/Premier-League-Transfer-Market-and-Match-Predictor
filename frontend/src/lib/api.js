const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export async function fetchTeams() {
  const res = await fetch(`${API_BASE}/teams`);
  if (!res.ok) throw new Error("Failed to fetch teams");
  return res.json();
}

export async function predictMatch(payload) {
  const res = await fetch(`${API_BASE}/predict/match`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Match prediction failed");
  }
  return res.json();
}

export async function fetchPlayers(position = "ALL", team = "ALL", limit = 150) {
  const params = new URLSearchParams({ position, team, limit: String(limit) });
  const res = await fetch(`${API_BASE}/players?${params.toString()}`);
  if (!res.ok) throw new Error("Failed to fetch players");
  return res.json();
}

export async function predictTransferValue(payload) {
  const res = await fetch(`${API_BASE}/predict/transfer-value`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Transfer valuation failed");
  return res.json();
}
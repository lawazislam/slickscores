import { useCallback, useEffect, useState } from "react";
import GameGrid from "./components/GameGrid.jsx";
import GameDetail from "./components/GameDetail.jsx";
import AuthPanel from "./components/AuthPanel.jsx";
import { api, getAuth, clearAuth } from "./api.js";
import "./styles.css";

export default function App() {
  const [view, setView] = useState(getAuth() ? { page: "grid" } : { page: "auth" }); // grid | detail | auth
  const [user, setUser] = useState(getAuth()?.username || null);
  const [games, setGames] = useState([]);
  const [search, setSearch] = useState("");
  const [source, setSource] = useState("");
  const [error, setError] = useState("");

  const loadGames = useCallback(async (q) => {
    setError("");
    try {
      const data = await api(`/games${q ? `?search=${encodeURIComponent(q)}` : ""}`);
      setGames(data.games);
      setSource(data.source);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    const t = setTimeout(() => loadGames(search), 350); // debounce typing
    return () => clearTimeout(t);
  }, [search, loadGames]);

  function logout() {
    clearAuth();
    setUser(null);
  }

  return (
    <div className="shell">
      <header className="topbar">
        <button className="brand" onClick={() => setView({ page: "grid" })}>
          Slick<span>Scores</span>
        </button>
        <div className="topbar-right">
          {user ? (
            <>
              <span className="whoami">@{user}</span>
              <button className="btn" onClick={logout}>Log out</button>
            </>
          ) : (
            <button className="btn btn-primary" onClick={() => setView({ page: "auth" })}>
              Log in / Register
            </button>
          )}
        </div>
      </header>

      {view.page === "grid" && (
        <>
          <div className="searchbar">
            <input
              type="search"
              placeholder="Search any game..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Search games"
            />
            {source === "fallback" && (
              <span className="source-note">demo catalog (no API key configured)</span>
            )}
          </div>
          {error && <p className="error">{error}</p>}
          <GameGrid games={games} onOpen={(id) => setView({ page: "detail", id })} />
        </>
      )}

      {view.page === "detail" && (
        <GameDetail
          id={view.id}
          user={user}
          onBack={() => setView({ page: "grid" })}
          onNeedAuth={() => setView({ page: "auth" })}
        />
      )}

      {view.page === "auth" && (
        <AuthPanel
          onDone={(username) => { setUser(username); setView({ page: "grid" }); }}
          onCancel={() => setView({ page: "grid" })}
        />
      )}

      <footer className="foot">
        SlickScores &middot; originally built during my Ooredoo internship (2024),
        rebuilt in 2026 with live game data and server-side auth.
      </footer>
    </div>
  );
}

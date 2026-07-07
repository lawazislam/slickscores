import { useEffect, useState } from "react";
import { api, setAuth } from "../api.js";

function tileArt(name) {
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 360;
  return `linear-gradient(150deg, hsl(${h} 60% 26%), hsl(${(h + 60) % 360} 65% 14%))`;
}

export default function AuthPanel({ onDone, onCancel }) {
  const [mode, setMode] = useState("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tiles, setTiles] = useState([]);

  useEffect(() => {
    api("/games").then((d) => setTiles(d.games.slice(0, 24))).catch(() => {});
  }, []);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api(`/${mode}`, {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setAuth({ token: data.token, username: data.username });
      onDone(data.username);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="hero">
      <div className="hero-bg" aria-hidden="true">
        <div className="hero-collage">
          {tiles.map((g) => (
            g.background_image
              ? <img key={g.id} src={g.background_image} alt="" loading="lazy" />
              : <div key={g.id} className="hero-tile" style={{ background: tileArt(g.name) }} />
          ))}
        </div>
        <div className="hero-scrim" />
      </div>
      <div className="hero-title">
        <h1>Slick<span>Scores</span></h1>
        <p>Rate the games you love.</p>
        <div className="ps-glyphs" aria-hidden="true">
          <span className="g-cross">✕</span>
          <span className="g-circle">◯</span>
          <span className="g-square">▢</span>
          <span className="g-triangle">△</span>
        </div>
      </div>
    <div className="auth">
      <h2>{mode === "login" ? "Log in" : "Create account"}</h2>
      <form onSubmit={submit}>
        <label>
          Username
          <input value={username} onChange={(e) => setUsername(e.target.value)}
                 autoComplete="username" required />
        </label>
        <label>
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                 autoComplete={mode === "login" ? "current-password" : "new-password"} required />
        </label>
        {mode === "register" && (
          <p className="hint">
            8+ characters with an uppercase letter, a lowercase letter, a number,
            and a special character. Validation happens on the server.
          </p>
        )}
        {error && <p className="error">{error}</p>}
        <div className="auth-actions">
          <button className="btn btn-primary" disabled={busy} type="submit">
            {mode === "login" ? "Log in" : "Register"}
          </button>
          <button className="btn" type="button" onClick={onCancel}>Cancel</button>
        </div>
      </form>
      <button className="switch" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
        {mode === "login" ? "New here? Create an account" : "Already have an account? Log in"}
      </button>
      <button className="switch" onClick={onCancel}>Browse as guest</button>
    </div>
    </div>
  );
}

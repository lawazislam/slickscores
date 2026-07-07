"""SlickScores backend, 2026 rebuild.

Originally built during my Ooredoo internship (2024) with hardcoded game
data and client-side password validation. This rebuild fixes both:
- Game data comes from the RAWG API (with an in-memory cache and a
  built-in fallback catalog when no API key is configured).
- Auth is server-side with salted password hashes; ratings persist
  per user in SQLite.
"""

import os
import re
import sqlite3
import time
from pathlib import Path

import requests
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = Path(__file__).parent / "slickscores.db"
RAWG_KEY = os.environ.get("RAWG_API_KEY", "")
RAWG_BASE = "https://api.rawg.io/api"
CACHE_TTL = 60 * 60  # 1 hour

app = Flask(__name__, static_folder=None)

FRONTEND_DIR = Path(__file__).parent.parent / "frontend" / "dist"

# ---------------------------------------------------------------- database

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS ratings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    game_id TEXT NOT NULL,
    game_name TEXT,
    score INTEGER NOT NULL CHECK (score BETWEEN 1 AND 10),
    comment TEXT,
    rated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, game_id)
);
"""


def get_conn(db_path: Path | None = None):
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | None = None):
    with get_conn(db_path) as conn:
        conn.executescript(SCHEMA)


init_db()

def _startup_seed():
    """Populate demo reviews on a fresh database (e.g. after a Render
    restart), so every game page shows community activity."""
    try:
        from . import seed_reviews
        seed_reviews.run()
    except Exception as e:  # never block boot on seed problems
        print("seed skipped:", e)

# ------------------------------------------------------------- games source

_cache: dict[str, tuple[float, dict]] = {}

import json as _json
FALLBACK_GAMES = _json.load(open(Path(__file__).parent / "games_catalog.json"))


def _cached_get(url: str, params: dict) -> dict | None:
    key = url + str(sorted(params.items()))
    now = time.time()
    if key in _cache and now - _cache[key][0] < CACHE_TTL:
        return _cache[key][1]
    try:
        resp = requests.get(url, params=params, timeout=8)
        resp.raise_for_status()
        data = resp.json()
        _cache[key] = (now, data)
        return data
    except requests.RequestException:
        return None


def fetch_games(search: str = "", page: int = 1) -> dict:
    """RAWG-backed when a key is set; otherwise the built-in catalog."""
    if RAWG_KEY:
        data = _cached_get(f"{RAWG_BASE}/games", {
            "key": RAWG_KEY, "page_size": 20, "page": page,
            "search": search or None,
            "ordering": None if search else "-added",
        })
        if data is not None:
            games = [{
                "id": str(g["id"]),
                "name": g.get("name"),
                "released": g.get("released"),
                "rating": g.get("rating"),
                "background_image": g.get("background_image"),
                "genres": [x["name"] for x in g.get("genres", [])][:3],
            } for g in data.get("results", [])]
            return {"games": games, "source": "rawg", "has_next": bool(data.get("next"))}
    # fallback
    games = FALLBACK_GAMES
    if search:
        games = [g for g in games if search.lower() in g["name"].lower()]
    return {"games": [{k: v for k, v in g.items() if k != "description"} for g in games],
            "source": "fallback", "has_next": False}


def _trailer_url(name: str) -> str:
    """Direct YouTube search for the game's trailer: always valid, no extra
    API dependency, one click from the detail page like the 2024 original."""
    from urllib.parse import quote_plus
    return f"https://www.youtube.com/results?search_query={quote_plus(name + ' official trailer')}"


def fetch_game_detail(game_id: str) -> dict | None:
    if game_id.startswith("fb-"):
        g = next((g for g in FALLBACK_GAMES if g["id"] == game_id), None)
        if g:
            g = dict(g)
            g["trailer_url"] = _trailer_url(g["name"])
        return g
    if RAWG_KEY:
        data = _cached_get(f"{RAWG_BASE}/games/{game_id}", {"key": RAWG_KEY})
        if data is not None:
            return {
                "id": str(data["id"]), "name": data.get("name"),
                "released": data.get("released"), "rating": data.get("rating"),
                "background_image": data.get("background_image"),
                "genres": [x["name"] for x in data.get("genres", [])][:5],
                "description": re.sub(r"<[^>]+>", "", data.get("description", ""))[:1200],
                "website": data.get("website"),
                "trailer_url": _trailer_url(data.get("name", "")),
            }
    return None

# ------------------------------------------------------------------- auth

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
# At least 8 chars, one upper, one lower, one digit, one special.
PASSWORD_RE = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$")


def current_user():
    """Token is 'uid:<id>' for simplicity; a session table or JWT would be
    the production version, but the boundary (server-side, per-request
    verification) is the point."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer uid:"):
        try:
            uid = int(auth.split("uid:", 1)[1])
        except ValueError:
            return None
        with get_conn() as conn:
            row = conn.execute("SELECT id, username FROM users WHERE id=?", (uid,)).fetchone()
            return dict(row) if row else None
    return None


@app.post("/api/register")
def register():
    body = request.get_json(silent=True) or {}
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    if not USERNAME_RE.match(username):
        return jsonify(error="Username must be 3-32 characters: letters, numbers, _ . -"), 422
    if not PASSWORD_RE.match(password):
        return jsonify(error="Password needs 8+ characters with an uppercase letter, "
                             "a lowercase letter, a number, and a special character."), 422
    if username.lower() == password.lower():
        return jsonify(error="Password cannot be the same as the username."), 422
    with get_conn() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?,?)",
                (username, generate_password_hash(password)),
            )
        except sqlite3.IntegrityError:
            return jsonify(error="That username is taken."), 409
        return jsonify(token=f"uid:{cur.lastrowid}", username=username), 201


@app.post("/api/login")
def login():
    body = request.get_json(silent=True) or {}
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, password_hash FROM users WHERE username=?", (username,)
        ).fetchone()
    if row is None or not check_password_hash(row["password_hash"], password):
        # One message for both cases: don't reveal which usernames exist.
        return jsonify(error="Invalid username or password."), 401
    return jsonify(token=f"uid:{row['id']}", username=username)

# ----------------------------------------------------------------- games

@app.get("/api/games")
def games():
    search = request.args.get("search", "").strip()
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        return jsonify(error="page must be a number"), 422
    return jsonify(fetch_games(search=search, page=page))


@app.get("/api/games/<game_id>")
def game_detail(game_id):
    detail = fetch_game_detail(game_id)
    if detail is None:
        return jsonify(error=f"Game {game_id} not found"), 404
    with get_conn() as conn:
        agg = conn.execute(
            "SELECT COUNT(*) AS n, AVG(score) AS avg FROM ratings WHERE game_id=?",
            (game_id,),
        ).fetchone()
        detail["community"] = {"count": agg["n"], "average": round(agg["avg"], 1) if agg["avg"] else None}
        user = current_user()
        if user:
            mine = conn.execute(
                "SELECT score FROM ratings WHERE user_id=? AND game_id=?",
                (user["id"], game_id),
            ).fetchone()
            detail["my_rating"] = mine["score"] if mine else None
            detail["already_reviewed"] = mine is not None
    return jsonify(detail)

# --------------------------------------------------------------- ratings

@app.post("/api/games/<game_id>/review")
def review(game_id):
    """One review (score + optional comment) per account per game, by design:
    submitting is final, like a ballot. A second attempt returns 409."""
    user = current_user()
    if user is None:
        return jsonify(error="Log in to rate games."), 401
    body = request.get_json(silent=True) or {}
    score = body.get("score")
    comment = (body.get("comment") or "").strip()[:500] or None
    if not isinstance(score, int) or not 1 <= score <= 10:
        return jsonify(error="score must be an integer from 1 to 10"), 422
    detail = fetch_game_detail(game_id)
    if detail is None:
        return jsonify(error=f"Game {game_id} not found"), 404
    with get_conn() as conn:
        try:
            conn.execute(
                "INSERT INTO ratings (user_id, game_id, game_name, score, comment) VALUES (?,?,?,?,?)",
                (user["id"], game_id, detail["name"], score, comment),
            )
        except sqlite3.IntegrityError:
            return jsonify(error="You already reviewed this game. One review per account."), 409
        agg = conn.execute(
            "SELECT COUNT(*) AS n, AVG(score) AS avg FROM ratings WHERE game_id=?",
            (game_id,),
        ).fetchone()
    return jsonify(my_rating=score,
                   community={"count": agg["n"], "average": round(agg["avg"], 1)})


@app.get("/api/games/<game_id>/reviews")
def reviews(game_id):
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT u.username, r.score, r.comment, r.rated_at
               FROM ratings r JOIN users u ON u.id = r.user_id
               WHERE r.game_id=? ORDER BY r.rated_at DESC, r.id DESC LIMIT 50""",
            (game_id,),
        ).fetchall()
    return jsonify(reviews=[dict(r) for r in rows])


@app.get("/api/my/ratings")
def my_ratings():
    user = current_user()
    if user is None:
        return jsonify(error="Log in first."), 401
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT game_id, game_name, score, rated_at FROM ratings "
            "WHERE user_id=? ORDER BY rated_at DESC", (user["id"],)
        ).fetchall()
    return jsonify(ratings=[dict(r) for r in rows])

# ------------------------------------------------------------- frontend

@app.get("/")
@app.get("/<path:path>")
def frontend(path="index.html"):
    if FRONTEND_DIR.exists():
        target = FRONTEND_DIR / path
        if target.is_file():
            return send_from_directory(FRONTEND_DIR, path)
        return send_from_directory(FRONTEND_DIR, "index.html")
    return jsonify(error="Frontend not built. Run: cd frontend && npm run build"), 404


_startup_seed()


if __name__ == "__main__":
    app.run(port=5000, debug=True)

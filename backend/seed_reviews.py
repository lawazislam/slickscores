"""Seed demo accounts and 5-10 reviews per game.

These are clearly-labeled DEMO reviews (see README): they populate the demo
deployment so every game page shows community activity. Deterministic seed
so re-runs produce the same data.
"""
import random
from werkzeug.security import generate_password_hash

from .database_names import USERNAMES, COMMENTS_BY_BAND
from .app import FALLBACK_GAMES, get_conn, init_db

rng = random.Random(2026)


def run():
    init_db()
    with get_conn() as conn:
        if conn.execute("SELECT COUNT(*) AS n FROM ratings").fetchone()["n"]:
            print("Reviews already seeded, skipping.")
            return
        # demo users share one throwaway password; nobody needs to log into them
        pw = generate_password_hash("Demo!Seed2026")
        user_ids = []
        for name in USERNAMES:
            cur = conn.execute(
                "INSERT OR IGNORE INTO users (username, password_hash) VALUES (?,?)",
                (name, pw))
            if cur.lastrowid:
                user_ids.append(cur.lastrowid)
        total = 0
        for g in FALLBACK_GAMES:
            n = rng.randint(5, 10)
            reviewers = rng.sample(user_ids, n)
            # each game gets a "quality center" so averages differ believably
            center = rng.choice([6.5, 7.5, 8.5, 9.0])
            for uid in reviewers:
                score = max(1, min(10, round(rng.gauss(center, 1.3))))
                band = "high" if score >= 8 else "mid" if score >= 6 else "low"
                comment = rng.choice(COMMENTS_BY_BAND[band]) if rng.random() < 0.8 else None
                days_ago = rng.randint(1, 400)
                conn.execute(
                    """INSERT INTO ratings (user_id, game_id, game_name, score, comment, rated_at)
                       VALUES (?,?,?,?,?, datetime('now', ?))""",
                    (uid, g["id"], g["name"], score, comment, f"-{days_ago} days"))
                total += 1
        print(f"Seeded {len(user_ids)} demo users and {total} reviews.")


if __name__ == "__main__":
    run()

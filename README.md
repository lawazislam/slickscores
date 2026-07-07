# SlickScores — A Video Game Rating Application

Originally built during my internship training program at Ooredoo (2024): a
React + Flask app where every game's cover, description, and trailer link was
hardcoded by hand, and password validation ran in the browser.

This is my 2026 rebuild, fixing what the original got wrong:

| 2024 original | 2026 rebuild |
|---|---|
| ~25 hardcoded games, manually added images | Live catalog from the RAWG API (800k+ games, real cover art) |
| Password rules checked in React (client-side) | Server-side validation with salted password hashes (Werkzeug) |
| Ratings not persisted per user | Per-user ratings in SQLite with upsert + community averages |
| No search | Debounced live search across the full RAWG catalog |
| Ratings only | Full reviews: score + comment, one review per account (final once submitted) |
| No tests | 8 pytest tests: auth rules, review flow, one-per-account enforcement, fallback catalog |

## Stack
React (Vite) · Flask · SQLite · RAWG API · pytest · Render

## Run locally
```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
python -m backend.app     # http://localhost:5000
```
Optional: set `RAWG_API_KEY` (free key from https://rawg.io/apidocs) for the
live catalog and real cover art everywhere, including the login collage.
Without it, the app serves a built-in catalog of 100 PlayStation titles with
generated gradient covers, so it always works.

## Demo data disclosure
On a fresh database the app seeds 38 demo accounts and ~760 reviews
(5-10 per game) via `backend/seed_reviews.py`, so every game page shows
community activity out of the box. These are clearly seed data: generated
deterministically, documented here, and reset on every deployment restart.

## Review model
One review (score 1-10 + optional comment) per account per game. Submitting
is final: a second attempt returns 409. Enforced by a UNIQUE(user_id,
game_id) constraint, not client-side logic.

## Tests
```bash
python -m pytest tests/ -v
```

## Security notes worth mentioning
- Login returns the same error for a wrong username and a wrong password, so
  the endpoint doesn't reveal which usernames exist.
- Passwords are stored as salted hashes, never plaintext.
- The RAWG key lives server-side only; the browser never sees it.

Built with AI-assisted development as part of my workflow, with every design
decision and test verified end to end.

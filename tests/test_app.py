"""SlickScores backend tests. Run: pytest tests/ -v
Uses a temp database per test; games run in fallback mode (no RAWG key)."""

import pytest


@pytest.fixture()
def client(tmp_path, monkeypatch):
    import backend.app as appmod
    monkeypatch.setattr(appmod, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(appmod, "RAWG_KEY", "")
    appmod.init_db()
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


def _register(client, username="lawaz", password="Str0ng!Pass"):
    return client.post("/api/register", json={"username": username, "password": password})


def test_register_and_login(client):
    r = _register(client)
    assert r.status_code == 201 and r.get_json()["token"].startswith("uid:")
    r = client.post("/api/login", json={"username": "lawaz", "password": "Str0ng!Pass"})
    assert r.status_code == 200


def test_password_rules_enforced_server_side(client):
    weak = ["short1!A", "alllowercase1!", "NOLOWER1!", "NoSpecial123", "NoDigits!!aa"]
    for pw in ["abc", "password", "12345678"] + weak[1:]:
        r = _register(client, password=pw)
        assert r.status_code == 422, pw
    # username == password rejected
    r = _register(client, username="SamePass1!", password="samepass1!")
    assert r.status_code == 422


def test_duplicate_username_conflict(client):
    assert _register(client).status_code == 201
    r = _register(client)  # same username, case-insensitive unique
    assert r.status_code == 409


def test_login_does_not_reveal_which_field_failed(client):
    _register(client)
    bad_user = client.post("/api/login", json={"username": "ghost", "password": "Str0ng!Pass"})
    bad_pass = client.post("/api/login", json={"username": "lawaz", "password": "Wrong!Pass1"})
    assert bad_user.status_code == bad_pass.status_code == 401
    assert bad_user.get_json()["error"] == bad_pass.get_json()["error"]


def test_games_fallback_and_search(client):
    r = client.get("/api/games")
    body = r.get_json()
    assert r.status_code == 200 and body["source"] == "fallback" and len(body["games"]) == 100
    r = client.get("/api/games?search=last")
    names = [g["name"] for g in r.get_json()["games"]]
    assert "The Last of Us" in names and "The Last of Us Part II" in names


def test_rating_requires_auth(client):
    r = client.post("/api/games/fb-1/review", json={"score": 8})
    assert r.status_code == 401


def test_review_flow_one_per_account(client):
    token = _register(client).get_json()["token"]
    hdr = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/games/fb-1/review", json={"score": 8, "comment": "Loved it"}, headers=hdr)
    assert r.status_code == 200 and r.get_json()["community"] == {"count": 1, "average": 8.0}
    # second attempt is blocked: one review per account, final
    r = client.post("/api/games/fb-1/review", json={"score": 6}, headers=hdr)
    assert r.status_code == 409
    # a different account can review the same game
    token2 = _register(client, username="second").get_json()["token"]
    r = client.post("/api/games/fb-1/review", json={"score": 6},
                    headers={"Authorization": f"Bearer {token2}"})
    assert r.status_code == 200 and r.get_json()["community"]["count"] == 2
    # reviews endpoint returns both, newest first
    r = client.get("/api/games/fb-1/reviews")
    body = r.get_json()["reviews"]
    assert len(body) == 2 and body[0]["username"] == "second"
    assert body[1]["comment"] == "Loved it"
    # invalid scores rejected
    for bad in [0, 11, "8", 7.5]:
        assert client.post("/api/games/fb-1/review", json={"score": bad}, headers=hdr).status_code == 422
    # unknown game 404
    assert client.post("/api/games/nope/review", json={"score": 5}, headers=hdr).status_code == 404


def test_my_ratings(client):
    token = _register(client).get_json()["token"]
    hdr = {"Authorization": f"Bearer {token}"}
    client.post("/api/games/fb-2/review", json={"score": 9}, headers=hdr)
    r = client.get("/api/my/ratings", headers=hdr)
    ratings = r.get_json()["ratings"]
    assert len(ratings) == 1 and ratings[0]["game_name"] == "The Last of Us Part II"

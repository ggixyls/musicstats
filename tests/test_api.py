
from uuid import uuid4

from fastapi.testclient import TestClient

from app import cache
from app.main import app


def test_home():
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["service"] == "MusicStats"


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_music_workflow():
    with TestClient(app) as client:
        user = client.post(
            "/users",
            json={"username": f"test_{uuid4().hex}"},
        )
        assert user.status_code == 201
        user_id = user.json()["id"]

        track = client.post(
            "/tracks",
            json={
                "title": "As It Was",
                "artist": "Harry Styles",
                "genre": "Pop",
                "duration_seconds": 167,
            },
        )
        assert track.status_code == 201
        track_id = track.json()["id"]

        listening = client.post(
            "/listenings",
            json={
                "user_id": user_id,
                "track_id": track_id,
            },
        )
        assert listening.status_code == 201

        stats = client.get(f"/statistics/{user_id}")
        assert stats.status_code == 200
        assert stats.json()["total_listenings"] == 1
        assert stats.json()["total_minutes"] == 2.78

        genres = client.get(f"/statistics/{user_id}/genres")
        assert genres.status_code == 200
        assert genres.json()[0]["genre"] == "pop"


def test_invalid_track():
    with TestClient(app) as client:
        response = client.post(
            "/tracks",
            json={
                "title": "Invalid track",
                "artist": "Test artist",
                "genre": "Pop",
                "duration_seconds": -100,
            },
        )
        assert response.status_code == 422


def test_user_not_found():
    with TestClient(app) as client:
        response = client.get("/statistics/999999999")
        assert response.status_code == 404


def test_cache_returns_same_statistics_after_write():
    with TestClient(app) as client:
        user = client.post("/users", json={"username": f"cache_{uuid4().hex}"})
        assert user.status_code == 201
        uid = user.json()["id"]
        track = client.post("/tracks", json={
            "title": "Cache Test", "artist": "Cache Artist",
            "genre": "test", "duration_seconds": 120,
        })
        assert track.status_code == 201
        tid = track.json()["id"]
        url = f"/statistics/{uid}"
        assert client.get(url).json()["total_listenings"] == 0
        assert client.post("/listenings", json={
            "user_id": uid, "track_id": tid,
        }).status_code == 201
        cached = client.get(url)
        assert cached.status_code == 200
        assert cached.json()["total_listenings"] == 1
        assert client.get(url).json() == client.get(url + "?use_cache=false").json()
        if cache.client is not None:
            assert cache.client.ping()
            keys = list(cache.client.scan_iter(f"musicstats:statistics:v1:{uid}:1:*"))
            assert keys, "Expected Redis cache entry for the new listening version"

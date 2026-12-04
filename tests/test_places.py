from fastapi.testclient import TestClient

from app import main, places


def test_search_places_maps_results(monkeypatch):
    sample = {
        "results": [
            {"name": "Hyderabad", "admin1": "Telangana", "country": "India",
             "latitude": 17.38405, "longitude": 78.45636, "timezone": "Asia/Kolkata"},
            {"name": "Nowhere", "latitude": 0, "longitude": 0},
        ]
    }
    seen = {}

    def fake_fetch(url):
        seen["url"] = url
        return sample

    monkeypatch.setattr(places, "fetch_json", fake_fetch)
    found = places.search_places("Hyderabad")
    assert "name=Hyderabad" in seen["url"]
    # The result with no timezone is dropped.
    assert found == [
        {"name": "Hyderabad", "region": "Telangana", "country": "India",
         "latitude": 17.38405, "longitude": 78.45636, "timezone": "Asia/Kolkata"}
    ]


def test_no_results(monkeypatch):
    monkeypatch.setattr(places, "fetch_json", lambda url: {})
    assert places.search_places("zzzz") == []


def test_places_endpoint(monkeypatch):
    monkeypatch.setattr(main, "search_places", lambda q: [{"name": q}])
    client = TestClient(main.app)
    assert client.get("/places", params={"q": "Pune"}).json() == [{"name": "Pune"}]
    assert client.get("/places", params={"q": "P"}).status_code == 422


def test_places_endpoint_when_service_is_down(monkeypatch):
    def fail(q):
        raise places.PlaceLookupFailed("Could not reach the place search service.")

    monkeypatch.setattr(main, "search_places", fail)
    assert TestClient(main.app).get("/places", params={"q": "Pune"}).status_code == 503

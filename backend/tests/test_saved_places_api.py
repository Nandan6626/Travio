import asyncio
import uuid
import pytest

from app.core.config import get_settings


def _auth_headers(
    make_token,
    user_id: str | None = None,
    email: str = "traveler@travio.app",
) -> dict[str, str]:
    sub = user_id or str(uuid.uuid4())
    token = make_token(sub=sub, email=email)
    return {"Authorization": f"Bearer {token}"}


SHARED_KEY_FIXTURES = [
    (
        {
            "place_id": "51a943c323a42a534059d17347f53c9c2840f00101f901a7df250000000000c00208",
            "name": "Viva Panjim",
            "category": "food",
            "lat": 15.4963,
            "lon": 73.8299,
            "city": "Goa",
        },
        "geo:51a943c323a42a534059d17347f53c9c2840f00101f901a7df250000000000c00208",
    ),
    (
        {
            "place_id": None,
            "name": "Chapora Fort",
            "category": "sights",
            "lat": 15.6063,
            "lon": 73.7367,
            "city": "Goa",
        },
        "pt:15.60630,73.73670:chapora fort",
    ),
    (
        {
            "place_id": "",
            "name": "  Sri Chamundeshwari Temple Hilltop Complex  ",
            "category": "temples",
            "lat": 12.272456,
            "lon": 76.673,
            "city": "Mysuru",
        },
        "pt:12.27246,76.67300:sri chamundeshwari temple hill",
    ),
    (
        {
            "place_id": None,
            "name": "Origin Cove",
            "category": "nature",
            "lat": -0.000001,
            "lon": -0.000002,
            "city": "Goa",
        },
        "pt:0.00000,0.00000:origin cove",
    ),
]


@pytest.mark.parametrize(
    "method,path,kwargs",
    [
        ("GET", "/api/v1/me/saved-places", {}),
        (
            "POST",
            "/api/v1/me/saved-places",
            {"json": {"name": "Fort", "category": "sights", "lat": 15.5, "lon": 73.7}},
        ),
        (
            "PATCH",
            f"/api/v1/me/saved-places/{uuid.uuid4()}",
            {"json": {"note": "Hi"}},
        ),
        ("DELETE", f"/api/v1/me/saved-places/{uuid.uuid4()}", {}),
        (
            "DELETE",
            "/api/v1/me/saved-places",
            {"params": {"place_key": "pt:15.50000,73.70000:fort"}},
        ),
        ("GET", "/api/v1/me/saved-places/collections", {}),
        ("POST", "/api/v1/me/saved-places/lookup", {"json": {"place_keys": ["k1"]}}),
    ],
)
async def test_saved_places_require_auth(client, method, path, kwargs):
    resp = await client.request(method, path, **kwargs)
    assert resp.status_code == 401


@pytest.mark.parametrize("payload,expected_key", SHARED_KEY_FIXTURES)
async def test_shared_place_key_fixtures_and_save_upsert(client, make_token, payload, expected_key):
    headers = _auth_headers(make_token)

    r1 = await client.post("/api/v1/me/saved-places", headers=headers, json=payload)
    assert r1.status_code == 201
    created = r1.json()
    assert created["place_key"] == expected_key
    assert created["name"] == payload["name"].strip()

    # Re-saving same place_key updates collection/note cleanly with 200
    r2 = await client.post(
        "/api/v1/me/saved-places",
        headers=headers,
        json={**payload, "collection": "Must try", "note": "Sunset visit"},
    )
    assert r2.status_code == 200
    updated = r2.json()
    assert updated["id"] == created["id"]
    assert updated["place_key"] == expected_key
    assert updated["collection"] == "Must try"
    assert updated["note"] == "Sunset visit"


async def test_saved_places_crud_filters_collections_and_lookup_isolation(client, make_token):
    h_a = _auth_headers(make_token, user_id=str(uuid.uuid4()), email="a@travio.app")
    h_b = _auth_headers(make_token, user_id=str(uuid.uuid4()), email="b@travio.app")

    p1 = {
        "place_id": "g1",
        "name": "Mylari",
        "category": "food",
        "lat": 12.302,
        "lon": 76.663,
        "city": "Mysuru",
        "collection": "Food",
        "note": "Go early",
    }
    p2 = {
        "place_id": None,
        "name": "Mysuru Palace",
        "category": "sights",
        "lat": 12.3051,
        "lon": 76.6552,
        "city": "Mysuru",
        "collection": "Heritage",
    }
    p3 = {
        "place_id": "g3",
        "name": "Palolem Beach",
        "category": "nature",
        "lat": 15.01,
        "lon": 74.023,
        "city": "Goa",
        "collection": "Food",
    }

    r1 = await client.post("/api/v1/me/saved-places", headers=h_a, json=p1)
    r2 = await client.post("/api/v1/me/saved-places", headers=h_a, json=p2)
    r3 = await client.post("/api/v1/me/saved-places", headers=h_a, json=p3)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r3.status_code == 201
    id1, id2 = r1.json()["id"], r2.json()["id"]
    key1, key2 = r1.json()["place_key"], r2.json()["place_key"]

    # Collections for A
    cols = (await client.get("/api/v1/me/saved-places/collections", headers=h_a)).json()
    assert cols["all"] == 3
    assert cols["collections"] == [
        {"name": "Food", "count": 2},
        {"name": "Heritage", "count": 1},
    ]

    # User B has empty list and collections, empty lookup, and 404 on A's rows
    list_b = (await client.get("/api/v1/me/saved-places", headers=h_b)).json()
    assert list_b == {"items": [], "has_more": False}
    cols_b = (await client.get("/api/v1/me/saved-places/collections", headers=h_b)).json()
    assert cols_b == {"collections": [], "all": 0}
    assert (await client.patch(f"/api/v1/me/saved-places/{id1}", headers=h_b, json={"note": "x"})).status_code == 404
    assert (await client.delete(f"/api/v1/me/saved-places/{id1}", headers=h_b)).status_code == 404

    lookup_a = (
        await client.post(
            "/api/v1/me/saved-places/lookup",
            headers=h_a,
            json={"place_keys": [key1, key2, "geo:missing"]},
        )
    ).json()
    assert lookup_a["saved"] == {key1: id1, key2: id2}

    lookup_b = (
        await client.post(
            "/api/v1/me/saved-places/lookup",
            headers=h_b,
            json={"place_keys": [key1, key2]},
        )
    ).json()
    assert lookup_b["saved"] == {}

    # Filters + pagination
    mysuru_food = (
        await client.get(
            "/api/v1/me/saved-places",
            headers=h_a,
            params={"city": "mysuru", "category": "food"},
        )
    ).json()
    assert len(mysuru_food["items"]) == 1
    assert mysuru_food["items"][0]["name"] == "Mylari"

    page1 = (
        await client.get("/api/v1/me/saved-places", headers=h_a, params={"limit": 2, "offset": 0})
    ).json()
    assert len(page1["items"]) == 2
    assert page1["has_more"] is True

    # Delete by place_key and by id
    assert (
        await client.delete(
            "/api/v1/me/saved-places",
            headers=h_a,
            params={"place_key": key1},
        )
    ).status_code == 204
    assert (await client.delete(f"/api/v1/me/saved-places/{id2}", headers=h_a)).status_code == 204
    assert (await client.delete(f"/api/v1/me/saved-places/{id2}", headers=h_a)).status_code == 404


async def test_saved_places_delete_missing_key_and_patch_clears_collection_and_bumps_updated_at(
    client, make_token
):
    headers = _auth_headers(make_token)
    assert (
        await client.delete(
            "/api/v1/me/saved-places",
            headers=headers,
            params={"place_key": "pt:15.50000,73.70000:never-saved"},
        )
    ).status_code == 404

    created_resp = await client.post(
        "/api/v1/me/saved-places",
        headers=headers,
        json={
            "name": "Basilica",
            "category": "sights",
            "lat": 15.5009,
            "lon": 73.9116,
            "collection": "Old Goa",
        },
    )
    assert created_resp.status_code == 201
    created = created_resp.json()
    await asyncio.sleep(0.02)

    patched_resp = await client.patch(
        f"/api/v1/me/saved-places/{created['id']}",
        headers=headers,
        json={"collection": "", "note": "Morning visit"},
    )
    assert patched_resp.status_code == 200
    patched = patched_resp.json()
    assert patched["collection"] is None
    assert patched["note"] == "Morning visit"
    assert patched["updated_at"] != created["updated_at"]


@pytest.mark.parametrize(
    "endpoint,payload",
    [
        ("/api/v1/me/saved-places", {"name": "Zero", "category": "sights", "lat": 0, "lon": 0}),
        ("/api/v1/me/saved-places", {"name": "High", "category": "sights", "lat": 91, "lon": 73.0}),
        ("/api/v1/me/saved-places", {"name": "", "category": "sights", "lat": 15.0, "lon": 73.0}),
        ("/api/v1/me/saved-places", {"name": "A" * 201, "category": "sights", "lat": 15.0, "lon": 73.0}),
        (
            "/api/v1/me/saved-places",
            {"name": "Spot", "category": "sights", "lat": 15.0, "lon": 73.0, "collection": "c" * 61},
        ),
        (
            "/api/v1/me/saved-places",
            {"name": "Spot", "category": "sights", "lat": 15.0, "lon": 73.0, "note": "n" * 501},
        ),
        (
            "/api/v1/me/saved-places",
            {"name": "Spot", "category": "invalid_cat", "lat": 15.0, "lon": 73.0},
        ),
        (
            "/api/v1/me/saved-places",
            {"name": "Spot", "category": "sights", "lat": 15.0, "lon": 73.0, "source": "bot"},
        ),
        ("/api/v1/me/saved-places/lookup", {"place_keys": [f"k{i}" for i in range(201)]}),
    ],
)
async def test_saved_places_validation_422(client, make_token, endpoint, payload):
    headers = _auth_headers(make_token)
    resp = await client.post(endpoint, headers=headers, json=payload)
    assert resp.status_code == 422


async def test_saved_places_limit_blocks_fourth_and_allows_upsert(client, make_token, monkeypatch):
    monkeypatch.setenv("MAX_SAVED_PLACES_PER_USER", "3")
    get_settings.cache_clear()
    headers = _auth_headers(make_token)

    for idx in range(3):
        resp = await client.post(
            "/api/v1/me/saved-places",
            headers=headers,
            json={"name": f"Place {idx}", "category": "sights", "lat": 15.0 + idx * 0.01, "lon": 73.8},
        )
        assert resp.status_code == 201

    resp_fourth = await client.post(
        "/api/v1/me/saved-places",
        headers=headers,
        json={"name": "Place 3", "category": "sights", "lat": 15.05, "lon": 73.8},
    )
    assert resp_fourth.status_code == 409
    assert resp_fourth.json()["code"] == "too_many_saved"

    resp_upsert = await client.post(
        "/api/v1/me/saved-places",
        headers=headers,
        json={"name": "Place 0", "category": "sights", "lat": 15.0, "lon": 73.8, "note": "Still ok"},
    )
    assert resp_upsert.status_code == 200
    assert resp_upsert.json()["note"] == "Still ok"

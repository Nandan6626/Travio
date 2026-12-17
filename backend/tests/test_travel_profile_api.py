import uuid
import pytest


async def test_travel_profile_requires_auth_and_is_isolated(client, make_token):
    u1 = str(uuid.uuid4())
    u2 = str(uuid.uuid4())
    h1 = {"Authorization": f"Bearer {make_token(sub=u1, email='tp1@travio.app')}"}
    h2 = {"Authorization": f"Bearer {make_token(sub=u2, email='tp2@travio.app')}"}

    for method, body in (
        ("GET", None),
        ("PUT", {"pace": "relaxed", "interests": ["food"], "budget_level": "mid", "food_pref": "any", "travel_with": "solo", "avoid": []}),
        ("DELETE", None),
    ):
        r = await client.request(method, "/api/v1/me/travel-profile", json=body)
        assert r.status_code == 401
        assert r.json()["detail"] == "Not authenticated"

    assert (await client.get("/api/v1/me", headers=h1)).json()["onboarding_done"] is False
    missing = await client.get("/api/v1/me/travel-profile", headers=h1)
    assert missing.status_code == 404
    assert missing.json()["code"] == "no_profile"

    put_resp = await client.put(
        "/api/v1/me/travel-profile",
        headers=h1,
        json={
            "pace": "relaxed",
            "interests": ["food", "food", "culture"],
            "budget_level": "budget",
            "food_pref": "vegetarian",
            "travel_with": "partner",
            "avoid": ["early_mornings", "early_mornings"],
        },
    )
    assert put_resp.status_code == 200
    saved = put_resp.json()
    assert saved["interests"] == ["food", "culture"]
    assert saved["avoid"] == ["early_mornings"]
    assert saved["completed_at"] is not None

    got = await client.get("/api/v1/me/travel-profile", headers=h1)
    assert got.status_code == 200
    assert got.json()["pace"] == "relaxed"
    assert (await client.get("/api/v1/me", headers=h1)).json()["onboarding_done"] is True

    # User B never sees user A's profile
    assert (await client.get("/api/v1/me/travel-profile", headers=h2)).status_code == 404
    assert (await client.get("/api/v1/me", headers=h2)).json()["onboarding_done"] is False

    assert (await client.delete("/api/v1/me/travel-profile", headers=h1)).status_code == 204
    assert (await client.get("/api/v1/me/travel-profile", headers=h1)).status_code == 404
    assert (await client.get("/api/v1/me", headers=h1)).json()["onboarding_done"] is False


@pytest.mark.parametrize(
    "payload",
    [
        {"pace": "slow", "interests": ["food"], "budget_level": "mid", "food_pref": "any", "travel_with": "solo", "avoid": []},
        {"pace": "relaxed", "interests": [], "budget_level": "mid", "food_pref": "any", "travel_with": "solo", "avoid": []},
        {"pace": "relaxed", "interests": ["food", "sights", "nature", "temples", "shopping"], "budget_level": "mid", "food_pref": "any", "travel_with": "solo", "avoid": []},
        {"pace": "relaxed", "interests": ["beaches"], "budget_level": "mid", "food_pref": "any", "travel_with": "solo", "avoid": []},
        {"pace": "relaxed", "interests": ["food"], "budget_level": "mid", "food_pref": "any", "travel_with": "solo", "avoid": ["long_walks", "early_mornings", "crowds", "spicy_food", "long_drives"]},
        {"pace": "relaxed", "interests": ["food"], "budget_level": "mid", "food_pref": "raw_only", "travel_with": "solo", "avoid": []},
        {"pace": "relaxed", "interests": ["food"], "food_pref": "any", "travel_with": "solo", "avoid": []},  # missing budget_level
    ],
)
async def test_travel_profile_put_validation_rejects_invalid_and_dedupes_duplicates(
    client, make_token, payload
):
    headers = {"Authorization": f"Bearer {make_token(email='val-tp@travio.app')}"}
    resp = await client.put("/api/v1/me/travel-profile", headers=headers, json=payload)
    assert resp.status_code == 422

    # Duplicates in interests are de-duplicated preserving order (returns 200)
    dup_resp = await client.put(
        "/api/v1/me/travel-profile",
        headers=headers,
        json={
            "pace": "balanced",
            "interests": ["sights", "sights", "food"],
            "budget_level": "mid",
            "food_pref": "any",
            "travel_with": "friends",
            "avoid": ["crowds", "crowds"],
        },
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["interests"] == ["sights", "food"]
    assert dup_resp.json()["avoid"] == ["crowds"]

import httpx


async def test_airports_search_requires_auth_and_matches_city_and_iata(client, make_token):
    assert (await client.get("/api/v1/airports?q=BLR")).status_code == 401

    headers = {"Authorization": f"Bearer {make_token(email='air@travio.app')}"}

    by_iata = await client.get("/api/v1/airports?q=BLR", headers=headers)
    assert by_iata.status_code == 200
    items = by_iata.json()["items"]
    assert items[0]["iata"] == "BLR"
    assert items[0]["city"] == "Bengaluru"

    by_keyword = await client.get("/api/v1/airports?q=coorg", headers=headers)
    assert by_keyword.status_code == 200
    iatas = [a["iata"] for a in by_keyword.json()["items"]]
    assert any(code in iatas for code in ("CNN", "MYQ", "IXE"))


async def test_nearest_airports_ranks_closest_first(client, make_token):
    headers = {"Authorization": f"Bearer {make_token(email='near@travio.app')}"}
    # Coordinates near Goa (Panaji ~ 15.49, 73.82)
    resp = await client.get("/api/v1/airports/nearest?lat=15.49&lon=73.82&limit=3", headers=headers)
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 3
    assert items[0]["iata"] in ("GOI", "GOX")
    assert items[0]["distance_km"] <= items[1]["distance_km"] <= items[2]["distance_km"]

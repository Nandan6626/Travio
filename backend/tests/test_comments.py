import asyncio
import uuid
import pytest

from app.api.deps import _comment_limiter
from app.core.config import get_settings
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember


def _headers(make_token, user_id: uuid.UUID, email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(user_id), email=email)}"}


def _assert_no_emails(payload, forbidden_emails: set[str]) -> None:
    if isinstance(payload, dict):
        for k, v in payload.items():
            assert k != "email", f"Unexpected 'email' key in payload: {payload}"
            _assert_no_emails(v, forbidden_emails)
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_emails(item, forbidden_emails)
    elif isinstance(payload, str):
        lowered = payload.lower()
        for email in forbidden_emails:
            assert email.lower() not in lowered, f"Leaked email {email!r} in payload string"


async def _seed_trip(db_session):
    owner_id = uuid.uuid4()
    editor_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="co@travio.app", display_name="Asha"),
            Profile(id=editor_id, email="ce@travio.app", display_name="Ravi"),
            Profile(id=viewer_id, email="cv@travio.app", display_name="Meera"),
            Profile(id=stranger_id, email="cs@travio.app", display_name="Stranger"),
        ]
    )
    await db_session.flush()
    trip = Trip(
        owner_id=owner_id,
        title="Mysuru Escape",
        destination_name="Mysuru",
        num_days=2,
        travelers=3,
    )
    db_session.add(trip)
    await db_session.flush()
    day1 = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    day2 = TripDay(trip_id=trip.id, day_number=2, title="Day 2")
    db_session.add_all([day1, day2])
    await db_session.flush()
    item1 = TripItem(
        day_id=day1.id,
        position=1,
        name="Palace",
        category="sights",
        lat=12.305,
        lon=76.655,
    )
    db_session.add(item1)
    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=editor_id, role="EDITOR"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    return trip.id, day1.id, day2.id, item1.id, trip.updated_at, owner_id, editor_id, viewer_id, stranger_id


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("GET", f"/api/v1/trips/{uuid.uuid4()}/comments", None),
        ("POST", f"/api/v1/trips/{uuid.uuid4()}/comments", {"day_id": None, "body": "Hi"}),
        ("PATCH", f"/api/v1/trips/{uuid.uuid4()}/comments/{uuid.uuid4()}", {"body": "Edit"}),
        ("DELETE", f"/api/v1/trips/{uuid.uuid4()}/comments/{uuid.uuid4()}", None),
        ("GET", f"/api/v1/trips/{uuid.uuid4()}/social", None),
        ("PUT", f"/api/v1/trips/{uuid.uuid4()}/items/{uuid.uuid4()}/vote", None),
        ("DELETE", f"/api/v1/trips/{uuid.uuid4()}/items/{uuid.uuid4()}/vote", None),
    ],
)
async def test_social_routes_require_auth(client, method, path, body):
    resp = await client.request(method, path, json=body)
    assert resp.status_code == 401


async def test_comments_threads_validation_and_stranger_404(client, make_token, db_session):
    _comment_limiter._buckets.clear()
    trip_id, day1_id, day2_id, _item1_id, _orig_updated_at, owner_id, editor_id, viewer_id, stranger_id = (
        await _seed_trip(db_session)
    )
    owner_h = _headers(make_token, owner_id, "co@travio.app")
    editor_h = _headers(make_token, editor_id, "ce@travio.app")
    viewer_h = _headers(make_token, viewer_id, "cv@travio.app")
    stranger_h = _headers(make_token, stranger_id, "cs@travio.app")

    assert (await client.get(f"/api/v1/trips/{trip_id}/comments", headers=stranger_h)).status_code == 404
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=stranger_h,
            json={"day_id": None, "body": "Hi"},
        )
    ).status_code == 404

    r_viewer = await client.post(
        f"/api/v1/trips/{trip_id}/comments",
        headers=viewer_h,
        json={"day_id": str(day1_id), "body": "  <script>hi</script>  "},
    )
    assert r_viewer.status_code == 201
    c_viewer = r_viewer.json()
    assert c_viewer["body"] == "<script>hi</script>"
    assert c_viewer["author"]["display_name"] == "Meera"

    r_editor = await client.post(
        f"/api/v1/trips/{trip_id}/comments",
        headers=editor_h,
        json={"day_id": None, "body": "General chat msg"},
    )
    assert r_editor.status_code == 201
    c_editor = r_editor.json()

    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            json={"day_id": str(day2_id), "body": "Start late on day 2"},
        )
    ).status_code == 201

    day1_list = (
        await client.get(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            params={"day_id": str(day1_id)},
        )
    ).json()["items"]
    assert [c["id"] for c in day1_list] == [c_viewer["id"]]

    gen_list = (
        await client.get(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            params={"day_id": "general"},
        )
    ).json()["items"]
    assert [c["id"] for c in gen_list] == [c_editor["id"]]

    # day_id from another trip -> 404
    other_trip = Trip(owner_id=owner_id, title="Other", num_days=1, travelers=1)
    db_session.add(other_trip)
    await db_session.flush()
    other_day = TripDay(trip_id=other_trip.id, day_number=1, title="Other Day 1")
    db_session.add(other_day)
    await db_session.commit()
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            json={"day_id": str(other_day.id), "body": "Wrong trip"},
        )
    ).status_code == 404
    assert (
        await client.get(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            params={"day_id": str(other_day.id)},
        )
    ).status_code == 404

    for bad in ("", "   ", "x" * 1001):
        assert (
            await client.post(
                f"/api/v1/trips/{trip_id}/comments",
                headers=owner_h,
                json={"day_id": None, "body": bad},
            )
        ).status_code == 422


async def test_comment_author_edit_and_owner_or_author_delete(client, make_token, db_session):
    _comment_limiter._buckets.clear()
    trip_id, day1_id, _d2, _item1_id, _u, owner_id, editor_id, viewer_id, _s = await _seed_trip(
        db_session
    )
    owner_h = _headers(make_token, owner_id, "co@travio.app")
    editor_h = _headers(make_token, editor_id, "ce@travio.app")
    viewer_h = _headers(make_token, viewer_id, "cv@travio.app")

    c_viewer = (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=viewer_h,
            json={"day_id": str(day1_id), "body": "Viewer note"},
        )
    ).json()
    c_editor = (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=editor_h,
            json={"day_id": None, "body": "Editor note"},
        )
    ).json()

    # Only author can edit (owner and editor get 403)
    assert (
        await client.patch(
            f"/api/v1/trips/{trip_id}/comments/{c_viewer['id']}",
            headers=owner_h,
            json={"body": "Hacked"},
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/trips/{trip_id}/comments/{c_viewer['id']}",
            headers=editor_h,
            json={"body": "Hacked"},
        )
    ).status_code == 403

    edit_ok = await client.patch(
        f"/api/v1/trips/{trip_id}/comments/{c_viewer['id']}",
        headers=viewer_h,
        json={"body": "Edited by Meera"},
    )
    assert edit_ok.status_code == 200
    assert edit_ok.json()["body"] == "Edited by Meera"
    assert edit_ok.json()["edited_at"] is not None

    # Editor cannot delete someone else's -> 403; author deletes -> 204; owner deletes someone else's -> 204
    assert (
        await client.delete(
            f"/api/v1/trips/{trip_id}/comments/{c_viewer['id']}",
            headers=editor_h,
        )
    ).status_code == 403
    assert (
        await client.delete(
            f"/api/v1/trips/{trip_id}/comments/{c_viewer['id']}",
            headers=viewer_h,
        )
    ).status_code == 204
    assert (
        await client.delete(
            f"/api/v1/trips/{trip_id}/comments/{c_editor['id']}",
            headers=owner_h,
        )
    ).status_code == 204


async def test_deleted_comment_edit_409_and_redelete_204(client, make_token, db_session):
    _comment_limiter._buckets.clear()
    trip_id, day1_id, _d2, _item1_id, _u, _o, _e, viewer_id, _s = await _seed_trip(db_session)
    viewer_h = _headers(make_token, viewer_id, "cv@travio.app")

    c_viewer = (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=viewer_h,
            json={"day_id": str(day1_id), "body": "Soon gone"},
        )
    ).json()

    assert (
        await client.delete(
            f"/api/v1/trips/{trip_id}/comments/{c_viewer['id']}",
            headers=viewer_h,
        )
    ).status_code == 204

    listed = (
        await client.get(
            f"/api/v1/trips/{trip_id}/comments",
            headers=viewer_h,
            params={"day_id": str(day1_id)},
        )
    ).json()["items"]
    assert listed[0]["deleted"] is True
    assert listed[0]["body"] == ""

    edit_deleted = await client.patch(
        f"/api/v1/trips/{trip_id}/comments/{c_viewer['id']}",
        headers=viewer_h,
        json={"body": "Try again"},
    )
    assert edit_deleted.status_code == 409
    assert edit_deleted.json()["code"] == "comment_deleted"

    redelete = await client.delete(
        f"/api/v1/trips/{trip_id}/comments/{c_viewer['id']}",
        headers=viewer_h,
    )
    assert redelete.status_code == 204


async def test_social_actions_preserve_trip_updated_at(client, make_token, db_session):
    _comment_limiter._buckets.clear()
    trip_id, day1_id, _d2, item1_id, orig_updated_at, owner_id, _e, viewer_id, _s = await _seed_trip(
        db_session
    )
    owner_h = _headers(make_token, owner_id, "co@travio.app")
    viewer_h = _headers(make_token, viewer_id, "cv@travio.app")

    c1 = (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=viewer_h,
            json={"day_id": str(day1_id), "body": "Hello"},
        )
    ).json()
    await client.patch(
        f"/api/v1/trips/{trip_id}/comments/{c1['id']}",
        headers=viewer_h,
        json={"body": "Hello edited"},
    )
    await client.delete(
        f"/api/v1/trips/{trip_id}/comments/{c1['id']}",
        headers=owner_h,
    )
    await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=viewer_h)
    await client.delete(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=viewer_h)

    fresh_trip = await db_session.get(Trip, trip_id)
    await db_session.refresh(fresh_trip)
    assert fresh_trip.updated_at == orig_updated_at


async def test_comments_pagination_limit_and_before(client, make_token, db_session):
    _comment_limiter._buckets.clear()
    trip_id, day1_id, *_ = await _seed_trip(db_session)
    trip_obj = await db_session.get(Trip, trip_id)
    owner_h = _headers(make_token, trip_obj.owner_id, "co@travio.app")

    for idx in range(5):
        resp = await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            json={"day_id": str(day1_id), "body": f"Msg {idx}"},
        )
        assert resp.status_code == 201
        await asyncio.sleep(0.015)

    page1 = (
        await client.get(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            params={"day_id": str(day1_id), "limit": 3},
        )
    ).json()
    assert [c["body"] for c in page1["items"]] == ["Msg 2", "Msg 3", "Msg 4"]
    assert page1["has_more"] is True

    page2 = (
        await client.get(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            params={
                "day_id": str(day1_id),
                "limit": 3,
                "before": page1["items"][0]["created_at"],
            },
        )
    ).json()
    assert [c["body"] for c in page2["items"]] == ["Msg 0", "Msg 1"]
    assert page2["has_more"] is False


async def test_comments_rate_limit(client, make_token, db_session, monkeypatch):
    _comment_limiter._buckets.clear()
    monkeypatch.setenv("COMMENTS_PER_MINUTE", "3")
    get_settings.cache_clear()
    trip_id, day1_id, *_ = await _seed_trip(db_session)
    trip_obj = await db_session.get(Trip, trip_id)
    owner_h = _headers(make_token, trip_obj.owner_id, "co@travio.app")

    for idx in range(3):
        assert (
            await client.post(
                f"/api/v1/trips/{trip_id}/comments",
                headers=owner_h,
                json={"day_id": str(day1_id), "body": f"Msg {idx}"},
            )
        ).status_code == 201

    rl_resp = await client.post(
        f"/api/v1/trips/{trip_id}/comments",
        headers=owner_h,
        json={"day_id": str(day1_id), "body": "Too fast"},
    )
    assert rl_resp.status_code == 429
    assert rl_resp.json()["code"] == "rate_limited"
    _comment_limiter._buckets.clear()


async def test_social_responses_never_leak_emails(client, make_token, db_session):
    _comment_limiter._buckets.clear()
    trip_id, day1_id, _d2, item1_id, _u, owner_id, editor_id, viewer_id, _s = await _seed_trip(
        db_session
    )
    forbidden = {"co@travio.app", "ce@travio.app", "cv@travio.app", "cs@travio.app"}
    owner_h = _headers(make_token, owner_id, "co@travio.app")
    viewer_h = _headers(make_token, viewer_id, "cv@travio.app")

    c_post = await client.post(
        f"/api/v1/trips/{trip_id}/comments",
        headers=viewer_h,
        json={"day_id": str(day1_id), "body": "Checking emails"},
    )
    _assert_no_emails(c_post.json(), forbidden)

    c_patch = await client.patch(
        f"/api/v1/trips/{trip_id}/comments/{c_post.json()['id']}",
        headers=viewer_h,
        json={"body": "Edited check"},
    )
    _assert_no_emails(c_patch.json(), forbidden)

    c_list = await client.get(
        f"/api/v1/trips/{trip_id}/comments",
        headers=owner_h,
        params={"day_id": str(day1_id)},
    )
    _assert_no_emails(c_list.json(), forbidden)

    v_put = await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=viewer_h)
    _assert_no_emails(v_put.json(), forbidden)

    summary = await client.get(f"/api/v1/trips/{trip_id}/social", headers=owner_h)
    _assert_no_emails(summary.json(), forbidden)

    v_del = await client.delete(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=viewer_h)
    _assert_no_emails(v_del.json(), forbidden)

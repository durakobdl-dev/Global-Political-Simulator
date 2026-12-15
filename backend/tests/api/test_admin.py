"""Phase 14 — key-gated admin API pin tests."""
from app.core.config import settings
from app.models.admin import get_sim_state


def admin_key():
    return {"X-Admin-Key": settings.ADMIN_API_KEY}


def test_admin_requires_key(client, db_session):
    assert client.post("/api/admin/simulation/pause").status_code == 403
    ok = client.post("/api/admin/simulation/pause", headers=admin_key())
    assert ok.status_code == 200
    assert get_sim_state(db_session).paused is True


def test_admin_wrong_key_rejected(client):
    r = client.post("/api/admin/simulation/pause", headers={"X-Admin-Key": "nope"})
    assert r.status_code == 403


def test_admin_resume(client, db_session):
    client.post("/api/admin/simulation/pause", headers=admin_key())
    r = client.post("/api/admin/simulation/resume", headers=admin_key())
    assert r.status_code == 200 and r.json()["paused"] is False
    assert get_sim_state(db_session).paused is False


def test_set_time(client, db_session):
    r = client.post("/api/admin/time/set", json={"date": "1995-06-01"},
                    headers=admin_key())
    assert r.status_code == 200
    assert get_sim_state(db_session).calendar_date.isoformat() == "1995-06-01"


def test_set_time_rejects_bad_date(client):
    r = client.post("/api/admin/time/set", json={"date": "not-a-date"},
                    headers=admin_key())
    assert r.status_code == 400


def test_trigger_event_reaches_news(client):
    r = client.post(
        "/api/admin/trigger-event",
        json={"category": "economy", "payload": {"type": "recession"},
              "country_id": "DE"},
        headers=admin_key(),
    )
    assert r.status_code == 200
    items = client.get("/api/news/latest").json()
    assert any(n["title"] for n in items)


def test_trigger_event_requires_key(client):
    r = client.post("/api/admin/trigger-event",
                    json={"category": "economy", "payload": {"type": "recession"}})
    assert r.status_code == 403


def test_export_returns_world_snapshot(client, db_session):
    from app.models.country import Country
    c = Country(id="FR", name="France", gdp_usd=100.0)
    db_session.add(c)
    db_session.commit()

    r = client.get("/api/admin/export", headers=admin_key())
    assert r.status_code == 200
    body = r.json()
    assert body["sim"]["paused"] in (True, False)
    assert any(x["id"] == "FR" for x in body["countries"])


def test_edit_country_bounded_fields(client, db_session):
    from app.models.country import Country
    c = Country(id="FR", name="France", gdp_usd=100.0)
    db_session.add(c)
    db_session.commit()

    r = client.post("/api/admin/countries/FR/edit",
                    json={"gdp_usd": 250.0, "name": "France", "__danger__": 1},
                    headers=admin_key())
    assert r.status_code == 200
    db_session.expire_all()
    updated = db_session.get(Country, "FR")
    assert updated.gdp_usd == 250.0
    assert "__danger__" not in r.json()["applied"]


def test_edit_missing_country_404(client):
    r = client.post("/api/admin/countries/ZZ/edit", json={"name": "X"},
                    headers=admin_key())
    assert r.status_code == 404


def test_admin_actions_are_audited(client, db_session):
    from app.models.event import EventLog
    client.post("/api/admin/simulation/pause", headers=admin_key())
    logs = db_session.query(EventLog).filter(EventLog.category == "admin").all()
    assert any("pause" in (l.title or "") for l in logs)

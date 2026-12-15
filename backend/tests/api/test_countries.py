"""Phase 15 — countries/policy endpoints the Dashboard buttons call.

Every frontend action must map to an endpoint covered here (no stubs).
"""
from app.models.country import Country


def _seed(db_session, cid="US", **kw):
    base = dict(id=cid, name=kw.pop("name", cid))
    base.update(kw)
    base.setdefault("gdp_usd", 1.0e12)
    c = Country(**base)
    db_session.add(c)
    db_session.commit()
    return c


def test_get_country(client, db_session):
    _seed(db_session, "US", name="United States", gdp_usd=6.4e12)
    r = client.get("/api/countries/US")
    assert r.status_code == 200 and r.json()["gdp_usd"] == 6.4e12


def test_get_country_404(client, db_session):
    assert client.get("/api/countries/ZZ").status_code == 404


def test_sim_clock(client, db_session):
    r = client.get("/api/sim")
    assert r.status_code == 200
    assert r.json() == {"day": 0, "paused": False}


def test_sim_reflects_calendar(client, db_session):
    from app.models.admin import get_sim_state
    from datetime import date
    get_sim_state(db_session).calendar_date = date(1991, 6, 1)
    db_session.commit()
    assert client.get("/api/sim").json()["day"] == 151


def test_world_lists_countries(client, db_session):
    _seed(db_session, "US", name="United States")
    _seed(db_session, "FR", name="France")
    ids = [x["id"] for x in client.get("/api/world").json()]
    assert ids == ["FR", "US"]


def test_set_tax_rate(client, db_session):
    c = _seed(db_session, "US", tax_rate_pct=10.0)
    r = client.post("/api/countries/US/policy",
                   json={"action": "set_tax_rate", "value": 30.0})
    assert r.status_code == 200
    db_session.expire_all()
    assert db_session.get(Country, "US").tax_rate_pct == 30.0


def test_raise_tax_without_value_adds_five(client, db_session):
    _seed(db_session, "US", tax_rate_pct=10.0)
    r = client.post("/api/countries/US/policy",
                    json={"action": "set_tax_rate"})
    assert r.status_code == 200
    db_session.expire_all()
    assert db_session.get(Country, "US").tax_rate_pct == 15.0


def test_set_tax_rate_rejects_out_of_range(client, db_session):
    _seed(db_session, "US")
    assert client.post("/api/countries/US/policy",
                       json={"action": "set_tax_rate", "value": 120.0}
                       ).status_code == 400


def test_invest_adds_budget(client, db_session):
    c = _seed(db_session, "US", gov_budget_usd=1e9)
    r = client.post("/api/countries/US/policy",
                   json={"action": "invest", "value": 5e9})
    assert r.status_code == 200
    db_session.expire_all()
    assert db_session.get(Country, "US").gov_budget_usd == 6e9


def test_set_rd_share(client, db_session):
    _seed(db_session, "US")
    r = client.post("/api/countries/US/policy",
                    json={"action": "rd", "value": 0.05})
    assert r.status_code == 200
    db_session.expire_all()
    assert db_session.get(Country, "US").rd_share == 0.05


def test_infrastructure_invests_index(client, db_session):
    _seed(db_session, "US", gov_budget_usd=1e9)
    r = client.post("/api/countries/US/policy",
                    json={"action": "infrastructure", "target": "grid",
                          "value": 1e9})
    assert r.status_code == 200
    from app.models.infrastructure import Infrastructure
    db_session.expire_all()
    prof = db_session.get(Infrastructure, "US")
    assert prof is not None and prof.grid > 0.0


def test_declare_war_sets_relation(client, db_session):
    _seed(db_session, "US")
    _seed(db_session, "RU")
    r = client.post("/api/countries/US/policy",
                    json={"action": "declare_war", "target": "RU"})
    assert r.status_code == 200
    from app.services.diplomacy import relations as diplo
    rel = diplo.get_relation(db_session, "US", "RU")
    assert rel.at_war is True


def test_make_peace(client, db_session):
    _seed(db_session, "US")
    _seed(db_session, "RU")
    client.post("/api/countries/US/policy",
                json={"action": "declare_war", "target": "RU"})
    r = client.post("/api/countries/US/policy",
                    json={"action": "make_peace", "target": "RU"})
    assert r.status_code == 200
    from app.services.diplomacy import relations as diplo
    rel = diplo.get_relation(db_session, "US", "RU")
    assert rel.at_war is False


def test_treaty(client, db_session):
    _seed(db_session, "US")
    _seed(db_session, "FR")
    r = client.post("/api/countries/US/policy",
                    json={"action": "treaty", "target": "FR"})
    assert r.status_code == 200
    from app.services.diplomacy import relations as diplo
    rel = diplo.get_relation(db_session, "US", "FR")
    assert rel.score >= 0


def test_unknown_action_400(client, db_session):
    _seed(db_session, "US")
    assert client.post("/api/countries/US/policy",
                       json={"action": "fly"}).status_code == 400


def test_policy_on_missing_country_404(client, db_session):
    assert client.post("/api/countries/ZZ/policy",
                       json={"action": "invest"}).status_code == 404


def test_regions_endpoint_lists_allocated_regions(client, db_session):
    from app.services.regions.engine import allocate_regions
    c = _seed(db_session, "US", name="United States",
              population=100_000, gdp_usd=8.0e12)
    n = len(allocate_regions(c, db_session))
    db_session.commit()
    r = client.get("/api/countries/US/regions")
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) == n
    assert sum(x["weight"] for x in rows) == 1.0
    assert all(x["name"].startswith("Region") for x in rows)


def test_regions_endpoint_empty_country_returns_empty(client, db_session):
    _seed(db_session, "FR", name="France")
    r = client.get("/api/countries/FR/regions")
    assert r.status_code == 200 and r.json() == []


def test_regions_endpoint_missing_country_404(client, db_session):
    assert client.get("/api/countries/ZZ/regions").status_code == 404

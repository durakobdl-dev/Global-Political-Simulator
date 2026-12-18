"""Deterministic relation seeding for simulation fixtures.

No RNG: bands pin (score, baseline) and power_ratio derives from GDP
exactly like sector weights derive from gdp_per_capita. Guards: far and
tense_no_war bands must stay above the -70 war threshold so wars do
not rain; delayed bands cross it only via mean-reversion drift.
"""
from app.services.diplomacy.relation_seed import (
    RELATION_SEEDS, seed_relations, relation_seed_rows, _BANDS)

GDP = {
    "US": 6.4e12, "JP": 3.44e12, "IN": 2.9e11, "ID": 1.2e11,
    "CA": 5.6e11, "CN": 3.99e11, "DE": 2.0e12, "FR": 1.32e12,
    "VE": 5.0e10, "CL": 3.5e10, "GR": 9.0e10, "PT": 9.0e10,
}


def _row(rows, a, b):
    return next(r for r in rows
                if {r["a_id"], r["b_id"]} == {a, b})


def test_seed_rows_canonical_and_derived():
    rows = relation_seed_rows(GDP)
    assert len(rows) == len(RELATION_SEEDS)
    for row in rows:
        assert row["a_id"] < row["b_id"], "canonical ordering"
        # power_ratio follows the stored b/a convention
        assert row["power_ratio"] == GDP[row["b_id"]] / GDP[row["a_id"]]


def test_bands_match_design():
    rows = relation_seed_rows(GDP)
    r = _row(rows, "US", "JP")
    assert (r["score"], r["baseline"]) == _BANDS["immediate"]
    r = _row(rows, "DE", "FR")
    assert (r["score"], r["baseline"]) == _BANDS["delayed_cross_40"]
    r = _row(rows, "GR", "PT")
    assert (r["score"], r["baseline"]) == _BANDS["far"]
    r = _row(rows, "CN", "US")
    assert (r["score"], r["baseline"]) == _BANDS["tense_no_war"]


def test_far_and_tense_stay_above_threshold():
    """Guards: wars must not rain — the no-war bands never reach -70
    (drift moves the score toward its own baseline, which is pinned)."""
    rows = relation_seed_rows(GDP)
    for r in rows:
        if _row(rows, "GR", "PT") is r or _row(rows, "CN", "US") is r:
            assert max(r["score"], r["baseline"]) > -70.0


def test_seed_relations_deterministic(db_session):
    rows = relation_seed_rows(GDP)
    g1 = [dict(r) for r in rows]
    assert relation_seed_rows(GDP) == g1, "no RNG: identical input -> identical rows"
    n = seed_relations(db_session, GDP)
    assert n == len(rows)


def test_seed_relations_adds_rows(db_session):
    from app.models.diplomacy import BilateralRelation
    n = seed_relations(db_session, GDP)
    assert db_session.query(BilateralRelation).count() == n

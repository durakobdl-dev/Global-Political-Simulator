"""Deterministic relation seeding for simulation fixtures.

Seeds a hand-picked subset of BilateralRelation rows so a 12-month
combat-phase validation run has wars to show: without any relation
rows the decision engine has no target and the whole diplomacy/military
channel sleeps (0 wars, empty at-war set).

No RNG, same discipline as the sector/approval seed channel: the
score/baseline come from named tension bands, and power_ratio is
derived from GDP exactly like sector weights derive from
gdp_per_capita (data-derived, not hand-tuned per pair).

Band design — the decision engine declares war when the querying side
sees score < -70 and ratio > 1.3 (drift pulls score to its baseline):

* ``immediate`` / ``near_threshold``: score -80, below the threshold
  on day 1;
* ``delayed_cross_40`` / ``delayed_cross_69``: score -65 drifting to
  -80 / -75, so mean reversion itself crosses -70 on day ~41 / ~69 —
  war as a consequence of ordinary diplomacy;
* ``far``: -30/-30, drifts to itself, never near the threshold
  (guards: wars must not rain);
* ``tense_no_war``: -60/-60, tense but pinned by its own baseline:
  high tension without a war (guards: the power ratio alone must not
  start wars).

After any war ending the baseline is re-anchored to 0 (peace), so
drift cannot pull the pair back through -70: no endless re-war flow.
"""
from __future__ import annotations

from typing import Mapping, Sequence

# (country a, country b, tension band)
RELATION_SEEDS: Sequence = [
    # day-1 wars: two decisive, one near-threshold (slowest step)
    ("US", "JP", "immediate"),
    ("IN", "ID", "immediate"),
    ("CA", "CN", "near_threshold"),
    # drift-delayed wars: ordinary diplomacy crosses the threshold
    ("DE", "FR", "delayed_cross_40"),
    ("VE", "CL", "delayed_cross_69"),
    # guards: tension without war
    ("GR", "PT", "far"),
    ("CN", "US", "tense_no_war"),
]

# band -> (score, baseline)
_BANDS = {
    "immediate": (-80.0, -80.0),
    "near_threshold": (-80.0, -80.0),
    "delayed_cross_40": (-65.0, -80.0),
    "delayed_cross_69": (-65.0, -75.0),
    "far": (-30.0, -30.0),
    "tense_no_war": (-60.0, -60.0),
}


def relation_seed_rows(gdp: Mapping[str, float],
                       pairs: Sequence = RELATION_SEEDS) -> list:
    """Deterministic BilateralRelation row dicts for the seeded pairs.

    power_ratio = gdp[b] / gdp[a] with the canonical a < b ordering —
    the decision engine's stored convention (b_id/a_id; the querying
    side inverts when it is a_id).
    """
    rows = []
    for a, b, band in pairs:
        aa, bb = (a, b) if a < b else (b, a)
        score, baseline = _BANDS[band]
        rows.append({
            "a_id": aa,
            "b_id": bb,
            "score": score,
            "baseline": baseline,
            "power_ratio": gdp[bb] / gdp[aa],
        })
    return rows


def seed_relations(session, gdp: Mapping[str, float]) -> int:
    """Add the seeded relation rows to a session; returns the row count."""
    from app.models.diplomacy import BilateralRelation

    rows = relation_seed_rows(gdp)
    for row in rows:
        session.add(BilateralRelation(**row))
    session.flush()
    return len(rows)

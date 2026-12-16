"""Trade engine — closed system: one country's surplus is the other's deficit.

Flow heuristic: the larger economy is the net exporter. Per-tick trade
volume = a fraction of the smaller partner's GDP, scaled by complementarity
(resource-rich ↔ industrialised proxy). Trade agreements (Task 11.2) pass
``tariff`` to cut the volume penalty.

Modified signature: when rel_map is provided, tariff/sanction lookups
use the in-memory dict instead of session.query.
"""
from app.services.diplomacy.relations import _canonical

TRADE_SHARE = 0.02   # share of smaller partner GDP traded per tick


def _complementarity(a, b) -> float:
    """1.0 identical economies, 1.15 complementary (different GDP scale)."""
    small, big = min(a.gdp_usd, b.gdp_usd), max(a.gdp_usd, b.gdp_usd)
    if big <= 0:
        return 1.0
    ratio = small / big
    return 1.0 + (0.15 if ratio < 0.2 else 0.0)


def apply_trade(country, counterparties, tariff: float = 0.05, day: int = 0,
                logistics_mult: float = 1.0, rel_map=None):
    for other in counterparties:
        eff_tariff = tariff
        mult = 1.0
        if rel_map is not None:
            from app.services.diplomacy.relations import trade_flags, SANCTION_FACTOR
            a_id, b_id = (country.id, other.id) if country.id < other.id else (other.id, country.id)
            eff_tariff, sanctioned = trade_flags_from_map(rel_map, a_id, b_id)
            if sanctioned:
                mult = SANCTION_FACTOR
        small, big = min(country, other, key=lambda c: c.gdp_usd or 0), \
                    max(country, other, key=lambda c: c.gdp_usd or 0)
        volume = (small.gdp_usd or 0.0) * TRADE_SHARE * _complementarity(country, other)
        volume *= max(0.0, 1.0 - eff_tariff) * logistics_mult * mult
        flow = (big, small) if (country is big) else (small, big)
        exporter, importer = flow
        exporter.trade_balance += volume
        importer.trade_balance -= volume
        exporter.trade_revenue += volume * 0.01  # export tax margin


def trade_flags_from_map(rel_map: dict, a_id: str, b_id: str) -> tuple:
    """Effective (tariff, sanctioned) pair using an in-memory rel_map.

    rel_map keys are canonical (a<b) tuples mapping to BilateralRelation
    objects. Avoids session.query() every tick."""
    aa, bb = _canonical(a_id, b_id)
    rel = rel_map.get((aa, bb)) or rel_map.get((bb, aa))
    if rel is None:
        return 0.05, False
    tariff = 0.025 if rel.trade_agreement else 0.05
    return tariff, bool(rel.sanctions)
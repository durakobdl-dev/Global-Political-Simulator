"""Trade engine — closed system: one country's surplus is the other's deficit.

Flow heuristic: the larger economy is the net exporter. Per-tick trade
volume = a fraction of the smaller partner's GDP, scaled by complementarity
(resource-rich ↔ industrialised proxy). Trade agreements (Task 11.2) pass
``tariff`` to cut the volume penalty.

Modified signature: when rel_map is provided, tariff/sanction lookups
use the in-memory dict instead of session.query.
"""
from app.services.diplomacy.relations import _canonical, SANCTION_FACTOR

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
    c_id = country.id
    c_gdp = country.gdp_usd or 0.0
    for other in counterparties:
        eff_tariff = tariff
        mult = 1.0
        if rel_map is not None:
            # rel_map holds only canonical (a<b) keys: one lookup.
            a_id, b_id = (c_id, other.id) if c_id < other.id else (other.id, c_id)
            rel = rel_map.get((a_id, b_id))
            if rel is None:
                eff_tariff = 0.05
            else:
                eff_tariff = 0.025 if rel.trade_agreement else 0.05
                if rel.sanctions:
                    mult = SANCTION_FACTOR
        o_gdp = other.gdp_usd or 0.0
        # volume base: smaller GDP (inlined min with or-0.0 semantics)
        small, big = (o_gdp, c_gdp) if c_gdp >= o_gdp else (c_gdp, o_gdp)
        # complementarity inlined from _complementarity (raw min/max, 1.15x
        # when the ratio is < 0.2)
        comp = 1.0 if big <= 0 else (1.15 if small / big < 0.2 else 1.0)
        volume = small * TRADE_SHARE * comp
        volume *= max(0.0, 1.0 - eff_tariff) * logistics_mult * mult
        # exporter/importer: the larger economy is the net exporter; when
        # GDPs are equal the caller's country is the exporter (original flow).
        exporter, importer = (country, other)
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
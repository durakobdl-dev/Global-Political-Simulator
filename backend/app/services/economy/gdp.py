"""GDP calculation by sectors.

``compute_gdp`` = sum(sector.output_base * sector.productivity) * tech_mult.
``gdp_per_capita = gdp / population``.
"""
from dataclasses import dataclass


@dataclass
class Sector:
    output_base: float
    productivity: float = 1.0


def compute_gdp(country, sectors: dict, tech_mult: float = 1.0) -> float:
    total = sum(s.output_base * s.productivity for s in sectors.values())
    return total * tech_mult


def gdp_per_capita(country, gdp: float) -> float:
    return gdp / country.population if country.population else 0.0


def sectors_from_payload(payload):
    """Normalize a sectors mapping to {name: Sector}.

    Values may already be Sector instances or plain dicts
    (autosave/seed JSON format: {output_base, productivity}).
    """
    out = {}
    for name, s in (payload or {}).items():
        if isinstance(s, Sector):
            out[name] = s
        else:
            out[name] = Sector(
                output_base=s["output_base"],
                productivity=s.get("productivity", 1.0),
            )
    return out

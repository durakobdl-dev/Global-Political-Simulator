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

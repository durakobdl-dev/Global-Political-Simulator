"""Deterministic sector generation in the 1991 seed builder."""
import pytest

from scripts.build_seed_1991 import sectors_for_gdp, approval_for


def test_sectors_for_gdp_sum_to_gdp():
    s = sectors_for_gdp(6.396e12, 253_000_000)
    total = sum(v["output_base"] * v["productivity"] for v in s.values())
    assert total == pytest.approx(6.396e12, rel=1e-12)
    assert set(s) == {"agriculture", "industry", "services"}


def test_sectors_for_gdp_income_bands():
    rich = sectors_for_gdp(1.0e12, 1_000_000)   # gdp_pp = 1e6 -> high band
    poor = sectors_for_gdp(1.0e12, 100_000_000)  # gdp_pp = 1e4  -> low band
    assert rich["services"]["output_base"] > rich["agriculture"]["output_base"]
    assert poor["agriculture"]["output_base"] > poor["services"]["output_base"]


def test_sectors_for_gdp_deterministic():
    assert sectors_for_gdp(1.23e11, 42_000_000) == sectors_for_gdp(1.23e11, 42_000_000)


def test_approval_within_30_70_bands():
    """Задача 3: approval сид-расброс в [30, 70] по политическому строю."""
    for system in ("parliamentary", "presidential", "socialist", "monarchy",
                   "theocratic", "military", "special_admin"):
        a = approval_for(system, 50.0)
        assert 30.0 <= a <= 70.0, f"{system} -> {a}"


def test_approval_spreads_across_systems():
    # Не все страны должны сидеть на одной отметке: строй дает разброс.
    values = {approval_for(s, 50.0) for s in
              ("parliamentary", "presidential", "socialist",
               "theocratic", "military")}
    assert len(values) >= 3, f"too little spread: {values}"


def test_approval_corruption_penalty():
    # Высокая коррупция -> ниже approval; чистые страны выше (в пределах 30-70).
    clean = approval_for("parliamentary", 20.0)
    dirty = approval_for("parliamentary", 80.0)
    assert clean > dirty
    assert 30.0 <= dirty <= 70.0 and 30.0 <= clean <= 70.0


def test_approval_deterministic():
    assert approval_for("military", 55.0) == approval_for("military", 55.0)


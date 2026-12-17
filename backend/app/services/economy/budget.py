"""Budget & debt — stability-critical. Per-tick (daily) update.

Revenue = tax_rate * GDP (+ trade revenue). Expenditure = wage bill +
defense + subsidies. A deficit adds to ``public_debt``; interest accrues
at ``INTEREST_PCT`` of debt. Debt-to-GDP > 90% triggers deterministic
austerity that caps the deficit at zero so the debt stays bounded
(``debt < 5 * GDP`` across 30 ticks, the Task 5.2 pin).

Вариант А (debt floor): the debt never goes below 0. A surplus first
pays the debt down; any excess above full paydown accumulates in
``reserves_usd`` instead of compounding a negative debt (which the
old 1%/day interest used to snowball into the −38.5x artifact).
"""
INTEREST_PCT = 0.01          # daily accrual, 1% of outstanding debt
AUSTERITY_DEBT_GDP = 0.90   # trigger threshold
AUSTERITY_CAP = 0.0        # max deficit fraction of GDP when austere

WAGE_BILL_SHARE = 0.10
DEFENSE_SHARE = 0.02
SUBSIDY_SHARE = 0.02


def update_budget_debt(country) -> float:
    gdp = country.gdp_usd or 0.0
    tax_rate = (country.tax_rate_pct or 0.0) / 100.0

    revenue = tax_rate * gdp + (country.trade_revenue or 0.0)
    expenditure = gdp * (WAGE_BILL_SHARE + DEFENSE_SHARE + SUBSIDY_SHARE)
    deficit = expenditure - revenue

    austere = (country.public_debt_usd or 0.0) > AUSTERITY_DEBT_GDP * gdp
    if austere:
        # austerity caps the net spending; only a bounded fraction of GDP
        # may be added, and the default AUSTERITY_CAP adds nothing.
        deficit = min(deficit, AUSTERITY_CAP * gdp)

    interest = (country.public_debt_usd or 0.0) * INTEREST_PCT
    raw = (country.public_debt_usd or 0.0) + deficit + interest
    if raw >= 0.0:
        country.public_debt_usd = raw
    else:
        # Вариант А: floor debt at 0; surplus above paydown → reserves.
        country.reserves_usd = (country.reserves_usd or 0.0) + (-raw)
        country.public_debt_usd = 0.0
    # reset the trade revenue bucket for the next tick
    country.trade_revenue = 0.0
    return deficit

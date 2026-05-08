"""Single stock future fair-value pricing via cost-of-carry with discrete dividends.

Model:
    F(0,T) = [S0 - PV(D)] * exp((r + b) * T)
    PV(D)  = sum_i D_i * exp(-r * t_i)   for ex-div dates t_i in (0, T]

where:
    S0 = spot price
    r  = continuously compounded annual risk-free rate
    b  = continuously compounded annual borrow/repo cost (0 if not specified)
    T  = year fraction to maturity (ACT/365)
    D_i, t_i = discrete dividend amount and its ex-date offset in years

Day count: ACT/365.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Dividend:
    ex_date: date
    amount: float
    source: str = "declared"        # "declared" | "implied"
    confidence: str = "high"        # "high" | "medium" | "low"
    method: str = ""                # description of how this was derived


@dataclass(frozen=True)
class PricingInputs:
    spot: float
    valuation_date: date
    maturity_date: date
    risk_free_rate: float            # continuously compounded, decimal (e.g. 0.0525)
    borrow_rate: float = 0.0         # continuously compounded, decimal
    dividends: tuple[Dividend, ...] = ()


@dataclass(frozen=True)
class PricingResult:
    fair_value: float
    spot: float
    pv_dividends: float
    days_to_maturity: int
    year_fraction: float
    risk_free_rate: float
    borrow_rate: float
    dividends_used: tuple[Dividend, ...]
    basis: float                     # fair_value - spot


def year_fraction(start: date, end: date) -> float:
    return (end - start).days / 365.0


def pv_dividends(
    dividends: tuple[Dividend, ...],
    valuation_date: date,
    maturity_date: date,
    risk_free_rate: float,
) -> tuple[float, tuple[Dividend, ...]]:
    """Discount dividends with ex-date in (valuation_date, maturity_date]."""
    used: list[Dividend] = []
    pv = 0.0
    for d in dividends:
        if d.ex_date <= valuation_date or d.ex_date > maturity_date:
            continue
        t_i = year_fraction(valuation_date, d.ex_date)
        pv += d.amount * math.exp(-risk_free_rate * t_i)
        used.append(d)
    return pv, tuple(used)


def price_future(inputs: PricingInputs) -> PricingResult:
    if inputs.maturity_date <= inputs.valuation_date:
        raise ValueError("maturity_date must be after valuation_date")
    if inputs.spot <= 0:
        raise ValueError("spot must be positive")

    T = year_fraction(inputs.valuation_date, inputs.maturity_date)
    pv_d, used = pv_dividends(
        inputs.dividends,
        inputs.valuation_date,
        inputs.maturity_date,
        inputs.risk_free_rate,
    )
    carry = math.exp((inputs.risk_free_rate + inputs.borrow_rate) * T)
    fair = (inputs.spot - pv_d) * carry

    return PricingResult(
        fair_value=fair,
        spot=inputs.spot,
        pv_dividends=pv_d,
        days_to_maturity=(inputs.maturity_date - inputs.valuation_date).days,
        year_fraction=T,
        risk_free_rate=inputs.risk_free_rate,
        borrow_rate=inputs.borrow_rate,
        dividends_used=used,
        basis=fair - inputs.spot,
    )

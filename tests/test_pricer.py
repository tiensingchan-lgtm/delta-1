"""Tests for pricer math. Pure unit tests — no network."""

import math
from datetime import date

import pytest

from pricer import (
    Dividend,
    PricingInputs,
    price_future,
    pv_dividends,
    year_fraction,
)


VAL = date(2026, 1, 1)


def _inputs(spot=100.0, mat=date(2026, 7, 1), r=0.05, b=0.0, divs=()) -> PricingInputs:
    return PricingInputs(
        spot=spot,
        valuation_date=VAL,
        maturity_date=mat,
        risk_free_rate=r,
        borrow_rate=b,
        dividends=divs,
    )


def test_no_dividends_no_borrow_matches_textbook():
    """F = S * exp(r*T) when there are no dividends and no borrow."""
    res = price_future(_inputs(spot=100.0, mat=date(2027, 1, 1), r=0.05))
    expected = 100.0 * math.exp(0.05 * (365 / 365))
    assert res.fair_value == pytest.approx(expected, rel=1e-12)
    assert res.pv_dividends == 0.0
    assert res.basis == pytest.approx(expected - 100.0, rel=1e-12)


def test_borrow_increases_fair_value():
    no_borrow = price_future(_inputs(b=0.0)).fair_value
    with_borrow = price_future(_inputs(b=0.01)).fair_value
    assert with_borrow > no_borrow


def test_dividends_decrease_fair_value():
    div = Dividend(ex_date=date(2026, 4, 1), amount=2.0)
    base = price_future(_inputs()).fair_value
    with_div = price_future(_inputs(divs=(div,))).fair_value
    assert with_div < base


def test_pv_dividends_discounts_correctly():
    div = Dividend(ex_date=date(2026, 7, 1), amount=2.0)  # ~half year out
    pv, used = pv_dividends((div,), VAL, date(2027, 1, 1), risk_free_rate=0.05)
    t = year_fraction(VAL, div.ex_date)
    assert pv == pytest.approx(2.0 * math.exp(-0.05 * t), rel=1e-12)
    assert used == (div,)


def test_dividends_outside_window_excluded():
    before = Dividend(ex_date=date(2025, 12, 15), amount=1.0)
    after = Dividend(ex_date=date(2026, 8, 1), amount=1.0)
    on_maturity = Dividend(ex_date=date(2026, 7, 1), amount=1.0)  # boundary: included
    res = price_future(
        _inputs(mat=date(2026, 7, 1), divs=(before, after, on_maturity))
    )
    assert res.dividends_used == (on_maturity,)


def test_maturity_must_be_in_future():
    with pytest.raises(ValueError):
        price_future(_inputs(mat=VAL))


def test_zero_time_to_maturity_rejected():
    with pytest.raises(ValueError):
        price_future(_inputs(mat=date(2025, 12, 31)))


def test_invalid_spot_rejected():
    with pytest.raises(ValueError):
        price_future(_inputs(spot=0.0))


def test_known_value_six_months_5pct_rate():
    """Spot=100, r=5%, T=0.5y, no divs/borrow -> F = 100 * exp(0.025) ~= 102.5315"""
    res = price_future(
        PricingInputs(
            spot=100.0,
            valuation_date=date(2026, 1, 1),
            maturity_date=date(2026, 7, 2),  # 182 days = 0.4986y
            risk_free_rate=0.05,
        )
    )
    T = 182 / 365.0
    expected = 100.0 * math.exp(0.05 * T)
    assert res.fair_value == pytest.approx(expected, rel=1e-12)
    assert res.year_fraction == pytest.approx(T, rel=1e-12)
    assert res.days_to_maturity == 182

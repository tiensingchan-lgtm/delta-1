"""Tests for dividend cadence detection and projection. Pure — no network."""

from datetime import date, timedelta

import pytest

from dividend_forecast import project_future_dividends
from pricer import Dividend


def _quarterly_history(start: date, count: int, amount: float = 0.25) -> tuple[Dividend, ...]:
    """Generate `count` quarterly dividends starting from `start`."""
    return tuple(
        Dividend(ex_date=start + timedelta(days=91 * i), amount=amount, source="declared")
        for i in range(count)
    )


def test_no_history_returns_empty():
    proj, summary = project_future_dividends(
        history=(), valuation_date=date(2026, 1, 1), maturity_date=date(2026, 12, 31)
    )
    assert proj == ()
    assert summary.confidence == "n/a"
    assert summary.cadence_label == "n/a"


def test_single_dividend_insufficient_for_cadence():
    history = (Dividend(ex_date=date(2025, 8, 10), amount=0.25),)
    proj, summary = project_future_dividends(
        history=history,
        valuation_date=date(2026, 1, 1),
        maturity_date=date(2026, 12, 31),
    )
    assert proj == ()
    assert summary.confidence == "n/a"
    assert summary.history_count == 1


def test_quarterly_cadence_detected_and_projected():
    history = _quarterly_history(date(2024, 2, 15), count=8)
    val = date(2026, 1, 15)
    mat = date(2026, 12, 31)
    proj, summary = project_future_dividends(history, val, mat)

    assert summary.cadence_label == "quarterly"
    assert summary.confidence == "high"
    assert 80 <= summary.median_interval_days <= 100
    assert len(proj) >= 3  # at least 3 quarters in the rest of 2026
    for d in proj:
        assert val < d.ex_date <= mat
        assert d.source == "implied"
        assert d.confidence == "high"
        assert d.amount == 0.25


def test_projections_stop_at_maturity():
    history = _quarterly_history(date(2025, 1, 1), count=8)
    val = date(2026, 1, 1)
    mat = date(2026, 6, 30)
    proj, _ = project_future_dividends(history, val, mat)
    for d in proj:
        assert d.ex_date <= mat


def test_declared_dedupe_within_window():
    history = _quarterly_history(date(2024, 2, 15), count=8)
    val = date(2026, 1, 15)
    mat = date(2026, 12, 31)
    last_hist_ex = history[-1].ex_date
    expected_next = last_hist_ex + timedelta(days=91)

    declared = (Dividend(ex_date=expected_next + timedelta(days=2), amount=0.25, source="declared"),)
    proj, _ = project_future_dividends(history, val, mat, declared_in_window=declared)

    # The expected_next projection should be skipped since declared is within ±7 days
    assert all(abs((p.ex_date - declared[0].ex_date).days) > 7 for p in proj)


def test_irregular_intervals_get_low_confidence():
    history = (
        Dividend(ex_date=date(2024, 1, 15), amount=0.5),
        Dividend(ex_date=date(2024, 9, 1), amount=0.5),     # ~230 days
        Dividend(ex_date=date(2024, 11, 10), amount=0.5),   # ~70 days
        Dividend(ex_date=date(2025, 6, 1), amount=0.5),     # ~200 days
    )
    _, summary = project_future_dividends(
        history, date(2026, 1, 1), date(2026, 12, 31)
    )
    assert summary.confidence == "low"


def test_annual_cadence_classified():
    history = tuple(
        Dividend(ex_date=date(2020 + i, 5, 15), amount=1.5)
        for i in range(6)
    )
    _, summary = project_future_dividends(
        history, date(2026, 1, 1), date(2027, 6, 1)
    )
    assert summary.cadence_label == "annual"
    assert summary.confidence in ("high", "medium")


def test_uses_most_recent_amount_for_projection():
    history = (
        Dividend(ex_date=date(2025, 1, 15), amount=0.20),
        Dividend(ex_date=date(2025, 4, 15), amount=0.22),
        Dividend(ex_date=date(2025, 7, 15), amount=0.24),
        Dividend(ex_date=date(2025, 10, 15), amount=0.26),
    )
    proj, _ = project_future_dividends(
        history, date(2026, 1, 1), date(2026, 12, 31)
    )
    assert all(d.amount == 0.26 for d in proj)


def test_projections_after_valuation_only():
    history = _quarterly_history(date(2024, 1, 15), count=10)
    val = date(2026, 5, 1)
    mat = date(2027, 5, 1)
    proj, _ = project_future_dividends(history, val, mat)
    assert all(d.ex_date > val for d in proj)

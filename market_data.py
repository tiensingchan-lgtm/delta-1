"""yfinance wrappers for spot, dividends, and a short-rate proxy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional

import yfinance as yf

from dividend_forecast import CadenceSummary, project_future_dividends
from pricer import Dividend


@dataclass(frozen=True)
class MarketSnapshot:
    ticker: str
    spot: float
    currency: str
    dividends: tuple[Dividend, ...]              # declared + (optionally) implied
    cadence: CadenceSummary
    risk_free_rate: float
    risk_free_source: str
    notes: tuple[str, ...]


def get_spot(ticker: str) -> tuple[float, str]:
    t = yf.Ticker(ticker)
    fast = t.fast_info
    price = fast.get("last_price") or fast.get("regular_market_price")
    currency = fast.get("currency") or "USD"
    if price is None:
        hist = t.history(period="1d")
        if hist.empty:
            raise RuntimeError(f"No price data for {ticker}")
        price = float(hist["Close"].iloc[-1])
    return float(price), currency


def get_dividend_history(ticker: str) -> tuple[Dividend, ...]:
    """Return ALL historical dividends from yfinance, sorted ascending."""
    series = yf.Ticker(ticker).dividends
    if series is None or series.empty:
        return ()
    out: list[Dividend] = [
        Dividend(ex_date=ts.date(), amount=float(amt), source="declared", method="yfinance.dividends")
        for ts, amt in series.items()
    ]
    out.sort(key=lambda d: d.ex_date)
    return tuple(out)


def get_short_rate() -> tuple[float, str]:
    """13-week T-bill yield (^IRX) as a decimal."""
    irx = yf.Ticker("^IRX").history(period="5d")
    if irx.empty:
        return 0.05, "fallback (yfinance ^IRX unavailable)"
    pct = float(irx["Close"].iloc[-1])
    return pct / 100.0, "yfinance ^IRX (13-week T-bill)"


def snapshot(
    ticker: str,
    valuation_date: date,
    maturity_date: date,
    risk_free_override: Optional[float] = None,
    include_implied_dividends: bool = True,
) -> MarketSnapshot:
    spot, currency = get_spot(ticker)
    history = get_dividend_history(ticker)
    notes: list[str] = []

    declared_in_window = tuple(
        d for d in history if valuation_date < d.ex_date <= maturity_date
    )

    if include_implied_dividends:
        implied, cadence = project_future_dividends(
            history=history,
            valuation_date=valuation_date,
            maturity_date=maturity_date,
            declared_in_window=declared_in_window,
        )
    else:
        implied = ()
        cadence = CadenceSummary(
            history_count=len(history),
            median_interval_days=0,
            interval_std_days=0.0,
            cadence_label="n/a",
            confidence="n/a",
            last_amount=history[-1].amount if history else 0.0,
            last_ex_date=history[-1].ex_date if history else None,
            notes=("Implied dividends disabled by user.",),
        )

    if risk_free_override is not None:
        rate, source = risk_free_override, "user override"
    else:
        rate, source = get_short_rate()

    if not history:
        notes.append("No dividend history in yfinance for this ticker.")
    else:
        if declared_in_window and implied:
            notes.append(
                f"{len(declared_in_window)} declared + {len(implied)} implied dividend(s) "
                f"modelled (cadence: {cadence.cadence_label}, confidence: {cadence.confidence})."
            )
        elif implied:
            notes.append(
                f"{len(implied)} implied dividend(s) projected from history "
                f"(cadence: {cadence.cadence_label}, confidence: {cadence.confidence}). "
                "No vendor-declared future ex-dates available."
            )
        elif declared_in_window:
            notes.append(f"{len(declared_in_window)} declared dividend(s) in window. No implied projection added.")
        else:
            notes.append(
                "No dividends fall before maturity. Implied projection added none — "
                "either history is too short or the next ex-date is past maturity."
            )

    if implied:
        notes.append(
            "Implied dividends use the trailing-cadence median and the most recent paid amount. "
            "They are an estimate, not a declared payment."
        )

    merged = tuple(sorted(declared_in_window + implied, key=lambda d: d.ex_date))

    return MarketSnapshot(
        ticker=ticker.upper(),
        spot=spot,
        currency=currency,
        dividends=merged,
        cadence=cadence,
        risk_free_rate=rate,
        risk_free_source=source,
        notes=tuple(notes),
    )

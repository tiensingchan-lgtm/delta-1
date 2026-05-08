"""Pure-logic dividend projection from historical ex-date cadence.

Strategy:
  1. Take the last N historical dividends (default 8).
  2. Compute consecutive ex-date intervals; take the median.
  3. Classify cadence (quarterly / semi-annual / annual / irregular).
  4. Project the next ex-dates forward at that cadence until maturity.
  5. Use the most recent paid amount as the projected amount (flat — no growth).
  6. Tag each projected dividend with source="implied" and a confidence label
     based on how consistent the historical cadence is.

The function is pure (no I/O) — easy to unit test.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median, stdev
from typing import Sequence

from pricer import Dividend


@dataclass(frozen=True)
class CadenceSummary:
    history_count: int
    median_interval_days: int
    interval_std_days: float
    cadence_label: str           # "quarterly", "semi-annual", "annual", "~Nd", or "n/a"
    confidence: str              # "high" | "medium" | "low" | "n/a"
    last_amount: float
    last_ex_date: date | None
    notes: tuple[str, ...]


def _classify_cadence(median_days: int) -> str:
    if 80 <= median_days <= 100:
        return "quarterly"
    if 170 <= median_days <= 195:
        return "semi-annual"
    if 350 <= median_days <= 380:
        return "annual"
    return f"~{median_days}d"


def _confidence(coef_var: float, history_len: int) -> str:
    if history_len < 2:
        return "n/a"
    if coef_var < 0.10 and history_len >= 4:
        return "high"
    if coef_var < 0.25 and history_len >= 3:
        return "medium"
    return "low"


def project_future_dividends(
    history: Sequence[Dividend],
    valuation_date: date,
    maturity_date: date,
    declared_in_window: Sequence[Dividend] = (),
    history_window: int = 8,
    skip_within_days: int = 7,
) -> tuple[tuple[Dividend, ...], CadenceSummary]:
    """Project dividend ex-dates forward from the most recent historical payment.

    Args:
      history: All historical dividends (can include past + any declared future).
      valuation_date: "now"
      maturity_date: contract expiry
      declared_in_window: dividends already declared in (valuation, maturity];
        projections within ±skip_within_days of any declared ex-date are dropped.
      history_window: how many recent dividends to use for cadence detection.
      skip_within_days: tolerance for de-duping projections vs declared.
    """
    notes: list[str] = []
    if not history:
        return (), CadenceSummary(
            history_count=0, median_interval_days=0, interval_std_days=0.0,
            cadence_label="n/a", confidence="n/a",
            last_amount=0.0, last_ex_date=None,
            notes=("No dividend history found.",),
        )

    hist = sorted(history, key=lambda d: d.ex_date)
    last_ex = hist[-1].ex_date
    last_amount = hist[-1].amount

    if len(hist) < 2:
        return (), CadenceSummary(
            history_count=len(hist), median_interval_days=0, interval_std_days=0.0,
            cadence_label="n/a", confidence="n/a",
            last_amount=last_amount, last_ex_date=last_ex,
            notes=("Insufficient history (need >=2 dividends to detect cadence).",),
        )

    recent = hist[-history_window:]
    intervals = [
        (recent[i + 1].ex_date - recent[i].ex_date).days
        for i in range(len(recent) - 1)
    ]
    median_interval = int(median(intervals))
    interval_std = float(stdev(intervals)) if len(intervals) >= 2 else 0.0
    coef_var = (interval_std / median_interval) if median_interval > 0 else 1.0
    cadence_label = _classify_cadence(median_interval)
    confidence = _confidence(coef_var, len(hist))

    if median_interval <= 0:
        notes.append("Median interval is non-positive; cannot project.")
        return (), CadenceSummary(
            history_count=len(hist), median_interval_days=median_interval,
            interval_std_days=interval_std, cadence_label=cadence_label,
            confidence="n/a", last_amount=last_amount, last_ex_date=last_ex,
            notes=tuple(notes),
        )

    declared_dates = {d.ex_date for d in declared_in_window}

    method_label = f"trailing_{cadence_label}_median"
    projected: list[Dividend] = []
    next_ex = last_ex
    # Hard cap to avoid pathological inputs (e.g. median_interval=1 day).
    for _ in range(64):
        next_ex = next_ex + timedelta(days=median_interval)
        if next_ex > maturity_date:
            break
        if next_ex <= valuation_date:
            continue
        if any(abs((next_ex - d).days) <= skip_within_days for d in declared_dates):
            continue
        projected.append(Dividend(
            ex_date=next_ex,
            amount=last_amount,
            source="implied",
            confidence=confidence,
            method=method_label,
        ))

    if not projected:
        notes.append("No projected ex-dates fall before maturity.")

    return tuple(projected), CadenceSummary(
        history_count=len(hist),
        median_interval_days=median_interval,
        interval_std_days=interval_std,
        cadence_label=cadence_label,
        confidence=confidence,
        last_amount=last_amount,
        last_ex_date=last_ex,
        notes=tuple(notes),
    )

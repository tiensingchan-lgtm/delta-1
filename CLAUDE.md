# Delta-1 SSF Pricer — Claude Code Notes

## What this is
A single stock future fair-value pricer. Cost-of-carry model with discrete dividends. Flask web UI on top of a pure-math pricer module.

## Commands

```powershell
.venv\Scripts\Activate.ps1            # activate venv (PowerShell)
python app.py                         # run dev server on :5000
python -m pytest tests/ -v            # run tests
pip install -r requirements.txt       # install deps
```

On the Windows MS-Store Python shim issue: prefer `py -m venv` for venv creation, but inside the venv use `python` directly (or `.venv\Scripts\python.exe` from outside).

## Architecture

- `pricer.py` is **pure math, no I/O**. Keep it that way — it's the testable core.
- `market_data.py` is the **only** module that talks to yfinance.
- `app.py` is a thin glue layer: validate input → fetch market data → price → return JSON.

## Conventions

- Day count: ACT/365 (continuous compounding for `r` and `b`).
- All rates are **decimals** (0.0525 for 5.25%), never percent.
- Dividends are discrete `(ex_date, amount)` tuples; `pricer.py` filters to the (valuation, maturity] window itself.
- Dataclasses are frozen — pricer is functional. Don't mutate.

## Out of scope for v1 (don't add unless asked)

- Stochastic rates / divs
- FX / quanto adjustments
- Term structure of futures (multiple maturities at once)
- Margin financing differentials
- Special dividends, M&A scenarios

## Tests

`tests/test_pricer.py` covers the math with no network access. Use `pytest.approx(rel=1e-12)` for exact-math comparisons. If you add a feature to `pricer.py`, add the matching test.

## Don't

- Don't import `yfinance` in `pricer.py` or in tests.
- Don't change rate semantics from continuous compounding without updating the README math block and every test.

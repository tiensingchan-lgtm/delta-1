# Delta-1 — Single Stock Future Pricer

Cost-of-carry fair-value pricer for single stock futures (SSFs), with a small Flask web UI. Live market data from yfinance.

## Model

```
F(0,T) = [S₀ − PV(D)] · exp((r + b) · T)

PV(D) = Σᵢ Dᵢ · exp(−r · tᵢ)    for ex-div dates tᵢ ∈ (0, T]
```

| Symbol | Meaning |
|---|---|
| `S₀` | Spot price (yfinance last) |
| `r` | Continuously compounded annual risk-free rate (default: ^IRX 13-week T-bill) |
| `b` | Continuously compounded annual borrow/repo cost (default: 0) |
| `T` | Year fraction to maturity (ACT/365) |
| `Dᵢ, tᵢ` | Discrete dividend amount and ex-date offset in years |

### What v1 does NOT model

- Stochastic interest rates or dividends
- Future dividends not yet announced (yfinance only exposes historical/declared)
- FX / quanto effects (single currency only)
- Special dividends, M&A scenarios

## Setup

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```powershell
python app.py
```

Open http://localhost:5000.

## Test

```powershell
python -m pytest tests/ -v
```

## Project layout

```
delta-1/
├── pricer.py            # core math (no I/O)
├── market_data.py       # yfinance wrapper
├── app.py               # Flask app
├── templates/index.html
├── static/styles.css
├── static/app.js
└── tests/test_pricer.py
```

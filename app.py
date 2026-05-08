"""Flask app: single-page UI for the SSF pricer."""

from __future__ import annotations

from datetime import date, datetime

from flask import Flask, jsonify, render_template, request

from market_data import snapshot
from pricer import PricingInputs, price_future

app = Flask(__name__)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
app.config["TEMPLATES_AUTO_RELOAD"] = True


@app.route("/")
def index():
    return render_template("index.html", today=date.today().isoformat())


@app.post("/api/price")
def api_price():
    payload = request.get_json(silent=True) or {}
    ticker = (payload.get("ticker") or "").strip().upper()
    maturity_str = (payload.get("maturity") or "").strip()
    r_override = payload.get("risk_free_rate")
    borrow = payload.get("borrow_rate")
    include_implied = payload.get("include_implied")
    # Default ON unless explicitly false
    include_implied = True if include_implied is None else bool(include_implied)

    if not ticker:
        return jsonify(error="Ticker is required"), 400
    if not maturity_str:
        return jsonify(error="Maturity date is required"), 400

    try:
        maturity = datetime.strptime(maturity_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify(error="Maturity must be YYYY-MM-DD"), 400

    valuation = date.today()
    if maturity <= valuation:
        return jsonify(error="Maturity must be after today"), 400

    r_override_val = None
    if r_override not in (None, ""):
        try:
            r_override_val = float(r_override)
        except (TypeError, ValueError):
            return jsonify(error="Risk-free rate must be a number (e.g. 0.0525)"), 400

    borrow_val = 0.0
    if borrow not in (None, ""):
        try:
            borrow_val = float(borrow)
        except (TypeError, ValueError):
            return jsonify(error="Borrow rate must be a number (e.g. 0.005)"), 400

    try:
        snap = snapshot(
            ticker, valuation, maturity,
            risk_free_override=r_override_val,
            include_implied_dividends=include_implied,
        )
    except Exception as exc:
        return jsonify(error=f"Market data error: {exc}"), 502

    inputs = PricingInputs(
        spot=snap.spot,
        valuation_date=valuation,
        maturity_date=maturity,
        risk_free_rate=snap.risk_free_rate,
        borrow_rate=borrow_val,
        dividends=snap.dividends,
    )
    result = price_future(inputs)

    return jsonify(
        ticker=snap.ticker,
        currency=snap.currency,
        valuation_date=valuation.isoformat(),
        maturity_date=maturity.isoformat(),
        spot=result.spot,
        fair_value=result.fair_value,
        basis=result.basis,
        pv_dividends=result.pv_dividends,
        days_to_maturity=result.days_to_maturity,
        year_fraction=result.year_fraction,
        risk_free_rate=result.risk_free_rate,
        risk_free_source=snap.risk_free_source,
        borrow_rate=result.borrow_rate,
        include_implied=include_implied,
        cadence={
            "label": snap.cadence.cadence_label,
            "confidence": snap.cadence.confidence,
            "median_interval_days": snap.cadence.median_interval_days,
            "interval_std_days": snap.cadence.interval_std_days,
            "history_count": snap.cadence.history_count,
            "last_amount": snap.cadence.last_amount,
            "last_ex_date": snap.cadence.last_ex_date.isoformat() if snap.cadence.last_ex_date else None,
        },
        dividends_used=[
            {
                "ex_date": d.ex_date.isoformat(),
                "amount": d.amount,
                "source": d.source,
                "confidence": d.confidence,
                "method": d.method,
            }
            for d in result.dividends_used
        ],
        notes=list(snap.notes),
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)

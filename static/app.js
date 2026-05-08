const form = document.getElementById("pricer-form");
const resultPanel = document.getElementById("result-panel");
const errorEl = document.getElementById("error");
const submitBtn = document.getElementById("submit-btn");
const btnLabel = submitBtn.querySelector(".btn-label");
const statusPill = document.getElementById("status-pill");
const statusText = document.getElementById("status-text");

const fmt = (n, d = 4) =>
  Number(n).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
const fmtPct = (n) => `${(n * 100).toFixed(4)}%`;
const fmtSigned = (n, d = 4) => (n >= 0 ? "+" : "") + fmt(n, d);

function setStatus(state, text) {
  statusPill.classList.remove("busy", "live");
  if (state === "busy") statusPill.classList.add("busy");
  if (state === "live") statusPill.classList.add("live");
  statusText.textContent = text;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorEl.classList.add("hidden");
  resultPanel.classList.add("loading");
  submitBtn.disabled = true;
  btnLabel.textContent = "PRICING…";
  setStatus("busy", "FETCHING");

  const payload = {
    ticker: document.getElementById("ticker").value,
    maturity: document.getElementById("maturity").value,
    risk_free_rate: document.getElementById("risk_free_rate").value || null,
    borrow_rate: document.getElementById("borrow_rate").value || null,
    include_implied: document.getElementById("include_implied").checked,
  };

  try {
    const res = await fetch("/api/price", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      errorEl.textContent = (data.error || `Error ${res.status}`).toUpperCase();
      errorEl.classList.remove("hidden");
      setStatus("", "ERROR");
      resultPanel.classList.remove("has-data");
      return;
    }
    renderResult(data);
    setStatus("live", "PRICED");
  } catch (err) {
    errorEl.textContent = `NETWORK ERROR: ${err.message}`.toUpperCase();
    errorEl.classList.remove("hidden");
    setStatus("", "ERROR");
  } finally {
    resultPanel.classList.remove("loading");
    submitBtn.disabled = false;
    btnLabel.textContent = "PRICE CONTRACT";
  }
});

function renderResult(d) {
  resultPanel.classList.add("has-data");

  // Header
  document.getElementById("r-ticker").textContent = d.ticker;
  document.getElementById("r-maturity").textContent = d.maturity_date;
  document.getElementById("r-days").textContent = `${d.days_to_maturity} DAYS`;
  document.getElementById("r-yf").textContent = `T = ${fmt(d.year_fraction, 6)}`;

  // Basis pill
  const basisPill = document.getElementById("basis-pill");
  basisPill.classList.remove("positive", "negative");
  basisPill.classList.add(d.basis >= 0 ? "positive" : "negative");
  document.getElementById("r-basis").textContent = fmtSigned(d.basis, 4);

  // Hero
  document.getElementById("r-fair").textContent = fmt(d.fair_value, 4);
  document.getElementById("r-ccy").textContent = d.currency;
  document.getElementById("r-spot").textContent = `${fmt(d.spot, 4)} ${d.currency}`;

  // Calc breakdown
  const adjustedSpot = d.spot - d.pv_dividends;
  const carryFactor = d.year_fraction > 0
    ? Math.exp((d.risk_free_rate + d.borrow_rate) * d.year_fraction)
    : 1;
  document.getElementById("c-spot").textContent = fmt(d.spot, 4);
  document.getElementById("c-pvd").textContent = fmt(d.pv_dividends, 4);
  document.getElementById("c-adj").textContent = fmt(adjustedSpot, 4);
  document.getElementById("c-carry").textContent = `× ${fmt(carryFactor, 6)}`;
  document.getElementById("c-carry-meta").textContent =
    `r=${fmtPct(d.risk_free_rate)} · b=${fmtPct(d.borrow_rate)} · T=${fmt(d.year_fraction, 4)}`;
  document.getElementById("c-fair").textContent = fmt(d.fair_value, 4);

  // Metrics grid
  document.getElementById("m-rate").textContent = fmtPct(d.risk_free_rate);
  document.getElementById("m-rate-source").textContent = d.risk_free_source;
  document.getElementById("m-borrow").textContent = fmtPct(d.borrow_rate);
  document.getElementById("m-days").textContent = String(d.days_to_maturity);
  document.getElementById("m-yf").textContent = `T = ${fmt(d.year_fraction, 6)}`;
  document.getElementById("m-ccy").textContent = d.currency;

  // Cadence summary
  const cadWrap = document.getElementById("cadence-wrap");
  const confPill = document.getElementById("confidence-pill");
  if (d.cadence && d.cadence.history_count > 0) {
    const c = d.cadence;
    document.getElementById("cad-label").textContent = c.label;
    document.getElementById("cad-interval").textContent =
      c.median_interval_days > 0 ? `${c.median_interval_days} days` : "—";
    document.getElementById("cad-std").textContent =
      c.median_interval_days > 0 ? `±${fmt(c.interval_std_days, 1)} days` : "—";
    document.getElementById("cad-history").textContent = `${c.history_count} payments`;
    document.getElementById("cad-last").textContent = c.last_ex_date || "—";
    document.getElementById("cad-amt").textContent = c.last_amount > 0 ? fmt(c.last_amount, 4) : "—";

    confPill.className = "confidence-pill";
    confPill.classList.add(c.confidence === "n/a" ? "na" : c.confidence);
    confPill.textContent = `${c.confidence.toUpperCase()} CONFIDENCE`;
    cadWrap.classList.remove("hidden");
  } else {
    cadWrap.classList.add("hidden");
  }

  // Dividends
  const divsWrap = document.getElementById("r-divs-wrap");
  const tbody = document.querySelector("#r-divs tbody");
  tbody.innerHTML = "";
  if (d.dividends_used && d.dividends_used.length > 0) {
    const valDate = new Date(d.valuation_date);
    for (const dv of d.dividends_used) {
      const exDate = new Date(dv.ex_date);
      const t = (exDate - valDate) / (1000 * 60 * 60 * 24 * 365);
      const pv = dv.amount * Math.exp(-d.risk_free_rate * t);
      const src = dv.source || "declared";
      const conf = dv.confidence || "high";
      const badge = src === "implied"
        ? `<span class="source-badge implied">IMPLIED <span class="conf">· ${conf}</span></span>`
        : `<span class="source-badge declared">DECLARED</span>`;
      const tr = document.createElement("tr");
      tr.innerHTML = `<td>${dv.ex_date}</td><td>${badge}</td><td class="num">${fmt(dv.amount, 4)}</td><td class="num">${fmt(pv, 4)}</td>`;
      tbody.appendChild(tr);
    }
    divsWrap.classList.remove("hidden");
  } else {
    divsWrap.classList.add("hidden");
  }

  // Notes
  const notesEl = document.getElementById("r-notes");
  notesEl.innerHTML = "";
  for (const note of d.notes || []) {
    const div = document.createElement("div");
    div.className = "note";
    const span = document.createElement("span");
    span.textContent = note;
    div.appendChild(span);
    notesEl.appendChild(div);
  }
}

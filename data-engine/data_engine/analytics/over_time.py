"""Unusual values and short forecasts, each judged against the offer's own history."""
from __future__ import annotations

from datetime import date, timedelta
from math import sqrt
from statistics import median
from typing import Any
from uuid import UUID

from sentinelle_contracts import AnalysisResult, AnalysisType, Finding, ProcessedRecord

from .history import Point, daily, evidence, key_of, name_of, priced

Series = list[tuple[date, float]]
ANOMALY_DAYS, ANOMALY_Z, ANOMALY_PCT = 6, 4.0, 5.0
MIN_DAYS, MIN_SPAN, MAX_HORIZON = 8, 14, 14


def find_anomalies(records: list[ProcessedRecord], history: list[Point], *, execution_id: UUID, config_version: int) -> AnalysisResult:
    past, short = daily(history), 0
    rows: list[dict[str, Any]] = []
    findings: list[Finding] = []
    for p in priced(records):
        before = [v for d, v in past.get(key_of(p), []) if d < p.observed_at.date()][-90:]
        if len(before) < ANOMALY_DAYS:
            short += 1
            continue
        mid, value = median(before), p.price or 0
        spread = max(1.4826 * median(abs(v - mid) for v in before), abs(mid) * 0.01, 1e-9)      # a flat price still tolerates 1%
        score, pct = (value - mid) / spread, (value - mid) / mid * 100 if mid else 0
        if abs(score) < ANOMALY_Z or abs(pct) < ANOMALY_PCT:
            continue
        rows.append({"competitor": p.competitor, "item": name_of(key_of(p)), "value": value, "usual": round(mid, 2), "currency": p.currency,
                     "change_pct": round(pct, 1), "score": round(score, 1)})
        findings.append(Finding(title=f"Unusual price at {p.competitor}: {name_of(key_of(p))} ({pct:+.1f}%)",
                                detail=f"{value:g} against a usual {mid:g}. Check the page: this can be a promotion or a reading error.",
                                confidence="medium", evidence=[evidence(p)]))
    notes = [f"A price is unusual when it is {ANOMALY_Z:g} times further from its median than normal, and at least {ANOMALY_PCT:g}% away."]
    if short:
        notes.append(f"{short} offer(s) not checked: fewer than {ANOMALY_DAYS} earlier days.")
    return AnalysisResult(analysis_type=AnalysisType.ANOMALIES, execution_id=execution_id, config_version=config_version,
                          summary=f"{len(rows)} unusual price(s).", table=rows, findings=findings, limitations=notes)


def _line(s: Series) -> tuple[float, float]:
    x = [(d - s[0][0]).days for d, _ in s]
    mx, my = sum(x) / len(x), sum(v for _, v in s) / len(s)
    var = sum((a - mx) ** 2 for a in x)
    slope = sum((a - mx) * (v - my) for a, (_, v) in zip(x, s, strict=True)) / var if var else 0.0
    return slope, my - slope * mx


def _predict(method: str, s: Series, day: date) -> float:
    if method == "last value":
        return s[-1][1]
    slope, start = _line(s)
    return slope * (day - s[0][0]).days + start


def forecast(s: Series) -> dict[str, Any] | str:
    """The method that would have done better on this offer's own past, or the reason why there is no forecast."""
    span = (s[-1][0] - s[0][0]).days if s else 0
    if len(s) < MIN_DAYS or span < MIN_SPAN:
        return f"needs {MIN_DAYS} days of prices over {MIN_SPAN} days or more; there are {len(s)} over {span}"
    tests = range(max(4, len(s) // 2), len(s))
    errors = {m: [(_predict(m, s[:i], s[i][0]) - s[i][1], (s[i][0] - s[i - 1][0]).days) for i in tests] for m in ("last value", "linear trend")}
    rmse = {m: sqrt(sum(e * e / max(gap, 1) for e, gap in v) / len(v)) for m, v in errors.items()}      # per day ahead
    method = "linear trend" if rmse["linear trend"] < 0.9 * rmse["last value"] else "last value"        # the simple one unless clearly beaten
    horizon = min(MAX_HORIZON, span // 2)
    day = s[-1][0] + timedelta(days=horizon)
    value = max(0.0, _predict(method, s, day))
    margin = 1.28 * rmse[method] * sqrt(horizon)
    return {"day": day.isoformat(), "days_ahead": horizon, "forecast": round(value, 2), "low": round(max(0.0, value - margin), 2),
            "high": round(value + margin, 2), "method": method, "based_on_days": len(s)}


def forecast_prices(records: list[ProcessedRecord], history: list[Point], *, execution_id: UUID, config_version: int) -> AnalysisResult:
    now = [Point(p.competitor, str(p.entity), p.variant, p.country, p.currency, p.observed_at, p.price or 0) for p in priced(records)]
    series = daily(history + now)
    rows: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []
    findings: list[Finding] = []
    for p in {key_of(p): p for p in priced(records)}.values():
        k = key_of(p)
        out = forecast(series[k])
        base = {"competitor": p.competitor, "item": name_of(k), "current": p.price, "currency": p.currency}
        if isinstance(out, str):
            refused.append({**base, "reason": out})
            continue
        rows.append({**base, **out})
        if p.price and not out["low"] <= p.price <= out["high"]:
            findings.append(Finding(
                title=f"{p.competitor}: {name_of(k)} may move from {p.price:g} to about {out['forecast']:g} {p.currency or ''} by {out['day']}",
                detail=f"Range {out['low']:g} to {out['high']:g}, from a {out['method']} over {out['based_on_days']} days.",
                confidence="low", evidence=[evidence(p)]))
    return AnalysisResult(
        analysis_type=AnalysisType.FORECAST, execution_id=execution_id, config_version=config_version,
        summary=f"{len(rows)} forecast(s); {len(refused)} offer(s) without enough history.", table=rows, secondary_table=refused, findings=findings,
        limitations=["The range aims to hold the real price 8 times out of 10, judged on past errors. It cannot foresee a promotion or a launch.",
                     "The method (last value or linear trend) is the one that made smaller errors on the offer's own past."])

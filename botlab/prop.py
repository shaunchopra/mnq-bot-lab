"""Simulate Lucid evals and funded payout cycles on a strategy's daily P&L.

Instead of one lucky start date, we start a fresh account on EVERY trading day in the data
and see how each one ends. Then a Monte Carlo reshuffles the days to stress-test the luck.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _threshold(peak: float, size: float, mll: float) -> float:
    # End-of-day trailing max loss that locks at size + 100
    return min(peak - mll, size + 100)


def simulate_from(pnl: np.ndarray, low: np.ndarray, acct: dict, max_days: int | None = None) -> dict:
    """Run one account through a sequence of days. Returns outcome + days used."""
    size, mll = acct["size"], acct["mll"]
    bal = peak = size
    thr = _threshold(peak, size, mll)
    total = best_day = 0.0
    profit_days = 0
    funded = acct["phase"] == "funded"
    n = len(pnl) if max_days is None else min(len(pnl), max_days)
    for k in range(n):
        if bal + low[k] <= thr:                       # breached during the day
            return {"result": "fail", "days": k + 1, "profit": round(bal - size + low[k], 2)}
        bal += pnl[k]
        total += pnl[k]
        best_day = max(best_day, pnl[k])
        if bal <= thr:
            return {"result": "fail", "days": k + 1, "profit": round(total, 2)}
        peak = max(peak, bal)
        thr = _threshold(peak, size, mll)
        if funded:
            if pnl[k] >= acct["min_profit_day"]:
                profit_days += 1
            payout = min(total * acct["payout_share"], acct["max_payout"])
            if profit_days >= acct["profit_days_needed"] and payout >= acct["min_payout"]:
                return {"result": "payout", "days": k + 1, "profit": round(total, 2),
                        "payout": round(payout, 2)}
        else:
            if total >= acct["target"] and best_day <= acct["consistency"] * total:
                return {"result": "pass", "days": k + 1, "profit": round(total, 2)}
    return {"result": "open", "days": n, "profit": round(total, 2)}


def rolling_starts(daily: pd.DataFrame, acct: dict) -> pd.DataFrame:
    """Start an account on each trading day and record how it ends."""
    d = daily[daily.index.map(lambda x: pd.Timestamp(x).weekday() < 5)]
    pnl, low = d["pnl"].to_numpy(float), d["low"].to_numpy(float)
    rows = []
    for i in range(len(d)):
        r = simulate_from(pnl[i:], low[i:], acct)
        r["start"] = d.index[i]
        rows.append(r)
    return pd.DataFrame(rows)


def summarize_runs(runs: pd.DataFrame, acct: dict) -> dict:
    good = "payout" if acct["phase"] == "funded" else "pass"
    finished = runs[runs["result"] != "open"]
    out = {
        "starts": int(len(runs)),
        "finished": int(len(finished)),
        f"{good}_rate": round(float((finished["result"] == good).mean()), 3) if len(finished) else None,
        "fail_rate": round(float((finished["result"] == "fail").mean()), 3) if len(finished) else None,
        f"median_days_to_{good}": float(finished.loc[finished["result"] == good, "days"].median())
        if (finished["result"] == good).any() else None,
        "median_days_to_fail": float(finished.loc[finished["result"] == "fail", "days"].median())
        if (finished["result"] == "fail").any() else None,
        "still_open_at_data_end": int((runs["result"] == "open").sum()),
    }
    return out


def monte_carlo(daily: pd.DataFrame, acct: dict, n_sims: int = 2000, horizon: int = 60,
                seed: int = 7) -> dict:
    """Resample whole days (with their intraday dips) into random orders."""
    d = daily[daily.index.map(lambda x: pd.Timestamp(x).weekday() < 5)]
    if len(d) < 10:
        return {"note": "not enough days for Monte Carlo"}
    rng = np.random.default_rng(seed)
    pnl, low = d["pnl"].to_numpy(float), d["low"].to_numpy(float)
    good = "payout" if acct["phase"] == "funded" else "pass"
    counts = {good: 0, "fail": 0, "open": 0}
    days_good, dd = [], []
    for _ in range(n_sims):
        pick = rng.integers(0, len(pnl), horizon)
        r = simulate_from(pnl[pick], low[pick], acct)
        counts[r["result"]] += 1
        if r["result"] == good:
            days_good.append(r["days"])
        eq = np.cumsum(pnl[pick])
        dd.append(float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min()))
    return {
        "sims": n_sims, "horizon_days": horizon,
        f"{good}_prob": round(counts[good] / n_sims, 3),
        "fail_prob": round(counts["fail"] / n_sims, 3),
        "open_prob": round(counts["open"] / n_sims, 3),
        f"median_days_to_{good}": float(np.median(days_good)) if days_good else None,
        "drawdown_p50": round(float(np.percentile(dd, 50)), 2),
        "drawdown_p95": round(float(np.percentile(dd, 5)), 2),   # 5th pct of negative numbers = bad tail
    }

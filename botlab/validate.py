"""Overfitting checks: does the strategy still work on data it was never tuned on?"""
from __future__ import annotations

from .engine import Result, slice_result
from .metrics import summarize


def split_days(res: Result, in_sample_frac: float = 0.7):
    days = list(res.daily.index)
    if len(days) < 20:
        return None
    cut = days[int(len(days) * in_sample_frac)]
    first, end = days[0], days[-1]
    ins = slice_result(res, first, cut)
    oos = slice_result(res, cut, _after(end))
    return ins, oos, cut


def _after(day):
    import datetime as dt
    return day + dt.timedelta(days=1)


def out_of_sample(res: Result, in_sample_frac: float = 0.7) -> dict:
    parts = split_days(res, in_sample_frac)
    if parts is None:
        return {"note": "need at least 20 trading days for an out-of-sample check"}
    ins, oos, cut = parts
    a, b = summarize(ins.trades, ins.daily), summarize(oos.trades, oos.daily)
    flags = []
    pf_a, pf_b = a.get("profit_factor", 0), b.get("profit_factor", 0)
    if b.get("trades", 0) < 30:
        flags.append(f"only {b.get('trades', 0)} out-of-sample trades - too few to trust either way")
    if pf_b < 1:
        flags.append("LOSES MONEY on unseen data (profit factor < 1)")
    elif pf_a and pf_a != float("inf") and pf_b < 0.6 * pf_a:
        flags.append("profit factor drops >40% on unseen data - likely overfit")
    if a.get("avg_daily_pnl", 0) > 0 and b.get("avg_daily_pnl", 0) < 0.5 * a.get("avg_daily_pnl", 0):
        flags.append("daily P&L halves on unseen data")
    verdict = "PASS" if not flags or flags == [] else "WARN"
    if any("LOSES" in f for f in flags):
        verdict = "FAIL"
    return {"split_day": str(cut), "in_sample": a, "out_of_sample": b, "flags": flags, "verdict": verdict}

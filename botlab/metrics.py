"""Performance stats. Win rate alone is a trap - look at profit factor, drawdown and worst day."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _max_drawdown(pnl: pd.Series) -> float:
    if pnl.empty:
        return 0.0
    eq = pnl.cumsum()
    return float((eq - eq.cummax().clip(lower=0)).min())


def _longest_streak(values, cond) -> int:
    best = cur = 0
    for v in values:
        cur = cur + 1 if cond(v) else 0
        best = max(best, cur)
    return best


def summarize(trades: pd.DataFrame, daily: pd.DataFrame) -> dict:
    out = {"trading_days": int(len(daily)), "trades": int(len(trades))}
    if trades.empty:
        return out | {"net": 0.0, "note": "no trades"}
    p = trades["pnl"]
    wins, losses = p[p > 0], p[p <= 0]
    gross_win, gross_loss = wins.sum(), -losses.sum()
    traded = daily[daily["trades"] > 0]
    out |= {
        "net": round(float(p.sum()), 2),
        "win_rate": round(len(wins) / len(p), 3),
        "avg_win": round(float(wins.mean()), 2) if len(wins) else 0.0,
        "avg_loss": round(float(losses.mean()), 2) if len(losses) else 0.0,
        "profit_factor": round(gross_win / gross_loss, 2) if gross_loss > 0 else float("inf"),
        "expectancy_per_trade": round(float(p.mean()), 2),
        "avg_r": round(float(trades["r"].mean()), 2),
        "max_drawdown": round(_max_drawdown(daily["pnl"]), 2),
        "worst_day": round(float(daily["pnl"].min()), 2),
        "worst_intraday_dip": round(float(daily["low"].min()), 2),
        "best_day": round(float(daily["pnl"].max()), 2),
        "green_day_rate": round(float((traded["pnl"] > 0).mean()), 3) if len(traded) else 0.0,
        "avg_trades_per_day": round(len(p) / max(len(traded), 1), 2),
        "longest_losing_streak": _longest_streak(p.to_numpy(), lambda v: v <= 0),
        "longest_red_day_streak": _longest_streak(traded["pnl"].to_numpy(), lambda v: v < 0),
        "exit_reasons": trades["reason"].value_counts().to_dict(),
    }
    days_span = max(len(daily), 1)
    out["avg_daily_pnl"] = round(out["net"] / days_span, 2)
    return out


def by_weekday(trades: pd.DataFrame) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame()
    t = trades.copy()
    t["weekday"] = pd.to_datetime(t["trading_day"]).dt.day_name()
    g = t.groupby("weekday")["pnl"]
    out = pd.DataFrame({"trades": g.size(), "win_rate": g.apply(lambda x: round((x > 0).mean(), 2)),
                        "net": g.sum().round(2)})
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return out.reindex([d for d in order if d in out.index])


def monthly(daily: pd.DataFrame) -> pd.Series:
    d = daily.copy()
    d.index = pd.to_datetime(d.index)
    return d["pnl"].resample("MS").sum().round(2)

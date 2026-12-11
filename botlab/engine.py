"""Bar-by-bar backtester for one futures contract.

How fills work (deliberately pessimistic, so live results shouldn't be worse):
  * A signal on bar i's close is entered at bar i+1's OPEN, plus slippage.
  * Stop and target are checked with each bar's high/low.
    If one bar touches BOTH, we assume the STOP hit first.
  * Stops and market exits pay slippage. Targets are limit orders (no slippage).
  * Gaps through the stop fill at the bar's open, not at the stop price.
  * The daily loss limit (DLL) acts like Lucid's: once the day's P&L (incl. open trade)
    reaches -DLL the trade is closed and no more trades that day.
  * Everything is flat at the end of each trading day (17:00 New York).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

import numpy as np
import pandas as pd

from .config import COSTS, MNQ


@dataclass
class Settings:
    risk: float = 300.0                 # $ risked per trade (sets contract count)
    max_trades_per_day: int = 2
    double_after_loss: bool = False     # Sniper-style: double contracts after a losing trade that day
    max_contracts: int = 50
    dll: float | None = None            # daily loss limit in $, None = off
    commission_rt: float = COSTS["commission_rt"]
    slippage_ticks: float = COSTS["slippage_ticks"]
    tick_size: float = MNQ["tick_size"]
    point_value: float = MNQ["point_value"]


@dataclass
class Result:
    strategy: str
    settings: Settings
    trades: pd.DataFrame
    daily: pd.DataFrame          # index trading_day: pnl, trades, low (worst intraday equity vs day start)
    skipped_too_small: int = 0   # signals skipped because risk couldn't buy 1 contract
    params: dict = field(default_factory=dict)

    def settings_dict(self) -> dict:
        return asdict(self.settings)


def run(df: pd.DataFrame, strategy, settings: Settings | None = None) -> Result:
    s = settings or Settings()
    sig_df = strategy.generate(df)
    o = df["open"].to_numpy(float)
    h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float)
    c = df["close"].to_numpy(float)
    day = df["trading_day"].to_numpy()
    times = df.index
    sig = sig_df["signal"].fillna(0).to_numpy(int)
    stop_pts = sig_df["stop_pts"].fillna(0).to_numpy(float)
    tgt_pts = sig_df["target_pts"].fillna(0).to_numpy(float)
    flat = sig_df["flat"].fillna(False).to_numpy(bool)

    pv, slip = s.point_value, s.slippage_ticks * s.tick_size
    n = len(df)
    last_of_day = np.ones(n, bool)
    last_of_day[:-1] = day[1:] != day[:-1]

    trades, days = [], {}
    skipped = 0
    cur_day = None
    pos = 0
    qty = entry = stop = target = 0.0
    entry_i = 0
    mae = 0.0

    for i in range(n):
        d = day[i]
        if d != cur_day:
            if cur_day is not None:
                days[cur_day] = (day_pnl, trades_today, day_low)
            cur_day, day_pnl, day_low, trades_today = d, 0.0, 0.0, 0
            lost_last, locked = False, False

        # ---- entry at this bar's open, from the previous bar's signal ----
        if (pos == 0 and i > 0 and day[i - 1] == d and sig[i - 1] != 0 and not flat[i - 1]
                and not last_of_day[i] and not locked and trades_today < s.max_trades_per_day):
            sp, tp = stop_pts[i - 1], tgt_pts[i - 1]
            if sp > 0 and tp > 0:
                q = math.floor(s.risk / (sp * pv))
                if s.double_after_loss and lost_last:
                    q *= 2
                q = min(q, s.max_contracts)
                if q >= 1:
                    pos, qty = int(np.sign(sig[i - 1])), q
                    entry = o[i] + pos * slip
                    tick = s.tick_size
                    stop = round((entry - pos * sp) / tick) * tick
                    target = round((entry + pos * tp) / tick) * tick
                    entry_i, mae = i, 0.0
                    planned_risk = sp * pv * q
                else:
                    skipped += 1

        # ---- manage open position on this bar ----
        if pos != 0:
            comm = s.commission_rt * qty
            stop_level, stop_reason = stop, "stop"
            if s.dll:
                dll_px = entry + pos * (-s.dll - day_pnl + comm) / (pv * qty)
                if (pos == 1 and dll_px > stop_level) or (pos == -1 and dll_px < stop_level):
                    stop_level, stop_reason = dll_px, "dll"
            adverse = l[i] if pos == 1 else h[i]
            favorable = h[i] if pos == 1 else l[i]
            exit_px, reason = None, None
            if i > entry_i and (o[i] - stop_level) * pos <= 0:          # gapped through stop
                exit_px, reason = o[i] - pos * slip, stop_reason
            elif (adverse - stop_level) * pos <= 0:                     # stop touched
                exit_px, reason = stop_level - pos * slip, stop_reason
            elif (favorable - target) * pos >= 0:                       # target touched
                exit_px, reason = target, "target"
            elif flat[i] or last_of_day[i]:
                exit_px, reason = c[i] - pos * slip, "flat" if flat[i] else "eod"

            worst_px = exit_px if reason in ("stop", "dll") else adverse
            mae = min(mae, (worst_px - entry) * pos * pv * qty - comm)

            if exit_px is not None:
                pnl = (exit_px - entry) * pos * pv * qty - comm
                day_low = min(day_low, day_pnl + mae, day_pnl + pnl)
                day_pnl += pnl
                trades_today += 1
                lost_last = pnl < 0
                if s.dll and day_pnl <= -s.dll + 1e-6:
                    locked = True
                trades.append({
                    "trading_day": d, "entry_time": times[entry_i], "exit_time": times[i],
                    "side": "long" if pos == 1 else "short", "qty": qty,
                    "entry": round(entry, 2), "exit": round(exit_px, 2),
                    "stop": round(stop, 2), "target": round(target, 2),
                    "pnl": round(pnl, 2), "mae": round(mae, 2),
                    "r": round(pnl / planned_risk, 2) if planned_risk else 0.0,
                    "reason": reason,
                })
                pos = 0

    if cur_day is not None:
        days[cur_day] = (day_pnl, trades_today, day_low)

    daily = pd.DataFrame.from_dict(days, orient="index", columns=["pnl", "trades", "low"])
    daily.index.name = "trading_day"
    daily = daily.sort_index()
    trades_df = pd.DataFrame(trades)
    return Result(strategy=getattr(strategy, "name", type(strategy).__name__), settings=s,
                  trades=trades_df, daily=daily, skipped_too_small=skipped,
                  params=dict(getattr(strategy, "params", {})))


def slice_result(res: Result, start, end) -> Result:
    """Cut a result down to trading days in [start, end)."""
    dmask = (res.daily.index >= start) & (res.daily.index < end)
    t = res.trades
    if len(t):
        t = t[(t["trading_day"] >= start) & (t["trading_day"] < end)]
    return Result(res.strategy, res.settings, t.reset_index(drop=True), res.daily[dmask],
                  0, res.params)

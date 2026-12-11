"""Opening range breakout.

1. Mark the high and low between range_start and range_end (New York time).
2. After the range, the first bar that CLOSES above the high = long, below the low = short.
3. Stop = the other side of the range (capped at max_stop_pts). Target = stop x rr.
4. No new entries after trade_end. Close everything at flat_time.

Two presets are registered:
  orb_ny    - the 9:30am New York open (00:30-01:30 Melbourne in summer)
  orb_asia  - a range from 23:00-00:00 NY, traded 00:00-03:00 NY = about 4pm-7pm Melbourne
              (the same window Sniper trades - NOT Sniper's logic, which is closed source)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from botlab.data import ny_time_to_session_min
from .base import Strategy


class OpeningRange(Strategy):
    name = "orb_ny"
    params = {
        "range_start": "09:30", "range_end": "09:45",
        "trade_end": "11:30", "flat_time": "15:55",
        "rr": 1.5,               # target = rr x stop distance
        "min_range_pts": 10.0,   # skip days where the range is tiny (chop)
        "max_range_pts": 120.0,  # skip days where it's huge (news spike)
        "max_stop_pts": 60.0,
        "direction": "both",     # both | long | short
    }

    def generate(self, df: pd.DataFrame) -> pd.DataFrame:
        p = self.params
        out = self.empty_signals(df)
        sm = df["session_min"].to_numpy()
        rs, re_, te, ft = (ny_time_to_session_min(p[k]) for k in
                           ("range_start", "range_end", "trade_end", "flat_time"))
        in_range = (sm >= rs) & (sm < re_)
        # bars that end at or before range_end are fully known by range_end
        g = df.assign(_r=in_range)
        rng_hi = g["high"].where(g["_r"]).groupby(g["trading_day"]).transform("max")
        rng_lo = g["low"].where(g["_r"]).groupby(g["trading_day"]).transform("min")
        width = rng_hi - rng_lo
        tradable = (sm >= re_) & (sm < te) & width.between(p["min_range_pts"], p["max_range_pts"]).to_numpy()

        close = df["close"].to_numpy()
        hi, lo = rng_hi.to_numpy(), rng_lo.to_numpy()
        long_sig = tradable & (close > hi)
        short_sig = tradable & (close < lo)
        # only the FIRST breakout bar each side each day
        day = df["trading_day"]
        first_long = pd.Series(long_sig, index=df.index).groupby(day).cumsum().to_numpy() == 1
        first_short = pd.Series(short_sig, index=df.index).groupby(day).cumsum().to_numpy() == 1
        long_sig &= first_long
        short_sig &= first_short
        if p["direction"] == "long":
            short_sig[:] = False
        if p["direction"] == "short":
            long_sig[:] = False

        stop_long = np.minimum(close - lo, p["max_stop_pts"])
        stop_short = np.minimum(hi - close, p["max_stop_pts"])
        sig = np.where(long_sig, 1, np.where(short_sig, -1, 0))
        stop = np.where(long_sig, stop_long, np.where(short_sig, stop_short, 0.0))
        stop = np.where(stop > 0, stop, 0.0)
        sig = np.where(stop > 0, sig, 0)
        out["signal"] = sig
        out["stop_pts"] = stop
        out["target_pts"] = stop * p["rr"]
        out["flat"] = sm >= ft   # session minutes only go up within a trading day
        return out


class OpeningRangeAsia(OpeningRange):
    name = "orb_asia"
    params = {
        **OpeningRange.params,
        "range_start": "23:00", "range_end": "00:00",
        "trade_end": "03:00", "flat_time": "03:30",
        "min_range_pts": 8.0, "max_range_pts": 80.0, "max_stop_pts": 40.0,
    }

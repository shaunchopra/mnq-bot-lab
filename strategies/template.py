"""COPY THIS FILE to start a new strategy.

1. Copy to strategies/my_idea.py and rename the class + name.
2. Fill in generate() from the rules in your STRATEGY_TEMPLATE.md one-pager.
3. Register it in strategies/__init__.py.
4. Run:  python run.py --strategy my_idea --data data/ --account lucidflex_50k_eval --risk 450

Example below: buy when price closes above the session VWAP after a pullback. It's only here
to show the shape of the code - it hasn't been tested and isn't a recommendation.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from botlab.data import ny_time_to_session_min
from .base import Strategy


class TemplateVWAP(Strategy):
    name = "template_vwap"
    params = {
        "start": "09:45", "end": "11:30", "flat_time": "15:55",
        "stop_pts": 20.0, "rr": 1.5,
    }

    def generate(self, df: pd.DataFrame) -> pd.DataFrame:
        p = self.params
        out = self.empty_signals(df)
        sm = df["session_min"].to_numpy()

        # --- indicators (only use past/current bars) ---
        typical = (df["high"] + df["low"] + df["close"]) / 3
        vol = df["volume"].replace(0, 1)
        day = df["trading_day"]
        vwap = (typical * vol).groupby(day).cumsum() / vol.groupby(day).cumsum()
        prev_close = df["close"].shift(1)
        prev_vwap = vwap.shift(1)

        # --- entry rule ---
        in_window = (sm >= ny_time_to_session_min(p["start"])) & (sm < ny_time_to_session_min(p["end"]))
        cross_up = (df["close"] > vwap) & (prev_close <= prev_vwap)
        long_sig = in_window & cross_up.to_numpy()

        out["signal"] = np.where(long_sig, 1, 0)
        out["stop_pts"] = np.where(long_sig, p["stop_pts"], 0.0)
        out["target_pts"] = np.where(long_sig, p["stop_pts"] * p["rr"], 0.0)
        out["flat"] = sm >= ny_time_to_session_min(p["flat_time"])
        return out

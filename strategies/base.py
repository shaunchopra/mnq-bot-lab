"""Every strategy turns bars into signals. The engine handles fills, sizing and prop rules.

generate(df) must return a DataFrame with the same index as df and these columns:
    signal      +1 = go long, -1 = go short, 0 = nothing   (decided on that bar's CLOSE)
    stop_pts    stop distance in points from entry (> 0 when signal != 0)
    target_pts  target distance in points from entry (> 0 when signal != 0)
    flat        True = close any open trade at this bar's close (e.g. end of your window)

Rules for honest backtests:
  * Only use data up to and including the current bar. Never look ahead (no shift(-1)!).
  * The engine enters on the NEXT bar's open, so you can't cheat on entry price.
"""
from __future__ import annotations

import pandas as pd


class Strategy:
    name = "base"
    params: dict = {}

    def __init__(self, **overrides):
        self.params = {**type(self).params, **overrides}

    def generate(self, df: pd.DataFrame) -> pd.DataFrame:
        raise NotImplementedError

    @staticmethod
    def empty_signals(df: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({"signal": 0, "stop_pts": 0.0, "target_pts": 0.0, "flat": False},
                            index=df.index)

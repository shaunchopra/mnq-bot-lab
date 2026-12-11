#!/usr/bin/env python3
"""Make FAKE random-walk MNQ 3-minute bars, only for checking the code runs.

Results on this data mean nothing - real edges can't exist in a random walk.
  python make_fake_data.py --days 250 --out data/FAKE_mnq_3m.csv
"""
import argparse

import numpy as np
import pandas as pd


def make(days: int, seed: int = 1, start_price: float = 21000.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    sessions = pd.bdate_range("2025-01-06", periods=days)
    frames, price = [], start_price
    for d in sessions:
        # CME session: 18:00 the evening before to 17:00 New York
        start = pd.Timestamp(d - pd.Timedelta(days=1)).tz_localize("America/New_York") + pd.Timedelta(hours=18)
        idx = pd.date_range(start, periods=460, freq="3min")   # 23 hours
        hours = idx.hour
        vol_scale = np.where((hours >= 9) & (hours < 16), 6.0, 2.5)
        rets = rng.standard_t(4, len(idx)) * vol_scale * 0.5
        close = price + np.cumsum(rets)
        open_ = np.r_[price, close[:-1]]
        spread = np.abs(rng.normal(0, vol_scale, len(idx)))
        high = np.maximum(open_, close) + spread
        low = np.minimum(open_, close) - spread
        q = lambda x: np.round(x * 4) / 4
        frames.append(pd.DataFrame({"time": (idx - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta("1s"),
                                    "open": q(open_), "high": q(high), "low": q(low), "close": q(close),
                                    "volume": rng.integers(50, 2000, len(idx))}))
        price = close[-1]
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=250)
    ap.add_argument("--out", default="data/FAKE_mnq_3m.csv")
    a = ap.parse_args()
    make(a.days).to_csv(a.out, index=False)
    print(f"wrote {a.out}  (FAKE data - for testing the code only)")

"""Load OHLCV bars from CSV (TradingView export, Databento, or any time/open/high/low/close file)."""
from __future__ import annotations

import glob
import os
import warnings

import pandas as pd

from .config import EXCHANGE_TZ, SESSION_START_HOUR

TIME_COLS = ["time", "timestamp", "datetime", "date", "ts_event", "ts"]


def _parse_time(col: pd.Series) -> pd.DatetimeIndex:
    if pd.api.types.is_numeric_dtype(col):
        big = col.abs().max()
        unit = "ns" if big > 1e17 else "ms" if big > 1e12 else "s"
        return pd.DatetimeIndex(pd.to_datetime(col, unit=unit, utc=True))
    parsed = pd.to_datetime(col, utc=False, format="mixed")
    idx = pd.DatetimeIndex(parsed)
    if idx.tz is None:
        warnings.warn("CSV times have no timezone - assuming UTC. "
                      "Export from TradingView with UNIX or ISO time to be safe.")
        idx = idx.tz_localize("UTC")
    return idx


def front_month(raw: pd.DataFrame, tcol: str) -> pd.DataFrame:
    """Databento product files mix every contract (MNQH6, MNQM6...) and spreads (MNQH6-MNQM6).
    Keep outrights only, then for each trading day keep the contract with the most volume."""
    raw = raw[~raw["symbol"].astype(str).str.contains("-")].copy()
    t = _parse_time(raw[tcol]).tz_convert(EXCHANGE_TZ)
    raw["_day"] = (t + pd.Timedelta(hours=24 - SESSION_START_HOUR)).date
    vol = raw.groupby(["_day", "symbol"])["volume"].sum()
    best = vol.groupby(level=0).idxmax().map(lambda x: x[1])
    keep = raw["symbol"].to_numpy() == raw["_day"].map(best).to_numpy()
    return raw[keep].drop(columns="_day")


def load_csv(path: str) -> pd.DataFrame:
    raw = pd.read_csv(path)
    raw.columns = [c.strip().lower() for c in raw.columns]
    if "symbol" in raw.columns and raw["symbol"].nunique() > 1:
        tc = next((c for c in TIME_COLS if c in raw.columns), None)
        raw = front_month(raw, tc)
    tcol = next((c for c in TIME_COLS if c in raw.columns), None)
    if tcol is None:
        raise ValueError(f"{path}: no time column (expected one of {TIME_COLS})")
    for c in ("open", "high", "low", "close"):
        if c not in raw.columns:
            raise ValueError(f"{path}: missing '{c}' column")
    df = pd.DataFrame({
        "open": raw["open"].astype(float).values,
        "high": raw["high"].astype(float).values,
        "low": raw["low"].astype(float).values,
        "close": raw["close"].astype(float).values,
        "volume": raw["volume"].astype(float).values if "volume" in raw.columns else 0.0,
    }, index=_parse_time(raw[tcol]).tz_convert(EXCHANGE_TZ))
    df.index.name = "time"
    return df


def load(paths: list[str] | str) -> pd.DataFrame:
    """Load one or many CSVs (files, folders or globs), merge and de-duplicate."""
    if isinstance(paths, str):
        paths = [paths]
    files: list[str] = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.csv")))
        else:
            files += sorted(glob.glob(p))
    if not files:
        raise FileNotFoundError(f"No CSV files found in {paths}")
    df = pd.concat([load_csv(f) for f in files])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return add_session_columns(df)


def resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """e.g. resample(df, '3min'). Only goes up in timeframe, never down."""
    out = df[["open", "high", "low", "close", "volume"]].resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    ).dropna(subset=["open"])
    return add_session_columns(out)


def add_session_columns(df: pd.DataFrame) -> pd.DataFrame:
    """trading_day: CME day (starts 18:00 New York). session_min: minutes since 18:00 NY (0..1439)."""
    df = df.copy()
    idx = df.index
    shifted = idx + pd.Timedelta(hours=24 - SESSION_START_HOUR)
    df["trading_day"] = shifted.date
    mins = idx.hour * 60 + idx.minute
    df["session_min"] = (mins - SESSION_START_HOUR * 60) % 1440
    return df


def ny_time_to_session_min(hhmm: str) -> int:
    """'09:30' (New York time) -> minutes since the 18:00 session open."""
    h, m = (int(x) for x in hhmm.split(":"))
    return (h * 60 + m - SESSION_START_HOUR * 60) % 1440

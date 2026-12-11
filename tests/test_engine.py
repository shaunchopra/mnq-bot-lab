"""Run with:  python -m pytest -q"""
import numpy as np
import pandas as pd
import pytest

from botlab.data import add_session_columns, ny_time_to_session_min
from botlab.engine import Settings, run
from botlab.prop import simulate_from
from botlab.config import ACCOUNTS
from strategies.base import Strategy


def bars(rows, start="2025-03-03 09:30"):
    """rows = list of (open, high, low, close). 3-minute bars, New York time."""
    idx = pd.date_range(pd.Timestamp(start, tz="America/New_York"), periods=len(rows), freq="3min")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    df["volume"] = 100.0
    return add_session_columns(df)


class Fixed(Strategy):
    """Fires one signal on a chosen bar."""
    name = "fixed"

    def __init__(self, at, side, stop, target, flat_at=None):
        self.at, self.side, self.stop, self.target, self.flat_at = at, side, stop, target, flat_at
        self.params = {}

    def generate(self, df):
        out = self.empty_signals(df)
        out.iloc[self.at, out.columns.get_loc("signal")] = self.side
        out.iloc[self.at, out.columns.get_loc("stop_pts")] = self.stop
        out.iloc[self.at, out.columns.get_loc("target_pts")] = self.target
        if self.flat_at is not None:
            out.iloc[self.flat_at, out.columns.get_loc("flat")] = True
        return out


NO_COSTS = dict(commission_rt=0.0, slippage_ticks=0)


def test_session_minutes():
    assert ny_time_to_session_min("18:00") == 0
    assert ny_time_to_session_min("09:30") == 930
    assert ny_time_to_session_min("00:00") == 360


def test_long_hits_target_next_bar_open_entry():
    df = bars([(100, 101, 99, 100), (100, 101, 99.5, 100.5), (100.5, 111, 100, 110), (110, 110, 110, 110)])
    res = run(df, Fixed(0, 1, 10, 10), Settings(risk=40, **NO_COSTS))
    t = res.trades.iloc[0]
    assert t["entry"] == 100          # bar 1 open, not bar 0 close
    assert t["reason"] == "target" and t["exit"] == 110
    assert t["qty"] == 2              # $40 / (10 pts * $2)
    assert t["pnl"] == 40


def test_stop_first_when_bar_hits_both():
    df = bars([(100, 100, 100, 100), (100, 100, 100, 100), (100, 115, 85, 100), (100, 100, 100, 100)])
    res = run(df, Fixed(0, 1, 10, 10), Settings(risk=20, **NO_COSTS))
    assert res.trades.iloc[0]["reason"] == "stop"
    assert res.trades.iloc[0]["pnl"] == -20


def test_gap_through_stop_fills_at_open():
    df = bars([(100, 100, 100, 100), (100, 101, 99, 100), (80, 81, 79, 80), (80, 80, 80, 80)])
    res = run(df, Fixed(0, 1, 10, 10), Settings(risk=20, **NO_COSTS))
    assert res.trades.iloc[0]["exit"] == 80   # worse than the 90 stop


def test_short_and_costs():
    df = bars([(100, 100, 100, 100), (100, 101, 99, 100), (100, 100, 89, 90), (90, 90, 90, 90)])
    res = run(df, Fixed(0, -1, 10, 10), Settings(risk=20, commission_rt=1.5, slippage_ticks=1))
    t = res.trades.iloc[0]
    assert t["entry"] == 99.75            # sold 1 tick worse
    assert t["exit"] == 89.75             # target limit, no slippage
    assert t["pnl"] == pytest.approx(10 * 2 - 1.5)


def test_flat_exit_and_daily_loss_limit():
    df = bars([(100, 100, 100, 100), (100, 100, 100, 100), (100, 100, 70, 72), (72, 72, 72, 72)])
    # 5 contracts, 50pt stop = $500 risk, but DLL $200 should cut it at -20 pts
    res = run(df, Fixed(0, 1, 50, 50), Settings(risk=500, dll=200, **NO_COSTS))
    t = res.trades.iloc[0]
    assert t["reason"] == "dll"
    assert t["pnl"] == pytest.approx(-200)


def test_double_after_loss():
    rows = [(100, 100, 100, 100)] * 2 + [(100, 100, 89, 90)] + [(90, 90, 90, 90)] * 2 + [(90, 101, 90, 100)] + [(100, 100, 100, 100)]

    class Two(Strategy):
        name = "two"
        params = {}

        def generate(self, df):
            out = self.empty_signals(df)
            for i in (0, 3):
                out.iloc[i, 0], out.iloc[i, 1], out.iloc[i, 2] = 1, 10, 10
            return out

    res = run(bars(rows), Two(), Settings(risk=20, double_after_loss=True, **NO_COSTS))
    assert list(res.trades["qty"]) == [1, 2]


def test_eval_pass_needs_consistency():
    acct = ACCOUNTS["lucidflex_25k_eval"]
    # one huge day hits the target but breaks the 40% rule; needs more days
    # $1,300 must be <= 40% of total -> total needs $3,250+
    pnl = np.array([1300.0] + [300.0] * 8)
    r = simulate_from(pnl, np.zeros_like(pnl), acct)
    assert r["result"] == "pass"
    assert r["days"] == 8          # 1300 + 7*300 = 3400, and 1300/3400 = 38%


def test_eval_fail_on_intraday_dip():
    acct = ACCOUNTS["lucidflex_25k_eval"]
    r = simulate_from(np.array([-100.0]), np.array([-1000.0]), acct)
    assert r["result"] == "fail"


def test_trailing_lock():
    acct = ACCOUNTS["lucidflex_25k_eval"]
    # climb $1,100 (trail locks at 25,100) then lose $950 -> still alive at 25,150
    pnl = np.array([550.0, 550, -950])
    r = simulate_from(pnl, np.minimum(pnl, 0), {**acct, "target": 10_000})
    assert r["result"] == "open"


def test_funded_payout():
    acct = ACCOUNTS["lucidflex_25k_funded"]
    pnl = np.array([250.0, 150, 120, 300, 200])
    r = simulate_from(pnl, np.zeros_like(pnl), acct)
    assert r["result"] == "payout" and r["payout"] == 510


def test_databento_front_month(tmp_path):
    """Mixed contracts + spreads -> keep the highest-volume outright each day."""
    from botlab.data import load
    rows = []
    for ts in ["2025-03-03T14:30:00Z", "2025-03-03T14:31:00Z"]:
        rows.append((ts, "MNQH5", 21000, 21001, 20999, 21000.5, 5000))
        rows.append((ts, "MNQM5", 21100, 21101, 21099, 21100.5, 50))
        rows.append((ts, "MNQH5-MNQM5", -100, -99, -101, -100, 900000))
    df = pd.DataFrame(rows, columns=["ts_event", "symbol", "open", "high", "low", "close", "volume"])
    p = tmp_path / "glbx.ohlcv-1m.csv"
    df.to_csv(p, index=False)
    out = load(str(p))
    assert len(out) == 2 and (out["open"] == 21000).all()

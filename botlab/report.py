"""Turn a backtest into a readable markdown report + a one-line verdict."""
from __future__ import annotations

import os

import pandas as pd

from . import metrics, prop, validate
from .config import ACCOUNTS
from .engine import Result

# What a strategy must clear before it's allowed onto paper trading
GATES = {
    "min_trades": 100,
    "min_profit_factor": 1.3,
    "min_pass_prob": 0.5,        # Monte Carlo pass/payout probability
    "max_dll_day_rate": 0.05,    # share of traded days that hit the daily loss limit
}


def analyse(res: Result, account: str) -> dict:
    acct = ACCOUNTS[account]
    stats = metrics.summarize(res.trades, res.daily)
    if len(res.trades):
        traded_days = max(int((res.daily["trades"] > 0).sum()), 1)
        dll_days = res.trades.loc[res.trades["reason"] == "dll", "trading_day"].nunique()
        stats["dll_day_rate"] = round(dll_days / traded_days, 3)
    runs = prop.rolling_starts(res.daily, acct)
    roll = prop.summarize_runs(runs, acct)
    mc = prop.monte_carlo(res.daily, acct)
    oos = validate.out_of_sample(res)
    good = "payout" if acct["phase"] == "funded" else "pass"
    checks = {
        f"{GATES['min_trades']}+ trades": stats.get("trades", 0) >= GATES["min_trades"],
        f"profit factor >= {GATES['min_profit_factor']}":
            stats.get("profit_factor", 0) >= GATES["min_profit_factor"],
        "out-of-sample not failing": oos.get("verdict") in ("PASS", "WARN"),
        f"Monte Carlo {good} chance >= {int(GATES['min_pass_prob'] * 100)}%":
            (mc.get(f"{good}_prob") or 0) >= GATES["min_pass_prob"],
        f"hits the daily loss limit on <= {int(GATES['max_dll_day_rate'] * 100)}% of trading days":
            stats.get("dll_day_rate", 0) <= GATES["max_dll_day_rate"],
    }
    passed = all(checks.values())
    verdict = "CANDIDATE - ready for paper trading" if passed else "NOT READY"
    return {"account": account, "acct": acct, "stats": stats, "rolling": roll, "mc": mc,
            "oos": oos, "checks": checks, "verdict": verdict, "good": good}


def _kv_table(d: dict, skip=()) -> str:
    rows = ["| metric | value |", "|---|---|"]
    for k, v in d.items():
        if k in skip or isinstance(v, dict):
            continue
        rows.append(f"| {k.replace('_', ' ')} | {v} |")
    return "\n".join(rows)


def to_markdown(res: Result, a: dict, data_desc: str) -> str:
    s = res.settings
    st, good = a["stats"], a["good"]
    lines = [
        f"# {res.strategy} on {a['account']}",
        "",
        f"**Verdict: {a['verdict']}**",
        "",
        "## Gates",
        *[f"- [{'x' if ok else ' '}] {name}" for name, ok in a["checks"].items()],
        "",
        "## Setup",
        f"- Data: {data_desc}",
        f"- Risk ${s.risk:.0f}/trade, max {s.max_trades_per_day} trades/day, "
        f"double after loss: {'ON' if s.double_after_loss else 'off'}, DLL: ${s.dll or 0:.0f}",
        f"- Costs: ${s.commission_rt} round trip/contract, {s.slippage_ticks} tick slippage",
        f"- Strategy params: `{res.params}`",
        f"- Signals skipped (risk too small for 1 contract): {res.skipped_too_small}",
        "",
        "## Performance",
        _kv_table(st, skip=("exit_reasons",)),
        "",
        f"Exit reasons: {st.get('exit_reasons', {})}",
        "",
        f"## Prop sim - fresh {a['account']} started on every day",
        _kv_table(a["rolling"]),
        "",
        "_Overlapping start dates share the same days, so treat this as a rough guide._",
        "",
        "## Monte Carlo - days shuffled 2,000 times",
        _kv_table(a["mc"]),
        "",
        "## Out-of-sample check (first 70% vs last 30% of days)",
        f"Verdict: **{a['oos'].get('verdict', 'n/a')}** (split at {a['oos'].get('split_day', '-')})",
    ]
    for f in a["oos"].get("flags", []):
        lines.append(f"- ⚠️ {f}")
    if "in_sample" in a["oos"]:
        ins, oos = a["oos"]["in_sample"], a["oos"]["out_of_sample"]
        lines += ["", "| | in-sample | out-of-sample |", "|---|---|---|"]
        for k in ("trades", "net", "win_rate", "profit_factor", "avg_daily_pnl", "max_drawdown", "worst_day"):
            lines.append(f"| {k.replace('_', ' ')} | {ins.get(k, '-')} | {oos.get(k, '-')} |")
    wd = metrics.by_weekday(res.trades)
    if not wd.empty:
        lines += ["", "## By weekday", wd.to_markdown()]
    mo = metrics.monthly(res.daily)
    if len(mo):
        lines += ["", "## By month", mo.to_frame("pnl").to_markdown()]
    return "\n".join(lines) + "\n"


def save(res: Result, a: dict, data_desc: str, out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    stem = f"{res.strategy}__{a['account']}__risk{int(res.settings.risk)}"
    md_path = os.path.join(out_dir, stem + ".md")
    with open(md_path, "w") as f:
        f.write(to_markdown(res, a, data_desc))
    if len(res.trades):
        t = res.trades.copy()
        for c in ("entry_time", "exit_time"):
            t[c] = pd.to_datetime(t[c]).dt.tz_convert("Australia/Melbourne")
        t.to_csv(os.path.join(out_dir, stem + "__trades.csv"), index=False)
    return md_path

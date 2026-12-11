#!/usr/bin/env python3
"""The daily job: run every strategy in strategies.DAILY and write one summary report.

  python daily.py --data data/ --account lucidflex_50k_eval --risk 450
Writes reports/daily/YYYY-MM-DD.md (plus a full report per strategy in the same folder).
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import zoneinfo

from botlab import data as dl
from botlab.config import ACCOUNTS, LOCAL_TZ
from botlab.engine import Settings, run
from botlab.report import analyse, save
import strategies


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", default=["data/"])
    ap.add_argument("--account", default="lucidflex_50k_eval", choices=list(ACCOUNTS))
    ap.add_argument("--risk", type=float, default=450)
    ap.add_argument("--max-trades", type=int, default=2)
    ap.add_argument("--double-after-loss", action="store_true")
    ap.add_argument("--timeframe", default="3min", help="resample bars (Databento is 1-minute)")
    ap.add_argument("--recent-days", type=int, default=20, help="also show the last N trading days")
    ap.add_argument("--out", default="reports/daily")
    args = ap.parse_args(argv)

    today = dt.datetime.now(zoneinfo.ZoneInfo(LOCAL_TZ)).date()
    out_dir = os.path.join(args.out, str(today))
    df = dl.load(args.data)
    if args.timeframe:
        df = dl.resample(df, args.timeframe)
    acct = ACCOUNTS[args.account]
    desc = f"{df.index[0]:%Y-%m-%d} to {df.index[-1]:%Y-%m-%d}, {df['trading_day'].nunique()} trading days"
    good = "payout" if acct["phase"] == "funded" else "pass"

    rows = []
    for name in strategies.DAILY:
        s = Settings(risk=args.risk, max_trades_per_day=args.max_trades,
                     double_after_loss=args.double_after_loss, dll=acct["dll"])
        res = run(df, strategies.get(name), s)
        a = analyse(res, args.account)
        save(res, a, desc, out_dir)
        st = a["stats"]
        recent = res.daily.tail(args.recent_days)
        rows.append({
            "strategy": name, "verdict": a["verdict"], "trades": st.get("trades", 0),
            "net": st.get("net", 0), "PF": st.get("profit_factor", "-"),
            "win%": round(100 * st.get("win_rate", 0)), "worst day": st.get("worst_day", "-"),
            f"MC {good}%": round(100 * (a["mc"].get(f"{good}_prob") or 0)),
            "OOS": a["oos"].get("verdict", "-"),
            f"last {args.recent_days}d": round(float(recent["pnl"].sum()), 2),
        })

    rows.sort(key=lambda r: (r["verdict"].startswith("CANDIDATE"), r[f"MC {good}%"]), reverse=True)
    header = list(rows[0].keys())
    table = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    table += ["| " + " | ".join(str(r[h]) for h in header) + " |" for r in rows]
    md = "\n".join([
        f"# Daily bot-lab report - {today}",
        "",
        f"Account: **{args.account}**, risk ${args.risk:.0f}/trade, max {args.max_trades} trades/day",
        f"Data: {desc}",
        "",
        *table,
        "",
        "Full reports for each strategy are in this folder.",
        "Nothing here trades. Only Shaun and Awni move a strategy to paper trading.",
        "",
    ])
    path = os.path.join(out_dir, "SUMMARY.md")
    with open(path, "w") as f:
        f.write(md)
    print(md)
    print(f"-> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

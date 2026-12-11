#!/usr/bin/env python3
"""Backtest one strategy against one Lucid account.

Examples:
  python run.py --list
  python run.py --strategy orb_asia --data data/ --account lucidflex_25k_funded --risk 325 --double-after-loss
  python run.py --strategy orb_ny --data data/ --account lucidflex_50k_eval --risk 450 --set rr=2 min_range_pts=15
"""
from __future__ import annotations

import argparse
import ast
import sys

from botlab import data as dl
from botlab.config import ACCOUNTS
from botlab.engine import Settings, run
from botlab.report import analyse, save
import strategies


def parse_overrides(pairs):
    out = {}
    for p in pairs or []:
        k, v = p.split("=", 1)
        try:
            out[k] = ast.literal_eval(v)
        except (ValueError, SyntaxError):
            out[k] = v
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="list strategies and accounts")
    ap.add_argument("--strategy")
    ap.add_argument("--data", nargs="+", default=["data/"], help="CSV files, folders or globs")
    ap.add_argument("--timeframe", default=None, help="resample bars, e.g. 3min, 5min (only upward)")
    ap.add_argument("--account", default="lucidflex_25k_funded", choices=list(ACCOUNTS))
    ap.add_argument("--risk", type=float, default=300)
    ap.add_argument("--max-trades", type=int, default=2)
    ap.add_argument("--double-after-loss", action="store_true")
    ap.add_argument("--no-dll", action="store_true", help="ignore the account's daily loss limit")
    ap.add_argument("--commission", type=float, default=None, help="$ round trip per contract")
    ap.add_argument("--slippage", type=float, default=None, help="ticks per market fill")
    ap.add_argument("--from", dest="date_from")
    ap.add_argument("--to", dest="date_to")
    ap.add_argument("--set", nargs="*", help="override strategy params, e.g. rr=2 max_stop_pts=40")
    ap.add_argument("--out", default="reports")
    args = ap.parse_args(argv)

    if args.list:
        print("Strategies:", ", ".join(strategies.REGISTRY))
        print("Accounts:  ", ", ".join(ACCOUNTS))
        return 0
    if not args.strategy:
        ap.error("--strategy is required (or use --list)")

    df = dl.load(args.data)
    if args.timeframe:
        df = dl.resample(df, args.timeframe)
    if args.date_from:
        df = df[df.index >= args.date_from]
    if args.date_to:
        df = df[df.index < args.date_to]
    if df.empty:
        print("No bars in that date range.", file=sys.stderr)
        return 1

    acct = ACCOUNTS[args.account]
    s = Settings(risk=args.risk, max_trades_per_day=args.max_trades,
                 double_after_loss=args.double_after_loss,
                 dll=None if args.no_dll else acct["dll"])
    if args.commission is not None:
        s.commission_rt = args.commission
    if args.slippage is not None:
        s.slippage_ticks = args.slippage

    strat = strategies.get(args.strategy, **parse_overrides(args.set))
    res = run(df, strat, s)
    a = analyse(res, args.account)
    desc = f"{df.index[0]:%Y-%m-%d} to {df.index[-1]:%Y-%m-%d}, {len(df):,} bars, {df['trading_day'].nunique()} trading days"
    path = save(res, a, desc, args.out)

    st = a["stats"]
    print(f"{res.strategy} | {args.account} | {desc}")
    print(f"  trades {st.get('trades')}  net ${st.get('net')}  win {st.get('win_rate')}  "
          f"PF {st.get('profit_factor')}  maxDD ${st.get('max_drawdown')}  worst day ${st.get('worst_day')}")
    print(f"  Monte Carlo: {a['mc']}")
    print(f"  Out-of-sample: {a['oos'].get('verdict')}  {a['oos'].get('flags', [])}")
    print(f"  VERDICT: {a['verdict']}")
    print(f"  report -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

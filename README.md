# MNQ Bot Lab

Shaun and Awni's lab for building and testing your own MNQ bot. It backtests strategies with **Lucid's real rules built in** and gives each one a verdict.

Nothing in here trades. Strategies that pass go to paper trading first, then to TradingView → TradersPost → Lucid, the same way Sniper runs.

```
data/        your MNQ bar CSVs (TradingView exports or a paid data source)
strategies/  one file per strategy idea (copy template.py to start)
botlab/      the engine: fills, sizing, Lucid rules, stats, overfitting checks
reports/     backtest reports (daily/ = the Duet daily job)
run.py       backtest one strategy
daily.py     run every strategy in strategies.DAILY, write one summary
```

## Setup (one time)

1. Install Python 3.11+, then: `pip install -r requirements.txt`
2. Check it works: `python -m pytest -q` (should say 12 passed)
3. Smoke test on fake data: `python make_fake_data.py` then `python run.py --strategy orb_ny`
4. **Delete `data/FAKE_mnq_3m.csv`** once you have real data. Fake data results mean nothing.

## Getting real MNQ data

The tests are only as good as the data.

1. **Databento (what we use).** Dataset `GLBX.MDP3`, product MNQ, schema `OHLCV-1m`, CSV, no compression. The full MNQ history (2019 onward) cost $14.98 from the free $125 sign-up credit.
   - The file mixes every contract and spread. The loader keeps the highest-volume outright contract each day (the front month) automatically.
   - Run with `--timeframe 3min` to turn the 1-minute bars into 3-minute bars.
   - **Don't commit it to GitHub** (`data/*.csv` is gitignored). Vendor data can't be shared publicly.
2. **TradingView export.** Needs the **Plus** plan or higher (Essential can't export), and only covers what's loaded on the chart (about a month of 3m bars). Not worth paying for.

Any CSV with `time/open/high/low/close/volume` columns works.

Aim for **at least 1 year** of data before you believe any result, and 2+ years is better.

## Running a backtest

```bash
python run.py --list
python run.py --strategy orb_asia --account lucidflex_25k_funded --risk 325 --double-after-loss
python run.py --strategy orb_ny --account lucidflex_50k_eval --risk 450 --set rr=2 min_range_pts=15
python run.py --strategy orb_ny --from 2025-06-01 --to 2025-12-01
```

You get a markdown report and a trades CSV in `reports/`. Trade times are in Melbourne time.

## What the report checks

| Gate | Why |
|---|---|
| 100+ trades | fewer and it's luck |
| Profit factor ≥ 1.3 | $ won ÷ $ lost after costs. Win rate alone lies |
| Out-of-sample not failing | tuned on the first 70% of days, must still work on the last 30% |
| Monte Carlo pass/payout ≥ 50% | days shuffled 2,000 times against Lucid's rules |
| Daily loss limit hit on ≤ 5% of days | that's what keeps locking your 25K |

Pass all five → **CANDIDATE - ready for paper trading**. Anything else → **NOT READY**.

The prop sim uses the LucidFlex rules: end-of-day trailing max loss that locks at size + $100, the daily loss limit, 40% consistency on evals, and 5 profit days + $500 minimum payout on funded accounts. They're in `botlab/config.py`. Check them against Lucid's site now and then, because firms change rules.

## How fills work (pessimistic on purpose)

- A signal on a bar's close enters at the **next bar's open**, with 1 tick of slippage.
- If a bar touches both the stop and the target, the **stop wins**.
- Gaps through the stop fill at the gap price.
- Costs default to $1.50 round trip per contract. Change them with `--commission` and `--slippage`.

If a strategy only works with zero costs, it doesn't work.

## The pipeline for a new idea

1. Awni fills in `STRATEGY_TEMPLATE.md` with the rules in plain English.
2. Copy `strategies/template.py`, code the rules, and register it in `strategies/__init__.py`.
3. `python run.py --strategy <name> ...` and read the report.
4. Only change parameters a little, and re-check out-of-sample every time. If you tweak until it looks great, you've overfit.
5. CANDIDATE → write it in Pine Script → paper trade 2–4 weeks via TradersPost on a sim account.
6. If paper matches the backtest → go live on one account at low risk.

## Duet daily job

See `DUET_DAILY_JOB.md` for the text to paste into Claude Duet.

## The example strategies

- `orb_ny`: 9:30am New York opening range breakout.
- `orb_asia`: range 23:00–00:00 NY, trades 00:00–03:00 NY (about 4–7pm Melbourne, Sniper's window). **This is not Sniper's logic**, which is closed source.
- `template_vwap`: VWAP cross example, just there to show how to write a strategy.

None of these are tested on real data yet. They're starting points to beat, not recommendations.

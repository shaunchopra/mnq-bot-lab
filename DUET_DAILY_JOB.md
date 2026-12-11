# Claude Duet daily job

## Before you set it up
1. Push this folder to a **private** GitHub repo (e.g. `shaunchopra/mnq-bot-lab`).
2. Put real MNQ data in `data/` and delete `FAKE_mnq_3m.csv`.
3. In Duet, connect GitHub (and Gmail if you want the report emailed).
4. Paste the text below as a recurring daily task (e.g. 9am Melbourne, after the US session closes).

---

## Paste this into Duet

```
You are the research assistant for my MNQ futures bot lab, repo shaunchopra/mnq-bot-lab
(private, on GitHub). My trading partner is Awni. Every day:

1. Clone/pull the repo. pip install -r requirements.txt. Run `python -m pytest -q`.
   If tests fail, stop and email me what broke.

2. If data/ has a new CSV since yesterday, note it. If data/ only has FAKE_ files, stop and
   email me "no real data yet".

3. Run: python daily.py --data data/ --account lucidflex_50k_eval --risk 450
   Also run it with --account lucidflex_25k_funded --risk 325 --double-after-loss

4. Research ONE new strategy idea for MNQ intraday (sources: trading research, well-known
   setups like opening range, VWAP, prior-day levels, session ranges). Before testing,
   check RESEARCH_LOG.md and skip anything already tested.
   - Write the rules in ideas/<name>.md using STRATEGY_TEMPLATE.md, including section 11
     (what would prove it wrong) BEFORE you test.
   - Code it as strategies/<name>.py by copying strategies/template.py, register it in
     strategies/__init__.py (REGISTRY only, not DAILY).
   - Backtest with run.py on both accounts above.
   - You may try at most 3 parameter variations. Do not keep tweaking until it looks good.
     Report ALL variations you tried, not just the best one.

5. Add an entry to the top of RESEARCH_LOG.md (format is in the file), including failures.

6. Commit everything to a new branch duet/<YYYY-MM-DD> and open a pull request.
   Never push to main. Never change botlab/config.py, the engine, or the gates in
   botlab/report.py.

7. Email me (shaunchopra08@gmail.com) a short report:
   - The daily SUMMARY.md table
   - Today's idea, its verdict and one line on why
   - Any strategy that changed verdict since yesterday
   - Anything that looks broken or suspicious (e.g. results that are too good to be true)

Hard rules:
- You never trade, never touch TradingView alerts, TradersPost, Tradovate or Lucid.
- A strategy only goes to paper trading if Shaun or Awni decide it. You only recommend.
- Be honest. If nothing worked today, say so. A profit factor above 3 or a win rate above
  80% on hundreds of trades is more likely a bug or lookahead than a real edge. Flag it.
```

---

## Weekly (you and Awni, ~20 min)
1. Read the week's Duet emails and merge the PRs worth keeping.
2. Look at any CANDIDATE: does it make sense, or is it a fluke?
3. Pick at most one to write in Pine Script and paper trade.
4. Export fresh TradingView data into `data/` if you're not on a paid data source.

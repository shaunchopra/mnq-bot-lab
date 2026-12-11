# Research log

One entry per research session (human or Duet). Newest at the top.
Write down failures too, so nobody re-tests a dead idea.

Format:

```
## YYYY-MM-DD - <idea name>   (by: Shaun / Awni / Duet)
- Hypothesis:
- Strategy file:
- Data range:
- Result: verdict, PF, MC pass %, OOS verdict
- Decision: drop / tweak / send to Shaun+Awni for paper trading
- Notes:
```

---

## 2026-12-11 - repo set up   (by: Claude)
- Engine, Lucid rules, example strategies (orb_ny, orb_asia, template_vwap) added.
- Tested only on FAKE random data so far, so no real results yet.
- Next: load real MNQ data into data/ and run `python daily.py`.

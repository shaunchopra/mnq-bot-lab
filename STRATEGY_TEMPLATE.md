# Strategy one-pager

> Copy this file to `ideas/<name>.md` and fill it in before anyone writes code.
> If a rule can't be written down exactly, the bot can't follow it.

**Name:**
**Written by:**
**Date:**

## 1. The idea in one sentence
_Why should this make money? What are other traders doing wrong that we take advantage of?_

## 2. Market and timeframe
- Instrument: MNQ
- Chart timeframe:
- Candle type: regular (not Heikin Ashi, it lies in backtests)

## 3. When it's allowed to trade (New York time + Melbourne time)
- Start:
- Last new entry:
- Close everything by:
- Days to skip (e.g. FOMC, CPI, half days):

## 4. Long entry - exact conditions, all must be true
1.
2.
3.

## 5. Short entry - exact conditions (or "long only")
1.
2.

## 6. Stop loss
_Where exactly? Fixed points, below a swing, other side of a range? Max size?_

## 7. Take profit
_Fixed R:R? Level? Trailing? Partial exits?_

## 8. Trade management
- Max trades per day:
- After a loss: stop / keep going / double size?
- Move stop to breakeven? When?

## 9. Filters - when NOT to trade
_E.g. range too small or too big, after a big news candle, low volume._

## 10. Settings we're allowed to tune (and sensible ranges)
| setting | default | test range |
|---|---|---|
| | | |

_Keep this short. Every extra setting is another way to overfit._

## 11. What would prove this idea WRONG?
_Decide before testing. E.g. "profit factor under 1.2 out-of-sample" or "only works in one month"._

## 12. Results (filled in after backtesting)
- Data range:
- Report file:
- Verdict:
- Notes:

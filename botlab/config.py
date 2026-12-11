"""Contract specs, trading costs and prop-firm account rules.

Lucid rules below were checked on 2026-12-11 against
https://tradetanto.com/learn/lucid-trading-rules-explained-every-plan-rule-and-limit
Re-check Lucid's own site before trusting them - prop firms change rules often.
"""

# Micro E-mini Nasdaq-100 futures
MNQ = {
    "symbol": "MNQ",
    "tick_size": 0.25,     # smallest price move
    "point_value": 2.0,    # $ per 1.00 point per contract ($0.50 per tick)
}

# Default trading costs - change to match your real fills
COSTS = {
    "commission_rt": 1.50,   # $ round trip per contract (entry + exit)
    "slippage_ticks": 1,     # ticks lost on market entries and stop exits
}

# LucidFlex rules. All $ amounts.
#   mll  = max loss limit, end-of-day trailing, locks at size + 100
#   dll  = daily loss limit (hit it and you're locked for the day, not blown)
ACCOUNTS = {
    "lucidflex_25k_eval": {
        "phase": "eval", "size": 25_000, "target": 1_250, "mll": 1_000,
        "dll": 600, "consistency": 0.40,
    },
    "lucidflex_50k_eval": {
        "phase": "eval", "size": 50_000, "target": 3_000, "mll": 2_000,
        "dll": 1_200, "consistency": 0.40,
    },
    "lucidflex_100k_eval": {
        "phase": "eval", "size": 100_000, "target": 6_000, "mll": 3_000,
        "dll": 1_800, "consistency": 0.40,
    },
    "lucidflex_25k_funded": {
        "phase": "funded", "size": 25_000, "mll": 1_000, "dll": 600,
        "profit_days_needed": 5, "min_profit_day": 100,
        "min_payout": 500, "payout_share": 0.50, "max_payout": 1_000,
    },
    "lucidflex_50k_funded": {
        "phase": "funded", "size": 50_000, "mll": 2_000, "dll": 1_200,
        "profit_days_needed": 5, "min_profit_day": 150,
        "min_payout": 500, "payout_share": 0.50, "max_payout": 2_000,
    },
    "lucidflex_100k_funded": {
        "phase": "funded", "size": 100_000, "mll": 3_000, "dll": 1_800,
        "profit_days_needed": 5, "min_profit_day": 200,
        "min_payout": 500, "payout_share": 0.50, "max_payout": 2_500,
    },
}

# Exchange-time conventions. NQ trades ~23h/day; a trading day starts 18:00 New York time.
EXCHANGE_TZ = "America/New_York"
SESSION_START_HOUR = 18
LOCAL_TZ = "Australia/Melbourne"

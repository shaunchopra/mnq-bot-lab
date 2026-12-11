"""Strategy registry. Add new strategies here so run.py and daily.py can find them."""
from .opening_range import OpeningRange, OpeningRangeAsia
from .template import TemplateVWAP

REGISTRY = {
    "orb_ny": OpeningRange,
    "orb_asia": OpeningRangeAsia,
    "template_vwap": TemplateVWAP,
}

# Strategies the daily job runs every day. Add proven candidates here, remove dead ones.
DAILY = ["orb_ny", "orb_asia", "template_vwap"]


def get(name: str, **overrides):
    if name not in REGISTRY:
        raise KeyError(f"Unknown strategy '{name}'. Options: {', '.join(REGISTRY)}")
    return REGISTRY[name](**overrides)

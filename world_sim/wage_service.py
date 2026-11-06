"""One authoritative wage service for World-Sim (wage-backbone completion,
D8 step 2, Class R).

WHY THIS MODULE EXISTS
-----------------------
Wage clearing used to live only in a wrapper (``wage_clearing.py``):
after each base step it set ``EconomyWorld.band_wage`` from measured
free skilled/lab shares, and only the economy's own wage bill, price
index, real wage, and bail self-post limit moved.  Every other layer
read a module constant ``WAGE_PER_DAY = 2.0``.  This module holds the
clearing rule (ported VERBATIM from the wrapper — same constants,
same target, same 1%/day cap, same rounding) plus the PUBLISHED-wage
readers every layer uses, so there is exactly one wage authority:
``EconomyWorld``.

HOW THE WAGE REACHES A LAYER (uniform one-day lag)
---------------------------------------------------
``EconomyWorld`` owns the wage state.  At the START of its step it
promotes the wage computed at the end of the previous day onto the
shared construction-world object (``cw`` — the one object every layer
already reaches via ``self.cw``), as:

* ``cw.wage_bands`` — dict band -> operative wage for today;
* ``cw.wage_blended_by_town`` — dict town -> operative blended wage
  for today (skill-weighted mean of the band wages);
* ``cw.wage_published_day`` — the day the wage was computed
  (yesterday, by construction).

At the END of its step it computes the NEXT wage from that day's
construction ledgers and holds it (on ``EconomyWorld`` itself, NOT on
``cw``) until the next step's promotion.  So every layer — inner
layers stepping inside ``base.step()``, the economy's own wage bill,
and outer layers stepping after the economy — reads the SAME
vintage on a given day: yesterday's published wage.  No layer reads
a same-day wage, even layers that step after the economy in the
chain.  That is the design's load-bearing choice (design §2.4):
construction steps inside the base chain before the economy, so a
same-day rule would give construction yesterday's wage and
companies today's wage in the same simulated day.

READERS AND FALLBACKS
---------------------
* Staff-count layers (services, insurance, property, transport,
  media, settlement layers) read ONE blended wage per town:
  ``published_blended_wage(cw, town)``.  They have no staff skill
  data, so they cannot assign workers to bands.
* Layers that know a workforce split use the band wages directly
  (the economy's own bill, via ``band_wage``; the bail limit, via
  the mean band wage — both already read ``EconomyWorld`` itself).
* A town with no published blended wage (a settlement, which has
  no construction ledger, or any town before the first publish)
  reads the MEAN of the published blended wages — a documented
  fallback, not a town-specific wage.  Settlements are excluded
  from the clearing SIGNAL (backbone towns only, wrapper scope),
  but they still pay wages, so they pay the mean.
* If NO wage has ever been published (standalone layer tests,
  pre-backbone checkpoints), the readers fall back to the old flat
  $2.00 / base bands, exactly as ``bail_prison.py``'s
  ``FALLBACK_WAGE`` already does.  A fallback that silently became
  the wage would recreate the gap this build closes, so the
  fallback is the flat rate, never a computed wage.

This module imports NOTHING from world_sim: every layer may import
it without creating a chain-import cycle.  It holds NO world state
of its own — the state lives on ``EconomyWorld`` (next wage) and on
``cw`` (published wage).  The pure functions here are the same
functions the wrapper used, moved, not rewritten.
"""

from __future__ import annotations

from typing import Dict, Mapping, Optional

# -- clearing rule, ported verbatim from wage_clearing.py -------------
BASE_FLAT_WAGE = 2.0
BAND_MULTIPLIERS = {"unskilled": 0.75, "skilled": 1.25, "professional": 2.00}
SKILLED_SHARE = 0.30  # construction.py SKILLED_SHARE, mirrored, not redefined
NEUTRAL_FREE_SHARE = 0.75
SENSITIVITY = 0.60
MAX_DAILY_MOVE = 0.01  # 1% of current wage per day, toward target
WAGE_FLOOR_FACTOR = 0.60
WAGE_CAP_FACTOR = 1.60
BASE_BAND_WAGE = {b: BASE_FLAT_WAGE * m for b, m in BAND_MULTIPLIERS.items()}
FALLBACK_WAGE = 2.0
FALLBACK_SKILL = 0.50


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def target_wage(band: str, free_share: float) -> float:
    """Target wage for a band at a measured free share (no state)."""
    base = BASE_BAND_WAGE[band]
    target = base * (1.0 + SENSITIVITY * (NEUTRAL_FREE_SHARE - free_share))
    return round(clamp(target, WAGE_FLOOR_FACTOR * base, WAGE_CAP_FACTOR * base), 4)


def adjust_wage(current: float, target: float) -> float:
    """Move current toward target by at most MAX_DAILY_MOVE of current."""
    if target == current:
        return current
    step = clamp(target - current, -MAX_DAILY_MOVE * current,
                 MAX_DAILY_MOVE * current)
    return round(current + step, 4)


def free_shares_from_ledgers(ledgers) -> Dict[str, float]:
    """Pool-weighted free shares from construction ledgers.

    ledgers maps town -> an object with labour_pool, free_lab,
    free_skilled, graduates_skilled_pool.  Returns shares in [0, 1],
    or NEUTRAL_FREE_SHARE for a signal whose pool total is 0.
    Backbone towns only: settlements have no construction ledgers
    and are excluded from the signal by construction (they are
    simply absent from the ledgers dict).
    """
    sk_pool = sk_free = lab_pool = lab_free = 0.0
    for led in ledgers.values():
        pool = float(getattr(led, "labour_pool", 0.0) or 0.0)
        sk_pool += pool * SKILLED_SHARE + float(
            getattr(led, "graduates_skilled_pool", 0.0) or 0.0)
        sk_free += float(getattr(led, "free_skilled", 0.0) or 0.0)
        lab_pool += pool * (1.0 - SKILLED_SHARE)
        lab_free += float(getattr(led, "free_lab", 0.0) or 0.0)
    return {
        "skilled": (sk_free / sk_pool) if sk_pool > 0 else NEUTRAL_FREE_SHARE,
        "lab": (lab_free / lab_pool) if lab_pool > 0 else NEUTRAL_FREE_SHARE,
    }


def band_shares(skill: float) -> Dict[str, float]:
    """Skill-derived band shares, exactly as EconomyWorld computes them.

    professional = 0.10 x skill, skilled = 0.45 x skill, unskilled =
    the remainder, normalised (the three sum to 1.0 by construction).
    """
    prof = 0.10 * skill
    skilled = 0.45 * skill
    unsk = max(0.0, 1.0 - prof - skilled)
    total = prof + skilled + unsk
    return {"professional": prof / total,
            "skilled": skilled / total,
            "unskilled": unsk / total}


def blended_wage(band_wage: Mapping[str, float], skill: float) -> float:
    """Skill-weighted mean of the band wages for one town.

    This is a derived READ of the band wages, never a fourth wage:
    one authority, two read shapes.
    """
    shares = band_shares(skill)
    return float(sum(shares[band] * float(band_wage[band])
                     for band in shares))


# -- published-wage readers (what layers call) ------------------------

def _published_bands(cw) -> Optional[Dict[str, float]]:
    if cw is None:
        return None
    bands = getattr(cw, "wage_bands", None)
    if isinstance(bands, dict) and bands:
        try:
            return {b: float(bands[b]) for b in BAND_MULTIPLIERS}
        except Exception:
            return None
    return None


def published_band_wage(cw, band: str) -> float:
    """Operative band wage for today, or the base band wage as fallback."""
    bands = _published_bands(cw)
    if bands is not None:
        return bands[band]
    return BASE_BAND_WAGE[band]


def published_blended_wage(cw, town: str) -> float:
    """Operative blended wage for a town for today.

    Exact town hit first.  A town with no published wage (settlement,
    or any town before the first publish) reads the MEAN of the
    published blended wages.  With nothing published at all, the
    flat $2.00 fallback applies (standalone tests, pre-backbone
    checkpoints).
    """
    if cw is not None:
        blended = getattr(cw, "wage_blended_by_town", None)
        if isinstance(blended, dict) and blended:
            if town in blended:
                return float(blended[town])
            vals = [float(v) for v in blended.values()]
            if vals:
                return sum(vals) / len(vals)
    return FALLBACK_WAGE


def published_mean_wage(cw) -> float:
    """Mean operative blended wage across published towns, else $2.00."""
    if cw is not None:
        blended = getattr(cw, "wage_blended_by_town", None)
        if isinstance(blended, dict) and blended:
            vals = [float(v) for v in blended.values()]
            if vals:
                return sum(vals) / len(vals)
    return FALLBACK_WAGE

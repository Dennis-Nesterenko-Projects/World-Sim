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

# -- per-payment wage trace (wage lane, leg 1, gaps-log:15651) ----------
#
# One wage payment traces from a named employer to a named person
# or family record, amount conserved within 1e-6. The trace is a
# RECORD of a payment that already happens, not a new payroll: the
# blended-wage computation above stays intact, and no paid amount
# changes. A row is built per operation wage bill at the
# companies.py wage-bill site; the recipient is resolved by
# resolve_trace_recipient from live family records in the bill's
# town (prefer the family whose home_company_id is the employer
# company, else the first family in town by entity_id --
# deterministic, no invented names: every name on a row comes
# from a live company or family record). A bill in a town with
# no family record yields no row and is reported unresolved,
# never assigned a made-up recipient.
#
# Pure functions only: this module still holds NO world state
# (see module docstring). The rows live on the household-cash
# ledger (ledger.wage_payment_traces_today/_cum); the assembly
# call site is HouseholdCashWorld.step, which joins the
# companies bills with the housing families each day.


def make_wage_payment_trace(day: int, employer_id: str,
                            employer_name: str, employer_kind: str,
                            town: str, workforce: float,
                            wage_rate: float, amount: float,
                            recipient_family_id: str,
                            recipient_family_name: str) -> dict:
    """One traced wage payment row (record only, no cash moves).

    ``amount`` must equal ``workforce * wage_rate``: the amount
    is the wage bill already booked at the companies wage-bill
    site, restated with its employer and its recipient, never
    recomputed or rounded.
    """
    amount = float(amount)
    if amount < 0.0 or float(workforce) < 0.0:
        raise ValueError("wage trace: negative workforce or amount")
    expect = float(workforce) * float(wage_rate)
    if abs(amount - expect) > 1e-9:
        raise ValueError(
            "wage trace: amount %.9f != workforce * wage_rate %.9f"
            % (amount, expect))
    return {
        "day": int(day),
        "employer_id": str(employer_id),
        "employer_name": str(employer_name),
        "employer_kind": str(employer_kind),
        "town": str(town),
        "workforce": float(workforce),
        "wage_rate": float(wage_rate),
        "amount": amount,
        "recipient_kind": "family",
        "recipient_family_id": str(recipient_family_id),
        "recipient_family_name": str(recipient_family_name),
    }


def resolve_trace_recipient(employer_company_id: str, town: str,
                            families_by_town: dict):
    """Deterministic recipient family for one wage bill.

    ``families_by_town`` maps town -> live family objects with
    ``entity_id``, ``name``, ``home_company_id``. Prefer a family
    whose home company is the employer; else the first family in
    town by entity_id. None when the town has no family record.
    """
    fams = list((families_by_town or {}).get(town, []) or [])
    if not fams:
        return None
    for fam in fams:
        if str(getattr(fam, "home_company_id", "") or "") == str(
                employer_company_id):
            return fam
    return sorted(fams, key=lambda f: str(getattr(f, "entity_id", "")))[0]


def trace_rows_for_bills(day: int, bills, families_by_town: dict):
    """Build per-payment trace rows for one day's wage bills.

    ``bills``: list of dicts with employer_id, employer_name,
    employer_kind, town, workforce, wage_rate, amount (as
    recorded at the companies wage-bill site).
    Returns (rows, unresolved): rows carry a named family
    recipient; unresolved lists bills with no family in town.
    Traced sum per town equals the bills sum per town exactly
    (same floats, no rounding) for every resolved bill.
    """
    rows = []
    unresolved = []
    for bill in bills or []:
        fam = resolve_trace_recipient(
            str(bill.get("employer_id", "")),
            str(bill.get("town", "")), families_by_town)
        if fam is None:
            unresolved.append(dict(bill))
            continue
        rows.append(make_wage_payment_trace(
            day,
            str(bill.get("employer_id", "")),
            str(bill.get("employer_name", "")),
            str(bill.get("employer_kind", "")),
            str(bill.get("town", "")),
            float(bill.get("workforce", 0.0)),
            float(bill.get("wage_rate", 0.0)),
            float(bill.get("amount", 0.0)),
            str(getattr(fam, "entity_id", "")),
            str(getattr(fam, "name", ""))))
    return rows, unresolved


def sum_trace_by_town(rows) -> dict:
    """Traced amount per town (for the conservation check)."""
    out: dict = {}
    for row in rows or []:
        out[str(row["town"])] = out.get(str(row["town"]), 0.0) + float(
            row["amount"])
    return out

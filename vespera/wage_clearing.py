"""Labour-market wage clearing (think-tank item 1, Phase 1).

Wages must respond to MEASURED skilled scarcity/slack, not to a fixed
$2.  The evidence for the gap: companies.py:295 sets WAGE_PER_DAY =
2.0, services.py:136 repeats it, and economy.py:284-285 sets band
wages as fixed multiples (0.75x / 1.25x / 2.00x) with no update rule,
while the scarcity signal already exists unused in the construction
ledgers (construction.py:387-402: labour pool, free labour, free
skilled).

THE HONEST WRAPPER FORM, AND WHAT IT DOES AND DOES NOT MOVE
--------------------------------------------------------------
This is a wrapper over BailPrisonWorld, new files only.  It does NOT
edit any existing module, so the running 10-year process (already
loaded in memory) is undisturbed, and it does NOT touch
run_long_run.py, checkpoint.py, or LongRun10Year_Vault/.

The sim's only MUTABLE wage state is EconomyWorld.band_wage: it is
set once in economy.py __init__ and read every day by
_economy._step_wages_index to compute the wage bill, the price-index
wage component, and real wages.  It is never reset by the base step.
So this wrapper, after each base step, sets band_wage to the
clearing wage computed from that day's measured scarcity.  The next
day's base step then uses the clearing wage for its wage bill.
Wages therefore affect NEXT-day decisions and aggregates, not
same-day ones -- that lag is stated, not hidden.

What this does NOT move, stated plainly: the many WAGE_PER_DAY =
2.0 module constants (companies.py, services.py, construction.py,
etc.) are constants, not state.  A wrapper cannot move a constant
without editing those modules, and editing them would change the
long-run chain if it were ever reloaded.  Company and service wage
bills in those layers therefore still use $2.00, while the economy's
measured wage bill, price index, real wage, and the bail self-post
limit (90 x mean band wage, bail_prison.py) move with clearing.
Making clearing reach company wage bills is a future BACKBONE
change (replace WAGE_PER_DAY reads with the economy band wage or a
wage service); it is NOT faked here by inventing a second wage bill
or by debiting company cash in a layer ledger.

THE CLEARING RULE, STATED EXACTLY
-----------------------------------
Signal (measured, per day, after the base step): for each backbone
town with a construction ledger, free_skilled and free_lab from the
ledger, and the pools they are free out of:

    skilled_pool(town) = labour_pool * SKILLED_SHARE
                         + graduates_skilled_pool
    lab_pool(town)     = labour_pool * (1 - SKILLED_SHARE)
    free_skilled_share = sum(free_skilled) / sum(skilled_pool)
    free_lab_share     = sum(free_lab) / sum(lab_pool)

pooled across towns, weighted by pool size.  Settlements have no
construction ledgers, so they are excluded from the signal and that
exclusion is stated here; the three backbone towns are the signal.
SKILLED_SHARE = 0.30 comes from construction.py, not from this
module.  If a pool total is 0, that share is treated as neutral
(no movement from that signal that day).

Target wage for a band, from its signal:

    target = base_band_wage
             * (1 + SENSITIVITY * (NEUTRAL_FREE_SHARE - free_share))
    target clipped to [FLOOR_FACTOR, CAP_FACTOR] x base_band_wage.
    With free_share in [0, 1] the effective target range is
    [0.85, 1.45] x base (asymmetric because neutral is 0.75, not
    0.50); the floor/cap are wider safety bounds that a valid
    free share can never reach.

with base_band_wage = 2.00 x band multiplier (unskilled 1.50,
skilled 2.50, professional 4.00 -- the economy's own multipliers).
Skilled and professional bands use the skilled signal; the
unskilled band uses the lab signal.  NEUTRAL_FREE_SHARE = 0.75 is
the clearing reference: when three quarters of a pool is still
free, employers can hire without bidding up; below that, bidding
starts and wages rise; above it, slack pushes wages down.  It is a
documented reference constant, not a measured quantity and not a
preset wage list -- the WAGE itself is never preset, it is computed
from the measured free share every day.

Movement: the clearing wage moves toward its target by at most
MAX_DAILY_MOVE = 1% of the current wage per day.  That cap is the
smoothing: a one-day hiring blip cannot jump wages, and a sustained
tightening moves wages steadily, day after day.  Wages are rounded
to 4 decimal places in state, so the history is exactly
reproducible.

No named workers, no scripted outcome, no preset wage list: the
only inputs are the measured free shares and the constants above.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from vespera.bail_prison import BailPrisonWorld

# -- constants (documented above) ------------------------------------
BASE_FLAT_WAGE = 2.0
BAND_MULTIPLIERS = {"unskilled": 0.75, "skilled": 1.25, "professional": 2.00}
SKILLED_SHARE = 0.30  # construction.py SKILLED_SHARE, mirrored, not redefined
NEUTRAL_FREE_SHARE = 0.75
SENSITIVITY = 0.60
MAX_DAILY_MOVE = 0.01  # 1% of current wage per day, toward target
WAGE_FLOOR_FACTOR = 0.60
WAGE_CAP_FACTOR = 1.60
BASE_BAND_WAGE = {b: BASE_FLAT_WAGE * m for b, m in BAND_MULTIPLIERS.items()}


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


@dataclass
class WageDay:
    day: int
    free_skilled_share: float
    free_lab_share: float
    wage_unskilled: float
    wage_skilled: float
    wage_professional: float
    wage_bill_cumulative: float
    flat_bill_cumulative: float

    @property
    def wage_bill_diff(self) -> float:
        return self.wage_bill_cumulative - self.flat_bill_cumulative


class WageClearingWorld:
    """BailPrisonWorld + labour-market wage clearing (layer, wrapper-only).

    After each base step the economy band wage is set to the clearing
    wage; the next base step's wage bill, price index and bail
    self-post limit use it.  See the module header for the full
    honest-form statement, including what this does NOT move.
    """

    def __init__(self, seed: int = 20261024):
        self.seed = seed
        self.day = 0
        self.base = BailPrisonWorld(seed=seed)
        self.cw = self.base.cw
        self.events: List[str] = []
        self.wages: Dict[str, float] = dict(BASE_BAND_WAGE)
        self.history: List[WageDay] = []
        self._prev_bill: float = 0.0
        self._prev_flat: float = 0.0

    # -- helpers ------------------------------------------------------
    def _walk(self):
        seen = set()
        stack = [self.base]
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            yield obj
            try:
                vals = list(vars(obj).values())
            except Exception:
                continue
            for v in vals:
                if isinstance(v, dict):
                    stack.extend(v.values())
                elif isinstance(v, list):
                    stack.extend(v)
                elif hasattr(v, "__dict__"):
                    stack.append(v)

    def _find_obj(self, type_name: str):
        for obj in self._walk():
            if type(obj).__name__ == type_name:
                return obj
        return None

    def _economy(self):
        return self._find_obj("EconomyWorld")

    def _measure(self) -> Dict[str, float]:
        ledgers = getattr(self.cw, "ledgers", {}) or {}
        return free_shares_from_ledgers(ledgers)

    # -- step -----------------------------------------------------------
    def _step_wages(self) -> None:
        shares = self._measure()
        econ = self._economy()
        new_wages: Dict[str, float] = {}
        for band in ("unskilled", "skilled", "professional"):
            signal = shares["lab"] if band == "unskilled" else shares["skilled"]
            tgt = target_wage(band, signal)
            new_wages[band] = adjust_wage(self.wages[band], tgt)
        self.wages = new_wages
        if econ is not None:
            # The effect channel: the base step reads band_wage daily.
            # This write happens AFTER today's base step, so it takes
            # effect in tomorrow's wage bill (one-day lag, stated).
            for band, wage in self.wages.items():
                econ.band_wage[band] = wage
        bill = flat = 0.0
        if econ is not None:
            bill = float(sum((getattr(econ, "wage_bill_by_town", {}) or {}).values()))
            flat = float(sum((getattr(econ, "flat_bill_by_town", {}) or {}).values()))
        self.history.append(WageDay(
            day=self.day,
            free_skilled_share=round(shares["skilled"], 4),
            free_lab_share=round(shares["lab"], 4),
            wage_unskilled=self.wages["unskilled"],
            wage_skilled=self.wages["skilled"],
            wage_professional=self.wages["professional"],
            wage_bill_cumulative=round(bill, 2),
            flat_bill_cumulative=round(flat, 2)))
        self._prev_bill, self._prev_flat = bill, flat
        self.events.append(
            f"day {self.day}: wage clearing free skilled "
            f"{shares['skilled']:.3f}, free lab {shares['lab']:.3f}; "
            f"bands unskilled ${self.wages['unskilled']:.4f}, skilled "
            f"${self.wages['skilled']:.4f}, professional "
            f"${self.wages['professional']:.4f}")

    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        self._step_wages()

    def run(self, days: int) -> "WageClearingWorld":
        for _ in range(days):
            self.step()
        return self

    # -- reporting --------------------------------------------------------
    def wage_summary(self) -> Dict[str, object]:
        first = self.history[0] if self.history else None
        last = self.history[-1] if self.history else None
        return {
            "days": len(self.history),
            "wage_unskilled_start": first.wage_unskilled if first else None,
            "wage_skilled_start": first.wage_skilled if first else None,
            "wage_professional_start": first.wage_professional if first else None,
            "wage_unskilled_end": last.wage_unskilled if last else None,
            "wage_skilled_end": last.wage_skilled if last else None,
            "wage_professional_end": last.wage_professional if last else None,
            "wage_unskilled_min": min((h.wage_unskilled for h in self.history), default=None),
            "wage_unskilled_max": max((h.wage_unskilled for h in self.history), default=None),
            "wage_skilled_min": min((h.wage_skilled for h in self.history), default=None),
            "wage_skilled_max": max((h.wage_skilled for h in self.history), default=None),
            "wage_professional_min": min((h.wage_professional for h in self.history), default=None),
            "wage_professional_max": max((h.wage_professional for h in self.history), default=None),
            "free_skilled_start": first.free_skilled_share if first else None,
            "free_skilled_end": last.free_skilled_share if last else None,
            "free_lab_start": first.free_lab_share if first else None,
            "free_lab_end": last.free_lab_share if last else None,
            "wage_bill_cumulative": last.wage_bill_cumulative if last else 0.0,
            "flat_bill_cumulative": last.flat_bill_cumulative if last else 0.0,
            "wage_bill_diff": last.wage_bill_diff if last else 0.0,
        }

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        s = self.wage_summary()
        for k, v in s.items():
            if isinstance(v, (int, float)):
                t[f"wage_{k}"] = float(v)
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Wage history: one record per day, shares in [0,1], wages
        # within the documented floor/cap, daily move at most 1%
        # (plus rounding to 4dp, tolerance 1e-3 on the ratio).
        if len(self.history) != self.day:
            gaps.append(f"wage history {len(self.history)} != days {self.day}")
            passed = False
        prev: Optional[WageDay] = None
        for h in self.history:
            if not (0.0 <= h.free_skilled_share <= 1.0
                    and 0.0 <= h.free_lab_share <= 1.0):
                gaps.append(f"day {h.day}: free share outside [0,1]")
                passed = False
                break
            for band, wage, base in (
                    ("unskilled", h.wage_unskilled, BASE_BAND_WAGE["unskilled"]),
                    ("skilled", h.wage_skilled, BASE_BAND_WAGE["skilled"]),
                    ("professional", h.wage_professional, BASE_BAND_WAGE["professional"])):
                if not (WAGE_FLOOR_FACTOR * base - 1e-9
                        <= wage <= WAGE_CAP_FACTOR * base + 1e-9):
                    gaps.append(f"day {h.day}: {band} wage ${wage} outside floor/cap")
                    passed = False
            if prev is not None:
                for cur, old in ((h.wage_unskilled, prev.wage_unskilled),
                                 (h.wage_skilled, prev.wage_skilled),
                                 (h.wage_professional, prev.wage_professional)):
                    if old > 0 and abs(cur - old) / old > MAX_DAILY_MOVE + 0.001:
                        gaps.append(f"day {h.day}: wage move exceeds 1% cap")
                        passed = False
            prev = h
        else:
            checks.append("wage history reconciles: shares in [0,1], "
                          "wages within floor/cap, daily move <= 1%")
        econ = self._economy()
        if econ is not None:
            econ_ok = True
            for band, wage in self.wages.items():
                if abs(float(econ.band_wage[band]) - wage) > 1e-9:
                    gaps.append(f"economy band_wage[{band}] != clearing wage")
                    passed = False
                    econ_ok = False
            if econ_ok:
                checks.append("economy band_wage equals clearing wage")
        return passed, checks, gaps

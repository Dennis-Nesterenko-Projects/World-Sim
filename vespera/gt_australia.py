"""Ground-truth standalone pilot: Australia (2010 era).

GT_Australia_World wraps BailPrisonWorld (the canonical chain) and adds
ONE pilot layer, computed as SHADOW figures on backbone-measured
quantities. It never writes a backbone ledger, treasury, or company
cash, and it never sums a shadow figure with a backbone total.

Spec: vespera-ground-truth-pilot-specs.md (Australia profile §1.1,
§2.2, §4; gates §6.3; acceptance §6.4; CALIB §8). Shared machinery:
vespera/ground_truth_pilot.py (Phase 0, read-only here).

ROLE MAPPING (spec §2.1, role labels only, no real place names)
---------------------------------------------------------------
The BailPrisonWorld chain is seed-fixed to three towns at 12,000 /
9,000 / 6,000 — exactly the pilot convention split. The pilot maps
roles onto those engine slots; the slot names are the fixed chain's
town names, NOT Australian places, and the vault says so:

  capital (12,000)      -> Ironbridge slot (government seat)
  coastal (9,000)       -> Lakeside slot   (coastal flag set)
  agricultural (6,000)  -> Harrowfield slot

Capital: the capital slot, so MigrationSettlementWorld's default
capital_town ("Ironbridge") and population_growth mode are already
the pilot configuration. No labelled scenario events, no god-mode,
no LLM calls.

2010 OVERLAY
------------
academia_start_stage = 4 is set on the chain's ConstructionWorld
BEFORE the first base step. This is the merged hook's own field
(construction.py _apply_academia_start), NOT a bare setattr to
academia_stage (forbidden: it would leave students/faculty/town/
university id at defaults and yield 5.0 graduates from nothing).
The overlay starts construction-world (telecom-gate) academia only;
EmergentGenerationWorld AcademiaState is untouched. No site is
built and no capital is spent by the hook — the vault must never
report a university "site" from it.

LAYER-OFF CONTROL (gate §6.3.4, stated precisely)
-------------------------------------------------
layer_enabled=False disables ONLY the shadow layer. The stage-4
overlay is part of world construction, not of the shadow layer, so
the control world is GT_Australia_World(layer_enabled=False) with
the same stage-4 hook. The control therefore proves what gate 4
actually claims: the shadow layer adds figures and never moves
backbone figures. The overlay's own delta against the default
stage-0 BailPrisonWorld (graduates, telecom gates) is reported
separately as informational, because stage 4 moves those figures
by design.

CALIB DISCIPLINE (spec §8)
---------------------------
Every filled value below cites its library section, publisher, URL,
and vintage in GT_Australia_Vault/Reports/CALIB_Provenance.md.
A placeholder the library does not supply at usable granularity is
left UNFILLED and its shadow is NOT computed — never estimated from
a mean, a developed-nation average, or another country's figure.
The library explicitly forbids those substitutions, and this module
obeys it:

  FILLED (library-verified):
    AU-cohort-mix, AU-energy-mix, AU-payer-shares (funding split),
    AU-tax-legs (PARTIAL: tier structure + Commonwealth ratios),
    AU-school-funding (PARTIAL: affiliation shares only),
    AU-resource-weights (tendency descriptors only, NOT applied —
      the generator takes no weight hints without an inner change,
      so the drawn mix is reported instead, spec §2.1),
    telecom-rebase: NOT re-based (formula unfilled, see below).
  UNFILLED (shadow not computed, reason recorded):
    AU-sector-shares (annual averages not extracted; NAICS-ANZSIC
      bridge G1 missing — library labour §6 G1/G4),
    AU-deposit-cap (no Australian cap figure extracted),
    AU-cb-mandate (cash-rate path known, mandate target value
      not extracted for the RBA),
    AU-gap-share (bulk-billing/gap split not broken out; the
      individuals' 17.63% is ALL out-of-pocket, not a gap share),
    AU-welfare (no replacement rate/duration extracted; DSP and
      Age Pension stocks only),
    AU-super-accrual (no contribution/accrual rate extracted —
      the superannuation entitlement-vs-fund divergence series
      is therefore NOT started; the separate-stock post-pilot
      decision has NO evidence either way from this pilot),
    AU-award-floor (labour §6 G11: a separate flagged pull; a
      floor must NOT be inferred from the AWE mean wage),
    AU-connected-share (country-level ITU 2010 penetrations
      flagged missing, S24; the developed-nation average must
      NOT be substituted),
    telecom-rebase-formula (shared, unfilled),
    AU-GST-redistribution-form (formula not extracted).

Reference ratios (payer dominance, tax-leg dominance, bank
concentration) are OUTCOME CHECKS, never input targets: nothing
here seeds a bank count or forces a payer share.

SCOPE (spec §5)
---------------
No FX, customs/tariffs, sea/air freight, ports, cross-border
migration, diplomacy, smuggling, or conflict escalation. The
coastal flag is a profile attribute only. Wage clearing and
fertility are NOT in this chain (parallel branches); no
wage-differential claim is made.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from vespera.bail_prison import BailPrisonWorld
from vespera.ground_truth_pilot import (
    CoastalFlags,
    CountryProfile,
    CountyActivity,
    CountyAudit,
    Overlay2010,
    ShadowEntry,
    ShadowLedger,
    route_payer_bill,
    telecom_rebase,
)

# ---------------------------------------------------------------------------
# Role mapping and profile
# ---------------------------------------------------------------------------

ROLE_TOWNS: Dict[str, str] = {
    "capital": "Ironbridge",
    "coastal": "Lakeside",
    "agricultural": "Harrowfield",
}
TOWN_ROLES: Dict[str, str] = {slot: role for role, slot in ROLE_TOWNS.items()}
SLOT_TOWNS: Tuple[str, ...] = ("Ironbridge", "Lakeside", "Harrowfield")

AU_CALIB_REFS: Tuple[str, ...] = (
    "CALIB:AU-cohort-mix",
    "CALIB:AU-sector-shares",
    "CALIB:AU-resource-weights",
    "CALIB:AU-energy-mix",
    "CALIB:AU-deposit-cap",
    "CALIB:AU-cb-mandate",
    "CALIB:AU-tax-legs",
    "CALIB:AU-payer-shares",
    "CALIB:AU-gap-share",
    "CALIB:AU-welfare",
    "CALIB:AU-super-accrual",
    "CALIB:AU-school-funding",
    "CALIB:AU-award-floor",
    "CALIB:telecom-rebase-formula",
    "CALIB:AU-connected-share",
    "CALIB:AU-GST-redistribution-form",
)

AU_PROFILE = CountryProfile(
    country_code="AUS",
    county_shape="local_only",
    towns=("capital", "coastal", "agricultural"),
    coastal_town="coastal",
    calib_refs=AU_CALIB_REFS,
)

# ---------------------------------------------------------------------------
# Filled CALIB values (library-verified; provenance in the vault)
# ---------------------------------------------------------------------------

# AIHW Health Expenditure Australia 2015-16, Table 3.1 (funding split,
# 2010-11, current prices, A$m): Australian Government 56,676;
# state/territory + local 34,490; health insurance funds 9,841;
# individuals 23,199; other 7,406; total 131,612. Shares are the exact
# component/total fractions so they sum to 1.0; the routing below
# uses these funding shares as the payer shares at treatment, labelled
# as a funding-split proxy in the vault (the library's treatment-level
# split is not broken out separately).
_PAYER_COMPONENTS: Dict[str, int] = {
    "commonwealth": 56676,
    "states": 34490,
    "private_insurance": 9841,
    "individuals": 23199,
    "other": 7406,
}
_PAYER_TOTAL = 131612
AU_PAYER_SHARES: Dict[str, float] = {
    name: amount / _PAYER_TOTAL for name, amount in _PAYER_COMPONENTS.items()
}

# BREE / Australian Energy Statistics 2010-11 (financial year):
# oil 36.0%, coal 34.9%, natural gas 24.8%, renewables 4.3%.
AU_ENERGY_MIX: Dict[str, float] = {
    "oil": 0.360,
    "coal": 0.349,
    "natural_gas": 0.248,
    "renewables": 0.043,
}

# ABS 2011 Census QuickStats (2011 proxy, labelled as such) + ABS
# Demographic Statistics cat. 3101.0 (March/June 2010, preliminary):
# 0-14 = 19.3%, 65+ = 14.0%, median age 37, sex 49.4% / 50.6%,
# mean household size 2.63 (2011 proxy, secondary — verify).
AU_COHORT_MIX: Dict[str, float] = {
    "age_0_14": 0.193,
    "age_65_plus": 0.140,
    "median_age": 37.0,
    "male_share": 0.494,
    "female_share": 0.506,
    "mean_household_size": 2.63,
}

# ABS Schools Australia 2010 (cat. 4221.0) + ABS 2020 release 2010
# comparators (retrospective): affiliation shares government 65.6%,
# Catholic 20.3%, independent 14.0%; Year 12 retention 78.0%.
# Funding mix (government vs fee/private dollars) NOT extracted.
AU_SCHOOL_AFFILIATION: Dict[str, float] = {
    "government": 0.656,
    "catholic": 0.203,
    "independent": 0.140,
}

# RBA cash-rate path, 2010 (reference only, NOT a mandate target):
# 4.50% at June 2010, raised to 4.75% on 3 Nov 2010.
AU_CASH_RATE_PATH: Tuple[Tuple[str, float], ...] = (
    ("2010-06", 0.0450),
    ("2010-11-03", 0.0475),
)

# Commonwealth fiscal ratios, 2010-11 outcome (Treasury Final Budget
# Outcome, accrual, later vintage): revenue 21.8% of GDP, expenses
# 25.2%, fiscal balance -3.7%; transfers to states/territories/
# local 13.9% of expenses (2009-10 function split, nearest year).
AU_COMMONWEALTH_RATIOS: Dict[str, float] = {
    "revenue_gdp": 0.218,
    "expenses_gdp": 0.252,
    "fiscal_balance_gdp": -0.037,
    "transfers_to_states_share_of_expenses": 0.139,
}

UNFILLED_CALIB: Tuple[Tuple[str, str], ...] = (
    ("CALIB:AU-sector-shares",
     "Annual-average sector shares not extracted; NAICS-ANZSIC bridge "
     "G1 missing (library labour §6 G1/G4)."),
    ("CALIB:AU-deposit-cap",
     "No Australian deposit-guarantee cap figure extracted."),
    ("CALIB:AU-cb-mandate",
     "Cash-rate path known; RBA mandate target value not extracted."),
    ("CALIB:AU-gap-share",
     "Bulk-billing/gap split not broken out; individuals' 17.63% is "
     "ALL out-of-pocket, not a gap share."),
    ("CALIB:AU-welfare",
     "No replacement rate/duration extracted; DSP and Age Pension "
     "stocks only (DSP 792,581 at 30 June 2010; Age Pension 2.153m, "
     "78% of 65+)."),
    ("CALIB:AU-super-accrual",
     "No contribution/accrual rate extracted. Superannuation shadow "
     "NOT computed; divergence series NOT started."),
    ("CALIB:AU-award-floor",
     "Labour §6 G11: separate flagged pull. A floor must NOT be "
     "inferred from the AWE mean wage."),
    ("CALIB:AU-connected-share",
     "Country-level ITU 2010 penetrations flagged missing (S24); "
     "developed-nation average must NOT be substituted."),
    ("CALIB:telecom-rebase-formula",
     "Shared formula unfilled; telecom reported on the 1995 signal "
     "as the control series (NOT_REBASED_CALIB_UNFILLED)."),
    ("CALIB:AU-GST-redistribution-form",
     "GST redistribution formula not extracted."),
    ("CALIB:AU-tax-legs",
     "PARTIAL: tier structure + Commonwealth ratios filled; GST "
     "redistribution formula, state payroll/stamp shares, and local "
     "rates share NOT extracted — AU leg shares are therefore NOT "
     "computed, and the tax shadow reports backbone collection by "
     "tier instead."),
    ("CALIB:AU-school-funding",
     "PARTIAL: affiliation shares filled; funding mix (government "
     "vs fee/private dollars) NOT extracted."),
)


class GT_Australia_World:
    """Australia ground-truth standalone pilot (2010 era, shadow layer)."""

    def __init__(self, seed: int = 20261024, layer_enabled: bool = True):
        self.seed = seed
        self.day = 0
        self.layer_enabled = layer_enabled
        self.base = BailPrisonWorld(seed=seed)
        self.cw = self.base.cw
        # 2010 overlay via the merged hook field, BEFORE the first step.
        # Never set academia_stage directly (see module docstring).
        self.cw.academia_start_stage = 4
        self.profile = AU_PROFILE
        self.overlay = Overlay2010()
        self.ledger = ShadowLedger()
        self.audit = CountyAudit(self.profile)
        self.coastal = CoastalFlags()
        for slot in SLOT_TOWNS:
            self.coastal.set_coastal(slot, slot == ROLE_TOWNS["coastal"])
        # Previous-day cumulative counters (pilot-layer state only).
        # Government prev values are seeded from day-0 state at
        # construction, so day-1 deltas are true daily deltas.
        self._prev_hosp_fees: Dict[str, float] = {}
        self._prev_gov_revenue: Dict[str, float] = {}
        self._prev_gov_spending: Dict[str, float] = {}
        self._prev_school_alloc: Dict[Tuple[str, str], float] = {}
        self._county_rev_day: float = 0.0
        _gov0 = self._find("GovernmentsWorld")
        if _gov0 is not None:
            for entity_id, government in _gov0.governments.items():
                self._prev_gov_revenue[entity_id] = government.revenue_total
                self._prev_gov_spending[entity_id] = government.spending_total
        # Counters (pilot layer only).
        self.payer_billed_total = 0.0
        self.payer_amounts: Dict[str, float] = {}
        self.payer_admissions = 0.0  # bill / $10 fee per admission
        self.county_police_divergences = 0
        self.county_roads_permitted_days = 0
        self.tax_tier_totals: Dict[str, float] = {}
        self.telecom_nodes_day: Dict[int, int] = {}
        self.telecom_signals_delivered_day: Dict[int, int] = {}
        self.telecom_baseline_signal_day: Dict[int, float] = {}
        self.telecom_rebase_status = "NOT_REBASED_CALIB_UNFILLED"

    # -- helpers ------------------------------------------------------

    def _find(self, type_name: str):
        return self.base._find_obj(type_name)

    def _walk_find(self, type_name: str):
        """Find an object by type name anywhere in the base graph
        (for layers BailPrisonWorld._find_obj does not name, e.g.
        CommunicationLayer). Read-only walk; no backbone mutation
        beyond the engine's own lookup cache behaviour."""
        seen = set()
        stack = [self.base]
        while stack:
            obj = stack.pop()
            if obj is None or id(obj) in seen:
                continue
            seen.add(id(obj))
            if type(obj).__name__ == type_name:
                return obj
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
        return None

    # -- step ----------------------------------------------------------

    def step(self) -> None:
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        if self.layer_enabled:
            self._step_layer()

    def run(self, days: int) -> "GT_Australia_World":
        for _ in range(days):
            self.step()
        return self

    def _step_layer(self) -> None:
        day = self.day
        self._county_rev_day = 0.0
        # 1. Healthcare payer routing (shadow). Bill basis: the
        # engine's hospital fees for the day — fees_total delta per
        # town (fees accumulate admitted x $10.00, health.py).
        health = self._find("HealthWorld")
        if health is not None:
            for town, hosp in health.hospitals.items():
                prev = self._prev_hosp_fees.get(town, 0.0)
                bill = hosp.fees_total - prev
                self._prev_hosp_fees[town] = hosp.fees_total
                if bill > 0.0:
                    amounts, _gap = route_payer_bill(bill, AU_PAYER_SHARES)
                    self.ledger.add(ShadowEntry(
                        kind="payer", town=town, day=day, amounts=amounts,
                        billed_total=bill,
                        basis="hospital fees_total delta (admitted x $10)"))
                    self.payer_billed_total += bill
                    self.payer_admissions += bill / 10.0
                    for name, amount in amounts.items():
                        self.payer_amounts[name] = (
                            self.payer_amounts.get(name, 0.0) + amount)
        # 2. County-function audit (shadow finding, not a validation
        # gap). Backbone county governments carry road_policy and
        # sheriff_policy. Roads is live in the local_only profile;
        # police (sheriff) is DISABLED — every day a county
        # government holding sheriff_policy moves revenue, that
        # day's county revenue delta is recorded as a police
        # divergence (the flow through a non-conforming county
        # government, not a fabricated function split).
        gov = self._find("GovernmentsWorld")
        if gov is not None:
            for entity_id, government in gov.governments.items():
                if government.level != "county":
                    continue
                prev_rev = self._prev_gov_revenue.get(entity_id, 0.0)
                rev_delta = government.revenue_total - prev_rev
                self._prev_gov_revenue[entity_id] = government.revenue_total
                self._county_rev_day += rev_delta
                prev_sp = self._prev_gov_spending.get(entity_id, 0.0)
                self._prev_gov_spending[entity_id] = government.spending_total
                town = government.towns[0] if government.towns else ""
                policies = getattr(government, "policies", {}) or {}
                if "road_policy" in policies:
                    self.county_roads_permitted_days += 1
                if "sheriff_policy" in policies and rev_delta > 0.0:
                    self.audit.record(CountyActivity(
                        day=day, town=town, function="police",
                        value=rev_delta,
                        note="backbone county government holds "
                             "sheriff_policy; AU profile disables "
                             "police at the county layer"))
                    self.county_police_divergences += 1
        # 3. Tax shadow: backbone collection by tier (shadow table).
        # AU leg shares are NOT computed (CALIB:AU-tax-legs partial,
        # GST formula unfilled) — this table reports what the
        # backbone actually collected, by tier, labelled as such.
        # Tier revenue deltas come from the same government read as
        # the audit above, so no second backbone scan is needed.
        if gov is not None:
            tier_day: Dict[str, float] = {}
            for entity_id, government in gov.governments.items():
                # Counties already advanced their prev in step 2;
                # their day total is _county_rev_day below. For
                # other tiers compute the delta now (prev was
                # seeded at construction, so day-1 deltas are true).
                if government.level != "county":
                    prev = self._prev_gov_revenue.get(entity_id, 0.0)
                    delta = government.revenue_total - prev
                    self._prev_gov_revenue[entity_id] = government.revenue_total
                    if delta != 0.0:
                        tier_day[government.level] = (
                            tier_day.get(government.level, 0.0) + delta)
            if self._county_rev_day != 0.0:
                tier_day["county"] = self._county_rev_day
            if tier_day:
                total = math.fsum(tier_day.values())
                self.ledger.add(ShadowEntry(
                    kind="tax", town="all", day=day, amounts=dict(tier_day),
                    billed_total=total,
                    basis="backbone government revenue deltas by tier "
                          "(shadow table — NOT AU leg shares; AU legs "
                          "partial, GST formula unfilled; computed off "
                          "pre-N1 revenue)"))
                for tier, amount in tier_day.items():
                    self.tax_tier_totals[tier] = (
                        self.tax_tier_totals.get(tier, 0.0) + amount)
        # 4. Education allocations (shadow reading, not a ledger
        # entry): cumulative allocations per town for the vault's
        # per-pupil table. Property roll is ABSENT in the engine,
        # so no property-allocation correlation is computed.
        edu = self._find("EducationWorld")
        if edu is not None:
            for (town, _band), school in edu.schools.items():
                key = (town, school.school_id)
                self._prev_school_alloc[key] = school.allocations_total
        # 5. Telecom (shadow reading): node count + signals delivered
        # + the 1995 control signal per town. Re-base NOT applied
        # (CALIB:telecom-rebase-formula unfilled).
        comm = self._walk_find("CommunicationLayer")
        if comm is not None:
            self.telecom_nodes_day[day] = len(getattr(comm, "nodes", []))
            delivered = getattr(comm, "signals_delivered", [])
            self.telecom_signals_delivered_day[day] = len(delivered)
        # 1995 control signal per town (spec §3): population x 0.01
        # + enterprises x 2.0. Re-base NOT applied: with no
        # CALIB:telecom-rebase-formula function, telecom_rebase()
        # returns the baseline unchanged with status
        # NOT_REBASED_CALIB_UNFILLED — never an invented formula.
        ops_by_town: Dict[str, int] = {}
        for op in self.cw.operations.values():
            town = getattr(op, "town", "")
            if town:
                ops_by_town[town] = ops_by_town.get(town, 0) + 1
        baseline_total = 0.0
        for town in SLOT_TOWNS:
            ledger = self.cw.ledgers.get(town)
            pop = getattr(ledger, "population", 0.0) if ledger else 0.0
            baseline_total += pop * 0.01 + ops_by_town.get(town, 0) * 2.0
        _rebased, status = telecom_rebase(baseline_total)
        self.telecom_baseline_signal_day[day] = baseline_total
        self.telecom_rebase_status = status

    # -- reporting ------------------------------------------------------

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        t["gt_au_layer_enabled"] = 1.0 if self.layer_enabled else 0.0
        t["gt_au_academia_stage"] = float(self.cw.academia_stage)
        t["gt_au_academia_students"] = float(self.cw.academia_students)
        t["gt_au_academia_faculty"] = float(self.cw.academia_faculty)
        t["gt_au_payer_billed_total"] = self.payer_billed_total
        t["gt_au_payer_admissions"] = self.payer_admissions
        for name, amount in self.payer_amounts.items():
            t[f"gt_au_payer_{name}"] = amount
        t["gt_au_shadow_entries"] = float(len(self.ledger.entries))
        t["gt_au_shadow_balance_gaps"] = float(len(self.ledger.balance_gaps()))
        div_count, div_total, _by_fn = self.audit.summary()
        t["gt_au_county_police_divergences"] = float(div_count)
        t["gt_au_county_police_divergence_value"] = div_total
        t["gt_au_county_roads_permitted_days"] = float(
            self.county_roads_permitted_days)
        for tier, amount in self.tax_tier_totals.items():
            t[f"gt_au_tax_tier_{tier}"] = amount
        t["gt_au_telecom_nodes"] = float(
            self.telecom_nodes_day.get(self.day, 0))
        t["gt_au_telecom_signals_delivered"] = float(
            self.telecom_signals_delivered_day.get(self.day, 0))
        return t

    def validate(self):
        passed, checks, gaps = self.base.validate()
        shadow_gaps = self.ledger.balance_gaps()
        if shadow_gaps:
            gaps = list(gaps) + [
                f"gt_au shadow balance gap entry {i} ({kind}): {gap:.2f}"
                for i, kind, gap in shadow_gaps]
        else:
            checks = list(checks) + [
                f"gt_au shadow ledgers balance: {len(self.ledger.entries)} "
                f"billed entries, 0 gaps (shadow — never summed with "
                f"backbone totals)"]
        # Failure-signature checks are §6.4 findings, NOT validation
        # gaps: they are reported here as checks, never as gaps.
        if self.payer_billed_total > 0.0:
            private_share = self.payer_amounts.get("private_insurance", 0.0) \
                / self.payer_billed_total
            public_share = (self.payer_amounts.get("commonwealth", 0.0)
                            + self.payer_amounts.get("states", 0.0)) \
                / self.payer_billed_total
            checks = list(checks) + [
                f"gt_au payer routing: public {public_share:.4f}, "
                f"private insurance {private_share:.4f} of billed "
                f"${self.payer_billed_total:.2f} — private cover does "
                f"not gate core access (full bill routed every day)"]
        div_count, _total, _by_fn = self.audit.summary()
        checks = list(checks) + [
            f"gt_au county audit: {div_count} police divergences "
            f"(§6.4 finding, not a validation gap)"]
        return len(gaps) == 0, checks, gaps

    def county_audit_render(self) -> str:
        return self.audit.render()

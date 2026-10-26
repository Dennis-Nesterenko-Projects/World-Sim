"""USA ground-truth standalone pilot (spec: vespera-ground-truth-pilot-specs.md).

Wraps BailPrisonWorld with the USA profile + 2010 overlay. NEW FILE ONLY:
it never edits an existing module, never touches another pilot, and
never writes a backbone ledger, treasury, or company cash.

SHADOW DISCIPLINE (spec section 1.2)
-------------------------------------
Healthcare payer routing, federal receipt-source tax legs, and the
federal-grant transfer are SHADOW computations on backbone-measured
quantities, labelled "shadow" in every vault table, and never summed
with backbone totals. The pilot layer adds figures; it never moves
backbone figures — except through the one approved backbone-adjacent
mechanism, the academia-start hook (below), which is part of the 2010
overlay itself and is disabled with the layer for the layer-off gate.

2010 OVERLAY (spec section 3)
------------------------------
1995 engine + 2010 overlay. The overlay's one backbone state change is
academia start stage 4, applied through the approved hook: the wrapper
sets ``base.cw.academia_start_stage = 4`` BEFORE the first base step.
That is the hook's own field, and ``_apply_academia_start`` then
initialises students/faculty/town/university exactly as site completion
does. A bare setattr to ``academia_stage`` is NEVER used (it leaves
students/faculty/town/university at defaults — pinned in
tests/test_gt_academia_hook.py). With the layer disabled
(``enabled=False``), the hook field stays 0 and the world is the plain
bail baseline, which is what gate 4 (layer-off control exact) compares.

TOWNS AND NAMES (spec section 2.1)
-----------------------------------
The engine's three towns are used with ROLE LABELS ONLY (named vs
composite is still open, so no real place name is fixed here):
Ironbridge = capital / administrative town (12,000),
Lakeside = coastal town (9,000) — the coastal flag is a profile
attribute only, no port forms, row 9.5 ABSENT,
Harrowfield = agricultural / service town (6,000).
Settlements formed in-run keep their engine names and are reported as
settlements, not as pilot towns.

CALIB (spec section 8)
----------------------
Every filled value below comes from vespera-ground-truth-sources.md,
with library section, source, publisher, URL, and vintage recorded in
CALIB_PROVENANCE and in the vault. Nothing is filled from memory or
from a search snippet. Reference ratios (payer dominance, tax-leg
dominance, bank concentration) are OUTCOME CHECKS, never input
targets: no bank count is seeded, no payer share is forced on the
engine — payer shares only route the shadow ledger off the engine's
own hospital-fee basis, and the engine's treatment counts are never
changed by them. Placeholders the library cannot fill are listed in
UNFILLED_CALIB with the exact pull that would fill them; the pilot
reports those mechanisms as absent or partial instead of inventing
them.

WAGE AND FERTILITY (spec section 1.3)
--------------------------------------
WageClearingWorld and FertilityWorld are parallel branches wrapping
BailPrisonWorld and are NOT in this chain. Company/service layers
still read flat $2.00/day and fertility is base-rate only. No
wage-differential claim is made anywhere in this pilot's vault.

SCOPE (spec section 5)
----------------------
NO FX, customs/tariffs, sea/air freight, ports, cross-border
migration, diplomacy, smuggling, or conflict in this pilot. No
"simulated tariff" or "simulated port" exists in this module.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from vespera.bail_prison import BailPrisonWorld
from vespera.ground_truth_pilot import (
    CoastalFlags,
    CountyActivity,
    CountyAudit,
    CountryProfile,
    Overlay2010,
    ShadowEntry,
    ShadowLedger,
    compute_tax_leg_amounts,
    compute_transfer,
    route_payer_bill,
    validate_shares,
)

# ---------------------------------------------------------------------------
# CALIB — USA placeholders filled from the library only (spec section 8)
# ---------------------------------------------------------------------------

# Library: health/education/welfare section 1, source 3 (MEPS).
# Four listed payers sum to 90.4%; the library itself states the
# remainder is "~9.6% other payers", so the fifth share is the
# library's own residual, labelled as such — not a forced 100%.
PAYER_SHARES: Dict[str, float] = {
    "private_insurance": 0.401,
    "medicare": 0.257,
    "out_of_pocket_household": 0.142,
    "medicaid_chip": 0.104,
    "other_payers_residual": 0.096,
}
validate_shares(PAYER_SHARES)

# Library: money/banking section, source 6 (OMB Historical Tables via
# ERP). FY2010 federal receipts by source, $m: individual income tax
# 898,549; corporation income tax 191,437; social insurance/retirement
# 864,814; total receipts 2,162,724. Shares below are derived
# arithmetic (amount / total) from those published amounts; the
# residual "other receipts" is total minus the three listed sources.
# This is a FEDERAL receipt-source mix, federal-only — it is NOT a
# tier-leg split (state/local shares are unfilled, see UNFILLED_CALIB).
_FED_RECEIPTS: Dict[str, float] = {
    "individual_income_tax": 898549.0,
    "corporation_income_tax": 191437.0,
    "social_insurance_retirement": 864814.0,
}
_FED_RECEIPTS_TOTAL = 2162724.0
FEDERAL_RECEIPT_MIX: Dict[str, float] = {
    name: amount / _FED_RECEIPTS_TOTAL
    for name, amount in _FED_RECEIPTS.items()
}
FEDERAL_RECEIPT_MIX["other_receipts_residual"] = (
    _FED_RECEIPTS_TOTAL - sum(_FED_RECEIPTS.values())
) / _FED_RECEIPTS_TOTAL
validate_shares(FEDERAL_RECEIPT_MIX)

# Library: money/banking section, source 9. Federal grants to
# state/local governments $404.3bn in 2010 (labelled "est." in the
# 2011 Statistical Abstract). The transfer share is derived
# arithmetic: 404,300 / 2,162,724 = 0.1869 of federal receipts.
# It is a shape computation off pre-N1 revenue, never a tier revenue
# figure, and the grants figure's estimate status is carried with it.
GRANT_SHARE_OF_FEDERAL_RECEIPTS = 404300.0 / _FED_RECEIPTS_TOTAL

# Library: energy section, source 3 (EIA SEDS/MER Table 1.2).
# Primary-energy production shares, 2010; sum 100.0 in the table.
ENERGY_MIX: Dict[str, float] = {
    "coal": 0.3038,
    "natural_gas_dry": 0.3006,
    "crude_oil": 0.1601,
    "nuclear": 0.1163,
    "biomass": 0.0628,
    "natural_gas_plant_liquids": 0.0373,
    "hydroelectric": 0.0122,
    "wind": 0.0045,
    "geothermal": 0.0015,
    "solar": 0.0009,
}

DEPOSIT_INSURANCE_CAP = 250000.0  # library: money/banking source 5.

# Provenance for every filled value: (library section, source,
# publisher, URL, vintage). The vault reproduces this table verbatim.
CALIB_PROVENANCE: Dict[str, Tuple[str, str, str, str, str]] = {
    "CALIB:US-payer-shares": (
        "health/education/welfare, section 1 source 3",
        "AHRQ MEPS Statistical Brief #396, National Health Care Expenses "
        "in the U.S. Civilian Noninstitutionalized Population, 2010",
        "Agency for Healthcare Research and Quality (MEPS)",
        "https://meps.ahrq.gov:443/data_files/publications/st396/draft/stat396.shtml",
        "2010 reference year; MEPS universe (civilian noninstitutionalized), "
        "NOT the NHE universe",
    ),
    "CALIB:US-cost-sharing": (
        "health/education/welfare, section 1 sources 3-5",
        "MEPS Brief #396 (out-of-pocket 14.2% of expenses); Census CPS "
        "Income, Poverty, and Health Insurance Coverage 2010 (uninsured "
        "16.3%, employer-based coverage 55.3% — coverage rates, NOT "
        "payment shares, overlapping and never added)",
        "AHRQ (MEPS); U.S. Census Bureau (CPS); HHS ASPE (cross-check)",
        "https://meps.ahrq.gov:443/data_files/publications/st396/draft/stat396.shtml ; "
        "https://www.census.gov/newsroom/releases/archives/income_wealth/cb11-157.html ; "
        "https://aspe.hhs.gov/reports/overview-uninsured-united-states-summary-2012-current-population-survey-report-0",
        "Calendar year 2010 (CPS March 2011 collection)",
    ),
    "CALIB:US-cohort-mix (PARTIAL)": (
        "census/demographics, section 1 sources S1-S4",
        "2010 Census apportionment release; 2010 Census Demographic "
        "Profile; Households and Families 2010 (C2010BR-14); 2010 Census "
        "urban areas release",
        "U.S. Census Bureau",
        "https://www.census.gov/newsroom/releases/archives/2010_census/cb10-cn93.html ; "
        "https://www.census.gov/newsroom/releases/archives/2010_census/cb11-cn144.html ; "
        "https://www.census.gov/library/publications/2012/dec/c2010br-14.html ; "
        "https://www.census.gov/newsroom/releases/archives/2010_census/cb12-50.html",
        "1 April 2010 census count",
    ),
    "CALIB:US-sector-shares (REFERENCE ONLY)": (
        "materials/industry, section 2 source 1",
        "GDP by Industry — value added by industry (BEA via Economic "
        "Report of the President Table B-8 vintage)",
        "U.S. Bureau of Economic Analysis",
        "https://www.govinfo.gov/content/pkg/ERP-2019/pdf/ERP-2019-table8.pdf",
        "2010, current dollars (ERP 2019 vintage; STAN 2018 gives "
        "$1,808bn manufacturing as a revision check — not averaged)",
    ),
    "CALIB:US-resource-weights (REFERENCE ONLY)": (
        "resources/energy, full source table sources 1-5",
        "USGS Mineral Commodity Summaries 2011; USGS MCS 2014 (revised "
        "iron ore); EIA Annual Coal Report 2010; EIA proved reserves 2010",
        "U.S. Geological Survey; U.S. Energy Information Administration",
        "https://pubs.usgs.gov/publication/mineral2011 ; "
        "https://www.eia.gov/coal/review ; "
        "https://www.Eia.Gov/Todayinenergy/detail.php?id=7370",
        "2010 (MCS 2011 column estimated 'e'; coal preliminary; "
        "reserves released 1 Aug 2012)",
    ),
    "CALIB:US-energy-mix": (
        "resources/energy, cross-country figures + full source table source 3",
        "EIA Total Energy / Monthly Energy Review / SEDS Table CT1",
        "U.S. Energy Information Administration",
        "https://www.eia.gov/state/seds/sep_use/total/pdf/use_us.pdf",
        "2010 production shares (current SEDS/MER vintage revises "
        "history; quadrillion-Btu unit to be confirmed in EIA Table 1.2 "
        "before hard-coding elsewhere — recorded here as the library "
        "states it)",
    ),
    "CALIB:US-deposit-cap": (
        "money/banking, source table source 5",
        "CRS In Focus summarising FDIC data (bank failures / problem "
        "banks / Deposit Insurance Fund)",
        "Congressional Research Service (FDIC data as summarised)",
        "https://www.congress.gov/crs-product/IF10055",
        "End-2010; Dodd-Frank (2010) raised the cap $100,000 -> $250,000",
    ),
    "CALIB:US-tax-legs (PARTIAL: federal leg only)": (
        "money/banking, source table source 6 (+ source 9 for grants)",
        "Historical Tables / Economic Report of the President tables "
        "(federal receipts by source); Statistical Abstract 2011 "
        "(federal grants to state/local)",
        "U.S. Office of Management and Budget (via FRASER/GPO); "
        "U.S. Census Bureau (Statistical Abstract); BEA via FRED",
        "http://fraser.stlouisfed.org/docs/publications/ERP/pages/8450_2010-2014.pdf ; "
        "https://www2.census.gov/prod2/2011pubs/11statab/fedgov.pdf",
        "FY2010 actual (federal FY = Oct 2009-Sep 2010, NOT calendar "
        "2010); grants 2010 figure labelled 'est.'",
    ),
    "CALIB:US-welfare (PARTIAL: caseloads + benefit levels only)": (
        "health/education/welfare, section 3 sources 30-32",
        "HHS ACF TANF Caseload Factsheet (Sept 2011); HHS ASPE Welfare "
        "Indicators Fourteenth Report; SSA SSI Annual Statistical "
        "Report 2010 + SSI Monthly Statistics 2010",
        "HHS Administration for Children and Families; HHS ASPE; "
        "Social Security Administration",
        "https://peerta.acf.hhs.gov/sites/default/files/uploaded_files/UnitedStates%209-2-11.pdf ; "
        "https://aspe.hhs.gov/reports/welfare-indicators-risk-factors-fourteenth-report-congress-0 ; "
        "http://socialsecurity.gov/policy/docs/statcomps/ssi_asr/2010/ssi_asr10.pdf",
        "December 2010 stocks (TANF/SNAP/SSI); TANF median grant "
        "family of three $431/month 2010; SSI average ~$501/month",
    ),
    "CALIB:US-school-funding (PARTIAL)": (
        "health/education/welfare, section 2 sources 21-22",
        "NCES Digest Table 236.80/236.15 (per-pupil expenditures); "
        "NCES Revenues and Expenditures for Public School Districts, "
        "SY 2009-10 (findings)",
        "National Center for Education Statistics",
        "https://nces.ed.gov/programs/digest/d13/tables/dt13_236.80.asp ; "
        "https://nces.ed.gov/pubs2013/201301307/findings.asp",
        "School year 2009-10 / FY2010 (NOT calendar 2010); federal "
        "revenue $75.3bn includes ARRA spike — not a permanent share",
    ),
    "CALIB:US-grant-form (PARTIAL: flow + derived share only)": (
        "money/banking, source table source 9",
        "Statistical Abstract of the United States 2011 (federal "
        "government section) + BEA government consumption via FRED",
        "U.S. Census Bureau (Statistical Abstract); BEA via FRED",
        "https://www2.census.gov/prod2/2011pubs/11statab/fedgov.pdf ; "
        "https://fred.stlouisfed.org/data/A991RC1Q027SBEA",
        "2010 grants figure labelled 'est.'; match rate NOT in the "
        "library — unfilled (see UNFILLED_CALIB)",
    ),
}

# Placeholders the library cannot fill (task rule: leave unfilled and
# list as blocking, never fill from memory or a search snippet).
# Each entry: (placeholder, why unfilled, exact pull that fills it).
UNFILLED_CALIB: Dict[str, Tuple[str, str]] = {
    "CALIB:US-cohort-mix (age-band shares, births/deaths/migration "
    "split, household-type shares)": (
        "Library census section flags all three missing: national ACS "
        "2010 1-year age/household shares not verified (only a metro "
        "mirror copy returned); 2010 national births/deaths/net-migration "
        "split not quoted from an official PEP table; DP-1 race/Hispanic "
        "counts not verified from an official snippet; household-type "
        "mix not quoted nationally.",
        "Pull Census DP-1, national ACS S0201/DP02/DP05, and PEP "
        "components tables directly from census.gov.",
    ),
    "CALIB:US-tax-legs (state/local/property tier shares, assessed roll)": (
        "Library money section gap 3: Census state/local finances "
        "detail not extracted (only NIPA consumption + federal grants); "
        "no assessed property roll is in the library or the engine.",
        "Pull Census Bureau Annual Survey of State & Local Government "
        "Finances for 2010 by tier, and a property-roll source, before "
        "any tier-leg share is computed.",
    ),
    "CALIB:US-welfare (Social Security / UI replacement rates, UI duration)": (
        "Library welfare section gives caseload stocks and benefit "
        "levels (TANF/SNAP/SSI) but no earnings-linked replacement rate "
        "or UI duration for Social Security / state UI.",
        "Pull SSA OASDI average-benefit / replacement-rate tables and "
        "ETA UI average weekly benefit + duration tables.",
    ),
    "CALIB:US-school-funding (revenue shares by level)": (
        "NCES findings state revenue shares by level exist but the "
        "library excerpt quotes only the federal $ amount ($75.3bn), "
        "not the federal/state/local percentages.",
        "Pull the NCES district-finance findings table's revenue-share "
        "columns for FY2010 directly.",
    ),
    "CALIB:US-cb-mandate (numeric mandate target)": (
        "Library money section gives the policy-rate path (target "
        "range 0-0.25% flat through 2010, midpoint 0.125%) but no "
        "mandate-target figure is quoted from a Fed source in the "
        "library.",
        "Pull the Federal Reserve mandate statement / Monetary Policy "
        "Report target discussion for 2010; do not assert a 2% target "
        "for 2010 from memory (formal adoption was later).",
    ),
    "CALIB:US-connected-share": (
        "Library transport/infrastructure section explicitly flags "
        "country-level 2010 telecom values NOT directly retrieved: "
        "only world and developed-nation aggregates were returned.",
        "Pull ITU World Telecommunication/ICT Indicators country "
        "tables or World Bank WDI IT.CEL.SETS.P2 / IT.NET.USER.P2 "
        "(ITU-sourced) for the USA.",
    ),
    "CALIB:telecom-rebase-formula": (
        "No re-basing formula is in the library; the 1995 signal "
        "(population x 0.01 + enterprises x 2.0) is the only formula "
        "the engine supplies.",
        "Derive the formula from the filled country connected shares "
        "once CALIB:US/CA/AU-connected-share are filled; until then "
        "telecom stays NOT_REBASED (Phase 0 telecom_rebase status).",
    ),
    "CALIB:US-grant-form (match rate / conditions)": (
        "Library gives the grants flow ($404.3bn, est.) but no match "
        "rate or condition structure.",
        "Pull OMB/Census grant-program tables giving match rates and "
        "conditions by program for FY2010.",
    ),
}

# Role mapping: engine town name -> pilot role label. No real names.
TOWN_ROLES: Dict[str, str] = {
    "Ironbridge": "capital",
    "Lakeside": "coastal",
    "Harrowfield": "agricultural",
}

USA_PROFILE = CountryProfile(
    country_code="USA",
    county_shape="strong",
    towns=("capital", "coastal", "agricultural"),
    coastal_town="coastal",
    calib_refs=(
        "CALIB:US-cohort-mix",
        "CALIB:US-sector-shares",
        "CALIB:US-resource-weights",
        "CALIB:US-energy-mix",
        "CALIB:US-deposit-cap",
        "CALIB:US-tax-legs",
        "CALIB:US-payer-shares",
        "CALIB:US-cost-sharing",
        "CALIB:US-welfare",
        "CALIB:US-school-funding",
        "CALIB:US-grant-form",
    ),
)


@dataclass
class GTUSADay:
    day: int
    payer_billed: float = 0.0
    payer_by_payer: Dict[str, float] = field(default_factory=dict)
    hospitalisations_delta: float = 0.0
    tax_shadow_total: float = 0.0
    transfer_shadow: float = 0.0
    county_revenue_delta: float = 0.0
    banks_operating: int = 0
    bank_deposits: float = 0.0
    bank_loans: float = 0.0
    telecom_nodes_operating: int = 0
    pension_paid_cum: float = 0.0
    unemployment_paid_cum: float = 0.0


class GT_USA_World:
    """BailPrisonWorld + USA profile + 2010 overlay (shadow layer only,
    plus the approved academia-start hook when enabled)."""

    def __init__(self, seed: int = 20261024, enabled: bool = True):
        self.seed = seed
        self.enabled = enabled
        self.base = BailPrisonWorld(seed=seed)
        self.cw = self.base.cw
        self.day = 0
        if enabled:
            # Approved hook field, set before the first base step.
            # NOT a bare setattr to academia_stage.
            self.cw.academia_start_stage = 4
        self.profile = USA_PROFILE
        self.overlay = Overlay2010()
        self.ledger = ShadowLedger()
        self.audit = CountyAudit(self.profile)
        self.coastal = CoastalFlags()
        self.coastal.set_coastal("Ironbridge", False)
        self.coastal.set_coastal("Lakeside", True)
        self.coastal.set_coastal("Harrowfield", False)
        self.history: List[GTUSADay] = []
        self._prev_fees: Dict[str, float] = {}
        self._prev_hosp: float = 0.0
        self._prev_gov_rev: Dict[str, float] = {}
        self._prev_pension_paid: float = 0.0
        self._prev_unemp_paid: float = 0.0
        # Day-1 drawn resource mix, recorded before any step.
        self.resource_mix_day1: Dict[str, Dict[str, float]] = {
            name: dict(town.resources)
            for name, town in self.cw.towns.items()
        }

    # -- engine passthroughs (read-only; the layer never writes them) --
    @property
    def events(self):
        return self.base.events

    def step(self) -> None:
        # Snapshot government revenue BEFORE the base step so the
        # tax shadow can use this day's true revenue delta (the
        # layer runs after the base step, when the previous values
        # are already advanced).
        gw_before = None
        rev_before: Dict[str, float] = {}
        if self.enabled:
            try:
                gw_before = self.base._find_obj("GovernmentsWorld")
            except Exception:
                gw_before = None
            if gw_before is not None:
                rev_before = {gid: float(g.revenue_total)
                              for gid, g in gw_before.governments.items()}
        self.day = self.base.day + 1
        self.base.step()
        self.day = self.base.day
        if self.enabled:
            gov_delta = 0.0
            if gw_before is not None:
                gov_delta = math.fsum(
                    float(g.revenue_total) - rev_before.get(gid, 0.0)
                    for gid, g in gw_before.governments.items())
            self._step_layer(gov_delta)

    def run(self, days: int) -> "GT_USA_World":
        for _ in range(days):
            self.step()
        return self

    # -- pilot layer -----------------------------------------------------
    def _find(self, type_name: str):
        try:
            return self.base._find_obj(type_name)
        except Exception:
            return None

    def _step_layer(self, gov_rev_delta_today: float = 0.0) -> None:
        day = self.day
        rec = GTUSADay(day=day)

        # Healthcare payer routing (shadow): bill basis = engine
        # hospital fees delta for the day ($10 per admission, health.py).
        hw = self._find("HealthWorld")
        if hw is not None:
            hosp_cum = math.fsum(
                o.hospitalisations_cum for o in hw.outbreaks.values()
            )
            rec.hospitalisations_delta = hosp_cum - self._prev_hosp
            self._prev_hosp = hosp_cum
            for town, hosp in hw.hospitals.items():
                prev = self._prev_fees.get(town, 0.0)
                bill = float(hosp.fees_total) - prev
                self._prev_fees[town] = float(hosp.fees_total)
                if bill > 0.0:
                    amounts, _gap = route_payer_bill(bill, PAYER_SHARES)
                    self.ledger.add(ShadowEntry(
                        kind="payer", town=town, day=day,
                        amounts=dict(amounts), billed_total=bill,
                        basis="engine hospital fees delta (shadow — "
                              "never summed with backbone totals)",
                    ))
                    rec.payer_billed += bill
                    for k, v in amounts.items():
                        rec.payer_by_payer[k] = (
                            rec.payer_by_payer.get(k, 0.0) + v)

        # County-function audit (shadow): county treasury revenue
        # delta for the day, recorded as property_tax activity. The
        # USA strong-county profile treats it as live, so divergences
        # must be 0; the engine's county revenue is the 2/11 tax
        # split, NOT a separately levied assessed property tax — the
        # assessed roll itself is ABSENT (see UNFILLED_CALIB) and
        # this audit is a shape check, not proof of a roll.
        gw = self._find("GovernmentsWorld")
        if gw is not None:
            for gid, gov in gw.governments.items():
                prev = self._prev_gov_rev.get(gid, 0.0)
                delta = float(gov.revenue_total) - prev
                self._prev_gov_rev[gid] = float(gov.revenue_total)
                if gov.level == "county" and delta != 0.0:
                    town = gov.towns[0] if gov.towns else ""
                    self.audit.record(CountyActivity(
                        day=day, town=town, function="property_tax",
                        value=delta,
                        note="county treasury revenue delta; engine "
                             "2/11 split, not an assessed roll",
                    ))
                    rec.county_revenue_delta += delta
                if gov.level == "country" and delta > 0.0:
                    # Federal-grant transfer shadow: derived share of
                    # federal (country) receipts, computed off pre-N1
                    # revenue. Shape only — absolute totals carry no
                    # federalism conclusion until N1 lands.
                    amount = compute_transfer(delta, GRANT_SHARE_OF_FEDERAL_RECEIPTS)
                    self.ledger.add(ShadowEntry(
                        kind="transfer", town="national", day=day,
                        amounts={"federal_grants_to_state_local": amount},
                        billed_total=None,
                        basis="derived share 404300/2162724 of country "
                              "revenue delta; grants figure 'est.'; "
                              "computed off pre-N1 revenue (shadow)",
                    ))
                    rec.transfer_shadow += amount

        # Tax shadow: backbone tax basis = total government revenue
        # delta for the day (passed in from the pre-step snapshot),
        # routed by the FEDERAL receipt-source mix only. Tier legs
        # are NOT computed (state/local shares unfilled) and this
        # entry must never be read as a tier split.
        if gov_rev_delta_today > 0.0:
            amounts, _gap = compute_tax_leg_amounts(
                gov_rev_delta_today, FEDERAL_RECEIPT_MIX)
            self.ledger.add(ShadowEntry(
                kind="tax", town="national", day=day,
                amounts=dict(amounts), billed_total=gov_rev_delta_today,
                basis="FEDERAL receipt-source mix only "
                      "(federal-only, NOT tier legs); computed "
                      "off pre-N1 revenue (shadow)",
            ))
            rec.tax_shadow_total = gov_rev_delta_today

        # Banking snapshot (reported, never gated): operating banks
        # from the central-bank layer, read-only.
        cb = self._find("CentralBankWorld")
        if cb is not None:
            try:
                banks = cb._operating_banks()
            except Exception:
                banks = []
            rec.banks_operating = len(banks)
            rec.bank_deposits = math.fsum(
                float(b.deposits) for b in banks)
            rec.bank_loans = math.fsum(
                float(b.loans_outstanding) for b in banks)

        # Telecom (reported; NOT re-based — CALIB:telecom-rebase-formula
        # unfilled, so the 1995 signal is the control series).
        cm = self._find("CommunicationLayer")
        if cm is not None:
            rec.telecom_nodes_operating = len(cm.operating_nodes())

        # Safety-net flat amounts actually paid (reported; the
        # earnings-linked entitlement shadow is NOT computed — its
        # replacement rate is unfilled, see UNFILLED_CALIB).
        sn = self._find("SafetyNetWorld")
        if sn is not None:
            rec.pension_paid_cum = float(sn.pension_fund.payments_total)
            rec.unemployment_paid_cum = float(
                sn.unemployment_fund.payments_total)

        self.history.append(rec)

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        payer_totals: Dict[str, float] = {}
        tax_total = 0.0
        transfer_total = 0.0
        for entry in self.ledger.entries:
            if entry.kind == "payer":
                for k, v in entry.amounts.items():
                    payer_totals[k] = payer_totals.get(k, 0.0) + v
            elif entry.kind == "tax":
                tax_total += math.fsum(entry.amounts.values())
            elif entry.kind == "transfer":
                transfer_total += math.fsum(entry.amounts.values())
        t["gt_usa_shadow_gaps"] = float(len(self.ledger.balance_gaps()))
        t["gt_usa_payer_billed"] = math.fsum(payer_totals.values())
        for k, v in payer_totals.items():
            t[f"gt_usa_payer_{k}"] = v
        t["gt_usa_tax_shadow_total"] = tax_total
        t["gt_usa_transfer_shadow_total"] = transfer_total
        div_count, div_value, _by = self.audit.summary()
        t["gt_usa_county_divergences"] = float(div_count)
        t["gt_usa_county_divergence_value"] = div_value
        t["gt_usa_academia_stage"] = float(self.cw.academia_stage)
        t["gt_usa_academia_students"] = float(self.cw.academia_students)
        t["gt_usa_academia_faculty"] = float(self.cw.academia_faculty)
        t["gt_usa_graduates_total"] = float(self.cw.graduates_total)
        if self.history:
            last = self.history[-1]
            t["gt_usa_banks_operating"] = float(last.banks_operating)
            t["gt_usa_bank_deposits"] = last.bank_deposits
            t["gt_usa_bank_loans"] = last.bank_loans
            t["gt_usa_telecom_nodes"] = float(last.telecom_nodes_operating)
            t["gt_usa_pension_paid"] = last.pension_paid_cum
            t["gt_usa_unemployment_paid"] = last.unemployment_paid_cum
        return t

    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.base.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        if not self.enabled:
            return passed, checks, gaps
        shadow_gaps = self.ledger.balance_gaps()
        if shadow_gaps:
            gaps.append(f"gt_usa shadow balance gaps: {shadow_gaps}")
            passed = False
        else:
            checks.append("gt_usa shadow ledgers balance: 0 gaps")
        if len(self.history) != self.day:
            gaps.append(
                f"gt_usa history {len(self.history)} != days {self.day}")
            passed = False
        div_count, div_value, _by = self.audit.summary()
        if div_count != 0:
            gaps.append(
                f"gt_usa county divergences {div_count} value "
                f"{div_value:.2f} (strong-county profile forbids none, "
                f"so any divergence is a profile violation)")
            passed = False
        else:
            checks.append("gt_usa county audit: 0 divergences (strong county)")
        tot = self.base.totals()
        if tot.get("register_prison") != tot.get("security_prison"):
            gaps.append(
                f"gt_usa prison register gap: register "
                f"{tot.get('register_prison')} != security "
                f"{tot.get('security_prison')}")
            passed = False
        else:
            checks.append(
                f"gt_usa prison register gap 0 "
                f"({tot.get('register_prison')} = "
                f"{tot.get('security_prison')})")
        return passed, checks, gaps

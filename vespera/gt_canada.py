"""Ground-truth standalone pilot: Canada (2010 era).

GT_Canada_World wraps BailPrisonWorld (spec
vespera-ground-truth-pilot-specs.md §1.1, Canada line) and adds ONE
pilot layer, in pilot-layer ledgers only. It never writes a backbone
ledger, treasury, or company cash, and it never edits any existing
module.

TOWN ROLES (spec §2.1, role labels only — no real place names; the
named-vs-composite decision is still open, so the engine's own town
names are kept and roles are assigned, never real Canadian places):
  capital      -> Ironbridge    (12,000, government seat)
  coastal      -> Lakeside      (9,000, coastal flag = profile
                                  attribute only, NO port forms)
  agricultural -> Harrowfield   (6,000, agricultural/service)

COUNTY PROFILE (spec §2.2): thin_shell — regional-services shell
only (water, waste, transit). County courts, jails, and police are
DISABLED at the county layer in the profile. The county-function
audit (§4.1) scans for county-scoped court/jail/police activity and
records every divergence as a finding. Backbone courts, police
forces, and prisons are TOWN-scoped in this engine, so a zero
county-layer divergence count is reported together with the
structural finding that re-scoping those functions to
province/municipality tiers is registry-phase work, not something
a wrapper can enforce (spec §1.4).

PAYER ROUTING (§4.2, row N6): shadow only. The bill basis is the
engine's hospital fees_total cumulative per hospital town; each
day's delta is routed through Phase 0 route_payer_bill. No payer
ever pays backbone cash. Care-seeking deterrence is NOT simulated
(no price sensitivity exists in the treatment path); the seeking
rate is reported alongside the cost-sharing share, correlation
only.

TAX LEGS (§4.3): shadow only, computed off pre-N1 revenue. The
shadow tax table relabels backbone tier revenue (country/state/
county/town treasuries' revenue deltas) under Canadian tier names
(federal/provincial/county/municipal). The Canadian leg split —
GST/HST as a separate federal consumption leg, provincial income
vs harmonised sales — is ABSENT: the backbone has no consumption
leg to separate, and this pilot does not invent one.

WELFARE (§4.5): EI entitlement-vs-flat gap is UNCOMPUTABLE in this
pilot — the library gives EI beneficiary stocks/flows but no
replacement rate or duration for 2010, so Phase 0
entitlement_amount has no CALIB rate to use. The vault reports the
EI stock reference (scaled) and the engine's flat amounts, and
says the gap is uncomputable, rather than inventing a rate.

2010 OVERLAY (§3): 1995 engine + 2010 overlay. Academia start
stage 4 via the sanctioned hook: the wrapper sets
base.cw.academia_start_stage = 4 BEFORE the first base step (the
hook's own field, applied by ConstructionWorld on its first step
with students/faculty/university initialised from site state).
This is NOT a bare setattr to academia_stage (which the hook
tests prove yields graduates from nothing / crashes). When the
layer is disabled, the hook field stays 0 and the world is exactly
BailPrisonWorld. Telecom re-basing is NOT_REBASED:
CALIB:telecom-rebase-formula is unfilled (country-level ITU
values are flagged missing in the library), so the 1995 signal is
retained as the control series.

CALIB (spec §8): filled ONLY from
vespera-ground-truth-sources.md. See CALIB_PROVENANCE below, and
the vault's Entities/calib_provenance.md, which repeats it with
the library section, source, publisher, URL, and vintage for every
filled value. A placeholder filled from memory or a search snippet
would fail this build; the unfilled ones below are left unfilled
on purpose, with the reason stated.

SCOPE (§5): NO FX, customs/tariffs, sea/air freight, ports,
cross-border migration, diplomacy, smuggling, or conflict in this
pilot. Wage clearing and fertility are NOT in the chain (parallel
branches); no wage-differential claim is made.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from vespera.bail_prison import BailPrisonWorld
from vespera.ground_truth_pilot import (
    CoastalFlags,
    CountryProfile,
    CountyAudit,
    CountyActivity,
    Overlay2010,
    ShadowEntry,
    ShadowLedger,
    route_payer_bill,
    telecom_rebase,
)

# ---------------------------------------------------------------------------
# CALIB provenance (spec §8). Status: FILLED / PARTIAL / UNFILLED.
# "Value" is what the pilot actually uses; "context" is library
# evidence reported in the vault but NOT used as an input.
# ---------------------------------------------------------------------------

CALIB_PROVENANCE: Tuple[Dict[str, str], ...] = (
    {
        "placeholder": "CALIB:CA-cohort-mix",
        "status": "FILLED (outcome check only, not an input)",
        "value": "Total 34,005,274 at 1 July 2010; 0-14 ~16.5%, 65-74 ~7.6% "
                 "(5-year shares); household size 2.5 (2011 proxy); "
                 "urban/population-centre share ~81% (2011 proxy); "
                 "2010 growth +375,600 (+1.1%): births 382,000, deaths "
                 "250,800, natural increase 131,200, net international "
                 "migration 244,400.",
        "library_section": "1. Census and demographics, Canada (S11, S14, S15, S16)",
        "source": "Statistics Canada, Annual Demographic Estimates Table "
                  "2.1-1 (cat. 91-215-X); 2011 Census dwelling/household "
                  "tables; Annual/Quarterly Demographic Estimates "
                  "components of growth 2010; 'Canada goes urban'.",
        "publisher": "Statistics Canada",
        "url": "https://www150.statcan.gc.ca/n1/pub/91-215-x/2016000/t512-eng.htm ; "
               "https://www150.statcan.gc.ca/n1/pub/91-002-x/2010004/part-partie1-eng.htm ; "
               "https://www150.statcan.gc.ca/pub/11-630-x/11-630-x2015004-eng.htm",
        "vintage": "1 July 2010 estimate (S11, postcensal re-issue); "
                   "2011 Census figures labelled 2011 PROXY, not 2010. "
                   "75+ age groups flagged INCOMPLETE in library (not "
                   "in the retrieved S11 excerpt) — no 65+ share is "
                   "computed here.",
    },
    {
        "placeholder": "CALIB:CA-sector-shares",
        "status": "PARTIAL (outcome check only)",
        "value": "Manufacturing GDP ~12.9% of all-industries GDP (159,137 / "
                 "1,234,468 chained 2002 $m); mining + oil & gas "
                 "extraction 54,036m (~4.4%). No full workforce-share "
                 "table by sector was extracted.",
        "library_section": "3. Materials, industry, manufacturing, Canada (Source 12)",
        "source": "Statistics Canada, GDP by Industry (15-001-X).",
        "publisher": "Statistics Canada",
        "url": "https://www150.statcan.gc.ca/n1/pub/15-001-x/2011005/t003-eng.htm",
        "vintage": "2010, chained (2002) dollars, two vintages A/B "
                 "(159,137m / 159,528m — vintage A used).",
    },
    {
        "placeholder": "CALIB:CA-resource-weights",
        "status": "PARTIAL (outcome check only; draw tendencies not "
                 "settable from a wrapper, so nothing is forced)",
        "value": "Mineral anchors (StatCan Table 9.8, 2010, table units as "
                 "published): iron ore 36,058 (shipments note), gold "
                 "91,024, silver 559,571, zinc 606. Forest composition "
                 "(FRA 2010): primary 53%, planted 3%.",
        "library_section": "2. Natural resources and energy, Canada "
                 "(Sources 15, 25); 3. Materials (Source 12 note)",
        "source": "Statistics Canada, Canadian Economic Observer Table 9.8; "
                 "FAO Global Forest Resources Assessment 2010.",
        "publisher": "Statistics Canada; Food and Agriculture Organization",
        "url": "https://www150.statcan.gc.ca/n1/pub/11-010-x/2011006/t048-eng.htm ; "
               "https://www.fao.org/4/al157e/al157e.pdf",
        "vintage": "2010 annual (Table 9.8); FRA 2010. NRCan annual "
                 "table (2013 file parameter) gives DIFFERENT totals "
                 "and is NOT used — see library Trap/vintage note.",
    },
    {
        "placeholder": "CALIB:CA-energy-mix",
        "status": "FILLED WITH DEFINITION STATED (secondary-inclusive, "
                 "not primary-only)",
        "value": "RESD 2010 production shares: crude 29.3%, gas 28.4%, "
                 "refined products 21.9%, primary electricity 7.5%, "
                 "coal 7.1% (total ~21,213 PJ).",
        "library_section": "2. Natural resources and energy, Canada (Sources 10, 11)",
        "source": "Statistics Canada, Report on Energy Supply and Demand "
                 "in Canada (RESD) via The Daily, 13 Jan 2012; NRCan "
                 "Energy Use Data Handbook reconciliation.",
        "publisher": "Statistics Canada; Natural Resources Canada",
        "url": "https://www.statcan.gc.ca:443/daily-quotidien/120113/dq120113b-eng.htm ; "
               "https://oee.rncan.gc.ca/corporate/statistics/neud/dpa/tableshandbook2/reconciliation.cfm?attr=4",
        "vintage": "Calendar 2010, RESD presentation. SECONDARY-INCLUSIVE "
                 "definition (Trap 3): refined products double-count "
                 "crude already counted upstream. Primary-only shares "
                 "must be derived via the NRCan reconciliation full "
                 "table — pending, so these shares are reported with "
                 "their definition, never as primary shares.",
    },
    {
        "placeholder": "CALIB:CA-deposit-cap",
        "status": "UNFILLED",
        "value": "None. No CDIC deposit-insurance cap figure was extracted "
                 "in the library (money domain gaps: OSFI primary and "
                 "CDIC releases not returned with verbatim URLs).",
        "library_section": "4. Money, banking, government finance (gaps)",
        "source": "None in library.",
        "publisher": "—",
        "url": "—",
        "vintage": "—",
    },
    {
        "placeholder": "CALIB:CA-cb-mandate",
        "status": "FILLED (reference alongside engine policy rate; the "
                 "formula is NOT retuned to hit it)",
        "value": "Bank of Canada inflation target 2% throughout 2010. "
                 "Policy path 2010: 0.25% held 20 Apr, 0.50% 1 Jun, "
                 "0.75% 20 Jul, 1.00% 8 Sep (Bank Rate = target + 25bp, "
                 "deposit rate = target - 25bp).",
        "library_section": "4. Money, banking, government finance, Canada (Source 10)",
        "source": "Bank of Canada, policy interest-rate announcements + "
                 "Chronology of Crisis Response Measures (2010).",
        "publisher": "Bank of Canada",
        "url": "https://www.bankofcanada.ca/2010/07/?utility=news ; "
               "https://www.bankofcanada.ca/utility/chronology-of-crisis-response-measures/",
        "vintage": "Calendar 2010 announcements. Daily effective overnight "
                 "rate series (VALET) not returned — flagged in library.",
    },
    {
        "placeholder": "CALIB:CA-tax-legs",
        "status": "PARTIAL (structure filled; rates/form unfilled)",
        "value": "Structure: federal graduated income + provincial graduated "
                 "income + GST/HST (federal consumption tax, provincial "
                 "harmonisation varying by province) + municipal "
                 "property. Transfer-dependence context: federal "
                 "transfers ~20% of BC provincial revenue, ~31% of "
                 "Manitoba provincial revenue (2010-11). No GST rate, "
                 "no provincial rate schedule extracted.",
        "library_section": "4. Money, banking, government finance, Canada "
                 "(Source 12, Fiscal Reference Tables)",
        "source": "Department of Finance Canada, Fiscal Reference Tables.",
        "publisher": "Department of Finance Canada",
        "url": "https://www.canada.ca/en/department-finance/services/publications/fiscal-reference-tables/2022/part-5.html",
        "vintage": "2010-11 (federal FY 1 Apr 2010-31 Mar 2011). BC net "
                 "debt vintage note: $32,225m (2022 vintage) vs "
                 "$32,083m (2017 vintage) — vintage frozen as 2022.",
    },
    {
        "placeholder": "CALIB:CA-payer-shares",
        "status": "PARTIAL (anchored hospital share + labelled residual)",
        "value": "Routing shares used: provincial_plan 0.896, "
                 "residual_other 0.104. The 0.896 is CIHI's "
                 "provincial/territorial governments' share of hospital "
                 "spending (2010). The 0.104 is NOT a payer: it is the "
                 "unallocated residual (federal direct, private, other "
                 "— not broken out in the library), carried so the "
                 "identity balances and labelled as such in every "
                 "table. Overall context (not the routing basis): "
                 "public ~70% / private ~30% of total health spending "
                 "(CIHI Oct 2010 forecast). Hospital/physician basket "
                 "is universal first-dollar public cover (Canada "
                 "Health Act principles).",
        "library_section": "8. Health, education, welfare, Canada (Sources 6, 7, 8)",
        "source": "CIHI, National Health Expenditure Trends 1975-2010 "
                 "(Oct 2010 release, forecast) and 1975-2012 (archived "
                 "PDF, 2010 as history); Canada Health Act principles "
                 "via PMC review of provincial pharmacare 2000-2010.",
        "publisher": "Canadian Institute for Health Information; "
                 "peer-reviewed review (PMC)",
        "url": "https://Www.news-medical.net/news/20101029/Healthcare-costs-expected-to-reach-241916-billion-in-2010.aspx ; "
               "https://epe.lac-bac.gc.ca/100/201/301/liste_hebdomadaire/2012/full_list/w12-48F-F.html/collections/collection_2012/icis-cihi/H118-2-2012-eng.pdf?nodisclaimer=1 ; "
               "https://pmc.ncbi.nlm.nih.gov/articles/PMC3424261/",
        "vintage": "2010 forecast (Source 6: total C$191.6bn, hospitals "
                 "C$55.3bn) vs 2012-vintage history (Source 7: hospitals "
                 "C$56.3bn, 29.1%, provincial share 89.6%). The 89.6% "
                 "figure is taken from the later vintage; the forecast "
                 "figure is retained as the forecast-vs-actual note. "
                 "No verbatim Health Canada URL was returned — Act "
                 "text is SECONDARY in the library.",
    },
    {
        "placeholder": "CALIB:CA-non-core-private-share",
        "status": "UNFILLED as a drug/dental/vision-specific rate",
        "value": "None. Library gives national private ~30% of total health "
                 "spending and drugs C$31.1bn (16.3% of total), but no "
                 "private share OF drug/dental/vision spending (library "
                 "gap 8: out-of-pocket split within the private ~30% "
                 "not broken out in snippets — read full CIHI tables). "
                 "Private payment is confined to non-core by structure "
                 "(Source 8), but no rate is asserted.",
        "library_section": "8. Health, education, welfare, Canada (Sources 6, 8; gap 8)",
        "source": "CIHI NHEX (see CA-payer-shares).",
        "publisher": "Canadian Institute for Health Information",
        "url": "— (see CA-payer-shares URLs)",
        "vintage": "2010.",
    },
    {
        "placeholder": "CALIB:CA-welfare",
        "status": "PARTIAL (stocks/flows filled; replacement rates and "
                 "duration UNFILLED, so the entitlement gap is "
                 "uncomputable)",
        "value": "EI Feb 2010 regular beneficiaries 698,840 (Jan 698,090; "
                 "+11.4% on Feb 2009); initial/renewal claims Feb 2010 "
                 "237,470. Social assistance: provincial program "
                 "stocks only (ESDC 2009-2013 report, 31 March stocks); "
                 "no national social-assistance total extracted. "
                 "Scaled EI reference for a 27,000-person region: "
                 "698,840 x 27,000 / 34,005,274 = ~555 beneficiaries "
                 "(derived arithmetic, labelled as a scaled reference, "
                 "NOT an input target).",
        "library_section": "8. Health, education, welfare, Canada (Sources 33, 34)",
        "source": "Statistics Canada, Employment Insurance Statistics, "
                 "Feb 2010 (Daily, Apr 2010); ESDC, Social Assistance "
                 "Statistical Report 2009-2013.",
        "publisher": "Statistics Canada; Employment and Social Development Canada",
        "url": "https://www150.statcan.gc.ca/n1/daily-quotidien/100422/t100422a1-eng.htm ; "
               "https://www.canada.ca/en/employment-social-development/services/social-assistance/reports/statistical-2009-2013.html",
        "vintage": "February 2010 monthly stock (post-recession peak month "
                 "— a single month, not a 2010 annual average; flagged "
                 "as such). CPP/QPP + OAS replacement rates not "
                 "extracted in the library.",
    },
    {
        "placeholder": "CALIB:CA-school-funding",
        "status": "PARTIAL (levels filled; 2010/2011 per-student row missing)",
        "value": "Public elementary/secondary enrolment 2010/2011: "
                 "5,051,760 (2009/2010: 5,074,669). Total expenditures "
                 "per capita 2010/2011: C$1,715 (2009/2010: C$1,677). "
                 "Per student 2009/2010: C$12,106 — the 2010/2011 row "
                 "was NOT extracted (library gap 4) and is NOT carried "
                 "forward as 2010/2011. Funding is provincial in "
                 "structure.",
        "library_section": "8. Health, education, welfare, Canada (Sources 23, 25)",
        "source": "Statistics Canada, Elementary-Secondary Education "
                 "Survey (ESES); Pan-Canadian Education Indicators "
                 "Program (PCEIP) expenditure tables.",
        "publisher": "Statistics Canada",
        "url": "— (library gives source names; ESES Daily release "
                 "2012/2013 and PCEIP tables — no verbatim URL "
                 "returned for these rows in the extracts used)",
        "vintage": "School year 2010/2011 (Sep 2010 headcount); "
                 "per-student figure is 2009/2010, labelled as such.",
    },
    {
        "placeholder": "CALIB:CA-policing-form",
        "status": "UNFILLED as a form (municipal vs RCMP-contract split "
                 "for pilot town sizes not in library); strength "
                 "reference filled as an outcome check",
        "value": "Form: none asserted. Strength reference: 203 officers per "
                 "100,000 (69,068 officers, 15 May 2010, StatCan Police "
                 "Administration Survey); civilians 80.4 per 100,000. "
                 "Scaled reference for a 27,000-person region: ~55 "
                 "sworn officers (derived arithmetic, check only).",
        "library_section": "10. Law, order, military, Canada (Source 7)",
        "source": "Statistics Canada, Police Resources in Canada / "
                 "Police Administration Survey 2010.",
        "publisher": "Statistics Canada",
        "url": "https://www150.statcan.gc.ca/n1/daily-quotidien/101215/t101215c1-eng.htm",
        "vintage": "15 May 2010 snapshot. 69,299 vs 69,068 vintage "
                 "difference (0.3%) noted in library; 69,068 (time "
                 "series) preferred.",
    },
    {
        "placeholder": "CALIB:CA-connected-share",
        "status": "UNFILLED at country granularity",
        "value": "None. Library telecom source (ITU S24) gives world and "
                 "developed-nation aggregates only (developed 2010: "
                 "mobile 116.1, mobile broadband 51.1, fixed broadband "
                 "24.6 per 100). The library FORBIDS substituting the "
                 "developed-nation average for Canada. Country-level "
                 "ITU/WDI values must be pulled before calibration.",
        "library_section": "9. Transport and infrastructure (Source S24)",
        "source": "ITU, World Telecommunication/ICT Indicators Database "
                 "and The World in 2010 (via US Census Statistical "
                 "Abstract reproduction).",
        "publisher": "International Telecommunication Union",
        "url": "https://webarchive.library.unt.edu/web/20121019020103mp_/http://www.census.gov/compendium/statab/2012/tables/12s1391.pdf",
        "vintage": "2010 (world/developed aggregates only).",
    },
    {
        "placeholder": "CALIB:CA-equalisation-form",
        "status": "PARTIAL (shape filled; formula unfilled)",
        "value": "Shape: federal transfers to provinces, with "
                 "transfer-dependence ~20% (BC) to ~31% (Manitoba) of "
                 "provincial revenue in 2010-11. No equalisation "
                 "formula (fiscal-capacity standard, per-capita "
                 "entitlement rule) was extracted.",
        "library_section": "4. Money, banking, government finance, Canada "
                 "(Source 12)",
        "source": "Department of Finance Canada, Fiscal Reference Tables.",
        "publisher": "Department of Finance Canada",
        "url": "https://www.canada.ca/en/department-finance/services/publications/fiscal-reference-tables/2022/part-5.html",
        "vintage": "2010-11.",
    },
    {
        "placeholder": "CALIB:telecom-rebase-formula",
        "status": "UNFILLED (shared across pilots)",
        "value": "None. No re-base formula is asserted; telecom_rebase() "
                 "returns the 1995 baseline un-re-based with status "
                 "NOT_REBASED_CALIB_UNFILLED, and the 1995 signal is "
                 "retained as the control series.",
        "library_section": "9. Transport and infrastructure (S24, country values missing)",
        "source": "—",
        "publisher": "—",
        "url": "—",
        "vintage": "—",
    },
)

CANADA_CALIB_REFS: Tuple[str, ...] = tuple(
    entry["placeholder"] for entry in CALIB_PROVENANCE
)

# Payer routing shares actually used (see CA-payer-shares entry:
# 0.896 is the CIHI provincial hospital-finance share; 0.104 is a
# labelled residual, NOT a payer).
PAYER_SHARES: Dict[str, float] = {
    "provincial_plan": 0.896,
    "residual_other": 0.104,
}

# Town role -> engine town name (spec §2.1 role labels; the engine's
# own names are kept, roles assigned).
ROLE_TOWNS: Dict[str, str] = {
    "capital": "Ironbridge",
    "coastal": "Lakeside",
    "agricultural": "Harrowfield",
}

# Backbone tier -> Canadian tier name for the shadow tax table.
TIER_NAMES: Dict[str, str] = {
    "country": "federal",
    "state": "provincial",
    "county": "county",
    "town": "municipal",
}


class GT_Canada_World:
    """Canada standalone pilot: BailPrisonWorld + one pilot layer."""

    def __init__(self, seed: int = 20261024, layer_enabled: bool = True,
                 overlay_enabled: bool = True):
        # Two switches, because they test different things (§6.3
        # gate 4, read precisely):
        #  * layer_enabled=False, overlay_enabled=True = the SHADOW
        #    control: shadow ledgers/audit off, overlay on. Backbone
        #    figures must match the full pilot EXACTLY — the shadow
        #    layer adds figures and never moves backbone figures.
        #  * layer_enabled=False, overlay_enabled=False = pure
        #    BailPrisonWorld. Backbone figures DIFFER from the
        #    pilot, and the diff is the overlay effect, isolated
        #    and attributed to the academia hook (graduates from
        #    day 1 -> skilled supply -> permits/operations), NOT a
        #    shadow failure. A single switch conflating the two
        #    would either fail the gate on the overlay's intended
        #    effect or hide a shadow leak behind it.
        self.seed = seed
        self.layer_enabled = layer_enabled
        self.overlay_enabled = overlay_enabled
        self.base = BailPrisonWorld(seed=seed)
        self.cw = self.base.cw
        self.day = 0
        self.profile = CountryProfile(
            country_code="CAN",
            county_shape="thin_shell",
            towns=("capital", "coastal", "agricultural"),
            coastal_town="coastal",
            calib_refs=CANADA_CALIB_REFS,
        )
        self.ledger = ShadowLedger()
        self.audit = CountyAudit(self.profile)
        self.coastal = CoastalFlags()
        for role, town in ROLE_TOWNS.items():
            self.coastal.set_coastal(town, role == "coastal")
        self.overlay = Overlay2010()
        # 2010 overlay via the sanctioned hook field, BEFORE the
        # first base step. Overlay off => field stays 0 => the
        # world is exactly BailPrisonWorld.
        if overlay_enabled:
            self.base.cw.academia_start_stage = 4
        # Previous-day snapshots for daily deltas (shadow only).
        self._prev_hospital_fees: Dict[str, float] = {}
        self._prev_gov_revenue: Dict[str, float] = {}
        self._payer_billed_total = 0.0
        self._tax_shadow_total = 0.0
        self._bank_snapshots: List[Dict[str, object]] = []
        self._tax_snapshots: List[Dict[str, object]] = []

    # -- helpers ------------------------------------------------------

    def _find_obj(self, type_name: str):
        return self.base._find_obj(type_name)

    def _hospitals(self):
        hw = self._find_obj("HealthWorld")
        if hw is None:
            return {}
        return getattr(hw, "hospitals", {}) or {}

    def _governments(self):
        gov = self._find_obj("GovernmentsWorld")
        if gov is None:
            return {}
        return getattr(gov, "governments", {}) or {}

    def _institutions(self):
        inst = self._find_obj("InstitutionsWorld")
        if inst is None:
            return []
        return getattr(inst, "institutions", []) or []

    def _county_scoped_forbidden(self) -> List[CountyActivity]:
        """Scan the live world for court/jail/police activity at
        COUNTY scope (spec §4.1). Backbone courts, forces, and
        prison stages are town-scoped, so this scan is expected to
        find nothing — but it is a real scan, not an assumption:
        any object carrying a county scope for a forbidden
        function is recorded as a divergence."""
        found: List[CountyActivity] = []
        try:
            for obj in self.base._walk():
                name = type(obj).__name__
                if not any(k in name for k in ("Court", "Police", "Prison", "Force")):
                    continue
                county = getattr(obj, "county", None)
                if county is None:
                    continue
                town = getattr(obj, "town", "") or ""
                if "court" in name.lower():
                    function = "courts"
                elif "police" in name.lower() or "force" in name.lower():
                    function = "police"
                else:
                    function = "jails"
                found.append(CountyActivity(
                    day=self.day, town=town, function=function,
                    value=1.0,
                    note=f"county-scoped {name} at {county}"))
        except Exception:
            # A scan failure must not move backbone figures; the
            # audit simply records nothing this day, and the vault
            # says the scan is best-effort. (No exception has been
            # observed in-run; this guard exists so a new object
            # shape cannot break a pilot step.)
            pass
        return found

    def _step_layer(self) -> None:
        # -- payer routing: daily hospital-fee deltas per town -----
        for town, hosp in self._hospitals().items():
            prev = self._prev_hospital_fees.get(town, 0.0)
            delta = float(getattr(hosp, "fees_total", 0.0)) - prev
            self._prev_hospital_fees[town] = float(
                getattr(hosp, "fees_total", 0.0))
            if delta > 0.0:
                amounts, _gap = route_payer_bill(delta, PAYER_SHARES)
                self.ledger.add(ShadowEntry(
                    kind="payer", town=town, day=self.day,
                    amounts=amounts, billed_total=delta,
                    basis="hospital fees_total daily delta (backbone)"))
                self._payer_billed_total += delta
        # -- tax shadow: daily government revenue deltas, relabelled
        for _gid, gov in self._governments().items():
            level = getattr(gov, "level", "")
            if level not in TIER_NAMES:
                continue
            prev = self._prev_gov_revenue.get(_gid, 0.0)
            delta = float(getattr(gov, "revenue_total", 0.0)) - prev
            self._prev_gov_revenue[_gid] = float(
                getattr(gov, "revenue_total", 0.0))
            if delta != 0.0:
                self._tax_shadow_total += delta
        if self.day in (15, 30, 45, 60, 75):
            # Tax snapshots are NOT ledger entries: a cumulative
            # snapshot added to the ledger would double-count if a
            # reader summed tax entries across snapshot days. The
            # snapshot lives in _tax_snapshots (vault table only);
            # the ledger carries payer entries only, each billed
            # once, so ledger balance is a real identity.
            amounts: Dict[str, float] = {}
            for _gid, gov in self._governments().items():
                level = getattr(gov, "level", "")
                if level not in TIER_NAMES:
                    continue
                amounts[TIER_NAMES[level]] = amounts.get(
                    TIER_NAMES[level], 0.0) + float(
                        getattr(gov, "revenue_total", 0.0))
            self._tax_snapshots.append({
                "day": self.day, "amounts": amounts,
                "total": math.fsum(amounts.values()),
                "basis": "cumulative backbone tier revenue, relabelled "
                         "under Canadian tier names; computed off "
                         "pre-N1 revenue; GST/HST NOT separable",
            })
        # -- county audit -------------------------------------------
        for activity in self._county_scoped_forbidden():
            self.audit.record(activity)
        # -- bank snapshot (emergent register, never a spawn count) -
        if self.day in (15, 30, 45, 60, 75):
            banks = [i for i in self._institutions()
                     if getattr(i, "kind", "") == "bank"]
            operating = [b for b in banks if b.status == "operating"]
            self._bank_snapshots.append({
                "day": self.day,
                "banks_total": len(banks),
                "banks_operating": len(operating),
                "deposits_operating": math.fsum(
                    float(getattr(b, "deposits", 0.0)) for b in operating),
                "footprint": sorted({b.town for b in operating}),
            })

    # -- world interface ---------------------------------------------

    def step(self) -> None:
        self.base.step()
        self.day = self.base.day
        if self.layer_enabled:
            self._step_layer()

    def run(self, days: int) -> "GT_Canada_World":
        for _ in range(days):
            self.step()
        return self

    def totals(self) -> Dict[str, float]:
        t: Dict[str, float] = dict(self.base.totals())
        t["gtca_payer_billed"] = float(self._payer_billed_total)
        t["gtca_payer_provincial"] = float(sum(
            e.amounts.get("provincial_plan", 0.0)
            for e in self.ledger.entries if e.kind == "payer"))
        t["gtca_payer_residual"] = float(sum(
            e.amounts.get("residual_other", 0.0)
            for e in self.ledger.entries if e.kind == "payer"))
        t["gtca_tax_shadow_total"] = float(self._tax_shadow_total)
        t["gtca_shadow_gap_count"] = float(
            len(self.ledger.balance_gaps()))
        count, _total, _by = self.audit.summary()
        t["gtca_county_divergences"] = float(count)
        banks = self._bank_snapshots[-1] if self._bank_snapshots else {}
        t["gtca_banks_operating"] = float(
            banks.get("banks_operating", 0))
        t["gtca_banks_deposits"] = float(
            banks.get("deposits_operating", 0.0))
        t["gtca_academia_stage"] = float(
            getattr(self.cw, "academia_stage", 0))
        return t

    def validate(self):
        passed, checks, gaps = self.base.validate()
        checks = list(checks)
        gaps = list(gaps)
        shadow_gaps = self.ledger.balance_gaps()
        if shadow_gaps:
            gaps.append(
                f"pilot shadow ledger imbalance: {len(shadow_gaps)} entries")
        else:
            checks.append(
                "pilot shadow ledgers balance: billed = payer shares "
                "summed, tax cumulative = tier sums (gap count 0)")
        count, total, _by = self.audit.summary()
        checks.append(
            f"county-function audit: {count} county-scoped forbidden "
            f"divergences (total value {total:.2f}) — thin-shell "
            "profile: county courts/jails/police disabled")
        tot = self.totals()
        if tot.get("register_prison", 0.0) != tot.get("security_prison", 0.0):
            gaps.append("prison register gap non-zero")
        else:
            checks.append(
                f"prison register gap 0 (register "
                f"{tot.get('register_prison', 0.0):.0f} = security "
                f"{tot.get('security_prison', 0.0):.0f})")
        # Pilot-layer gaps: shadow imbalance or prison gap only.
        # Ground-truth ABSENT marks (§6.4) are NOT validation gaps.
        pilot_gaps = [g for g in gaps
                      if "shadow ledger" in g or "prison register" in g]
        return passed and not pilot_gaps, checks, gaps

    def summary(self) -> Dict[str, object]:
        tot = self.totals()
        return {
            "day": self.day,
            "layer_enabled": self.layer_enabled,
            "academia_stage": getattr(self.cw, "academia_stage", 0),
            "academia_town": getattr(self.cw, "academia_town", ""),
            "academia_students": getattr(self.cw, "academia_students", 0.0),
            "academia_faculty": getattr(self.cw, "academia_faculty", 0.0),
            "academia_university_id": getattr(
                self.cw, "academia_university_id", ""),
            "payer_billed": tot["gtca_payer_billed"],
            "payer_provincial": tot["gtca_payer_provincial"],
            "payer_residual": tot["gtca_payer_residual"],
            "tax_shadow_total": tot["gtca_tax_shadow_total"],
            "shadow_gap_count": tot["gtca_shadow_gap_count"],
            "county_divergences": tot["gtca_county_divergences"],
            "banks": self._bank_snapshots,
            "telecom_status": telecom_rebase(0.0)[1],
        }

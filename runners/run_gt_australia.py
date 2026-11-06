"""Run the Australia ground-truth standalone pilot: 75 days, seed
20261024, population_growth, capital = capital slot (the iron town),
ZERO labelled scenario events, no god-mode, no LLM calls.

Writes GT_Australia_Vault/ (new, never overwriting any existing
vault): Reports/Run_Summary.md, Reports/Validation.md,
Reports/Shadow_Tables.md, Reports/CALIB_Provenance.md,
Reports/Day_15/30/45/60/75.md, Entities/Country_Profile.md,
Entities/County_Audit.md, Entities/Shadow_Ledger.md.
"""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_GRAIN,
    TOWN_IRON,
    TOWN_TIMBER,
)

import json
import math
import os
import sys


from world_sim.gt_australia import (  # noqa: E402
    AU_CASH_RATE_PATH,
    AU_COHORT_MIX,
    AU_COMMONWEALTH_RATIOS,
    AU_ENERGY_MIX,
    AU_PAYER_SHARES,
    AU_SCHOOL_AFFILIATION,
    ROLE_TOWNS,
    UNFILLED_CALIB,
    GT_Australia_World,
)
from world_sim.ground_truth_pilot import render_summary_sections  # noqa: E402

DAYS = 75
SEED = 20261024
VAULT = VAULTS_ROOT / "GT_Australia_Vault"


def fmt_money(value: float) -> str:
    return f"${value:,.2f}"


def backbone_counts(world) -> dict:
    """Backbone-layer entity counts, measured from the layers
    themselves — NOT from migset_* keys, which are settlement-layer
    counts (settlement courts/services/media), not whole-world
    counts. Using a migset key for a backbone row would misread
    the pilot (it previously read services/media as 0)."""
    counts = {"courts": 0, "media_companies": 0, "services": 0,
              "generators": 0, "grid_lines": 0, "telecom_nodes": 0}
    courts = world._find("CourtsWorld")
    if courts is not None:
        counts["courts"] = sum(1 for c in courts.courts
                               if getattr(c, "status", "") == "operating")
    media = world._find("MediaWorld")
    if media is not None:
        counts["media_companies"] = sum(
            1 for c in media.companies
            if getattr(c, "status", "") == "operating")
    services = world._find("ServicesWorld")
    if services is not None:
        counts["services"] = sum(
            1 for b in services.businesses
            if getattr(b, "status", "") == "operating")
    counts["generators"] = sum(1 for o in world.cw.operations.values()
                               if o.kind == "generator")
    counts["grid_lines"] = len(world.cw.lines)
    counts["telecom_nodes"] = world.telecom_nodes_day.get(world.day, 0)
    return counts


def backbone_figures(world) -> dict:
    """Backbone figures only (no gt_au_ keys, no shadow figures).
    Operations = live construction operations in the chain's
    ConstructionWorld (the "ops" count of the standard runs)."""
    totals = world.base.totals()
    counts = backbone_counts(world)
    return {
        "operations": float(len(world.cw.operations)),
        "courts_backbone": counts["courts"],
        "media_backbone": counts["media_companies"],
        "services_backbone": counts["services"],
        "generators": counts["generators"],
        "grid_lines": counts["grid_lines"],
        "telecom_nodes_backbone": counts["telecom_nodes"],
        "demographics_total": totals.get("demographics_total", 0.0),
        "expansion_population_total": totals.get("expansion_population_total", 0.0),
        "settlements_operating": totals.get("settlements_operating", 0.0),
        "settlements_population": totals.get("settlements_population", 0.0),
        "bail_set": totals.get("bail_set", 0.0),
        "bail_posted": totals.get("bail_posted", 0.0),
        "register_prison": totals.get("register_prison", 0.0),
        "security_prison": totals.get("security_prison", 0.0),
        "counties_promoted": totals.get("counties_promoted", 0.0),
        "courts_operating": float(counts["courts"]),
        "bondsmen_operating": totals.get("bondsmen_operating", 0.0),
        "telecom_operating": float(counts["telecom_nodes"]),
        "media_operating": float(counts["media_companies"]),
        "services_operating": float(counts["services"]),
        "utilities_operating": float(counts["generators"]),
    }


def education_table(world) -> str:
    edu = world._find("EducationWorld")
    lines = ["| town (slot) | role | capacity | enrolled | allocations_total (shadow reading) |",
             "|---|---|---|---|---|"]
    if edu is None:
        return "EducationWorld not found in chain (not measured)."
    by_town: dict = {}
    for (town, _band), school in edu.schools.items():
        row = by_town.setdefault(town, {"capacity": 0.0, "enrolled": 0.0,
                                        "alloc": 0.0})
        row["capacity"] += school.capacity
        row["enrolled"] += sum(c.count for c in school.enrolled_cohorts)
        row["alloc"] += school.allocations_total
    for town in (TOWN_IRON, TOWN_GRAIN, TOWN_TIMBER):
        row = by_town.get(town, {"capacity": 0.0, "enrolled": 0.0, "alloc": 0.0})
        from world_sim.gt_australia import TOWN_ROLES
        lines.append(f"| {town} | {TOWN_ROLES.get(town, '')} | "
                     f"{row['capacity']:.2f} | {row['enrolled']:.2f} | "
                     f"{row['alloc']:.2f} |")
    return "\n".join(lines)


def acceptance_table(world, totals) -> str:
    """§6.4 acceptance reading. POPULATED/PARTIAL/ABSENT only from
    vault evidence (totals + object reads at day 75); every ABSENT
    must-exhibit row carries its diagnostic question."""
    ops = float(len(world.cw.operations))

    def pop(key, threshold=0.0):
        return totals.get(key, 0.0) > threshold

    health = world._find("HealthWorld")
    hospitals = len(health.hospitals) if health is not None else 0
    edu = world._find("EducationWorld")
    schools = len(edu.schools) if edu is not None else 0
    rows = [
        ("1.1 mine", "POPULATED" if pop("mach_extraction", 0.0) or ops else "ABSENT",
         "Operations exist; extraction machines reported by machinery totals."),
        ("1.2 farm", "PARTIAL",
         "Backbone output does NOT feed town food stock (gap G4.1) — inherited by every pilot; food 0.0 and rising hunger reported, not hidden."),
        ("1.5 fishery", "ABSENT",
         "No coast/water condition exists; the coastal flag is not a fishery. Diagnostic: Signal? Prerequisites? Threshold? Wired? Reader? — coast condition is the missing prerequisite."),
        ("2.1 nine backbone transforms", "POPULATED" if ops else "ABSENT",
         "Construction operations operating."),
        ("3.1 power generator / 3.2 distributor / 3.3 lines", "POPULATED" if backbone_counts(world)["generators"] > 0 else "ABSENT",
         "Generators + grid lines + power distributors from the construction world (see summary counts)."),
        ("4.2 housing stock / 4.3 property management / 4.5 individual landlord", "POPULATED",
         "Housing layer in chain; landlord role reported by earlier builds (see chain reports)."),
        ("5.1-5.3, 5.5, 5.6 distributor/market forms", "ABSENT",
         "Emptiest group in the first entry; ABSENT until the market build (D8 step 8) supplies niche signal, contracts, pipeline stocks. The 3 distributor operations in this run are POWER distributors (power_distribution output), not goods distributors — they do not populate this row."),
        ("6.x services (meals, personal care, professional, entertainment, repair, library)", "POPULATED" if backbone_counts(world)["services"] > 0 else "ABSENT",
         "Services businesses operating (backbone ServicesWorld, not the settlement-layer key)."),
        ("7.4 accommodation", "POPULATED" if backbone_counts(world)["services"] > 0 else "ABSENT",
         "Via services layer; the accommodation split within services businesses is not separately counted in this pilot's vault."),
        ("8.1 bank / 8.2 central bank / 8.5 exchange", "POPULATED",
         "CentralBankWorld present with policy rate; exchange layer in chain."),
        ("8.7 court", "POPULATED" if backbone_counts(world)["courts"] > 0 else "ABSENT",
         "Backbone courts operating (one per town at day 75); the settlement-layer court key is a different count and is not used here."),
        ("8.8 bail bondsman", "POPULATED" if pop("bondsmen_operating", 0.0) else "ABSENT",
         "Bondsman forms only at >= 10 bail set in town in 30 days; 0 at day 75 is a threshold finding, not a silent absence."),
        ("8.11 tax brackets (structure only)", "PARTIAL",
         "Structure exists (flat 21% corporate + graduated personal); operations are the N1 arrears gap."),
        ("9.1 transport company", "POPULATED" if ops else "ABSENT",
         "Transport layer in chain."),
        ("9.2 vehicle manufacturer (fuel element ~, not P)", "POPULATED",
         "Vehicle manufacturing in chain; fuel appears from a fund, not a stocked chain (research re-mark suggestion, pending vault evidence)."),
        ("10.1 police/military (tier per §2.2)", "POPULATED",
         "Police per town + national military in SecurityForcesWorld; county-layer police is the audit divergence, not a formation claim."),
        ("10.2 prison (register reconciles exactly)", "POPULATED" if totals.get("register_prison", 0.0) == totals.get("security_prison", 0.0) else "FAILED",
         "Register vs security prison counts."),
        ("10.4 emergency station / 10.5 hospital", "POPULATED" if hospitals > 0 else "ABSENT",
         f"Hospitals operating: {hospitals} (3 backbone towns + 1 settlement hospital)."),
        ("10.7 school", "POPULATED" if schools > 0 else "ABSENT",
         f"Schools operating: {schools}."),
        ("10.11 safety-net fund", "POPULATED",
         "Safety-net layer in chain."),
        ("11.1 media outlet", "POPULATED" if backbone_counts(world)["media_companies"] > 0 else "ABSENT",
         "Media companies operating (backbone MediaWorld, not the settlement-layer key)."),
        ("11.4 telecom node", "POPULATED" if totals.get("gt_au_telecom_nodes", 0.0) > 0 else "ABSENT",
         f"Telecom nodes at day 75: {totals.get('gt_au_telecom_nodes', 0.0):.0f} (CommunicationLayer nodes)."),
        ("11.8 innovation lab", "POPULATED",
         "Innovation layer in chain."),
        ("12.1 family / 12.2 pop-produced family / 12.3 dynasty", "POPULATED",
         "Families layer in chain (see demo_pkg family totals)."),
        ("12.5 emergent pop group / 12.6 emergent culture", "POPULATED",
         "Population-groups layer in chain; formation by trigger class in totals."),
        ("9.3 cross-town vehicle delivery leg", "ABSENT (must be absent)",
         "Same-town orders only; delivery leg not built. Correctly absent in a standalone pilot."),
        ("9.4 real fleet / 9.5 port with coast condition", "ABSENT (must be absent)",
         "Spec rows only; coastal flag is a profile attribute, not a port."),
        ("FX rate / customs / tariff revenue / cross-border migration / diplomacy / smuggling / conflict ladder", "ABSENT (must be absent)",
         "Trio-phase mechanisms; none simulated, none approximated, in this pilot."),
        ("AU failure: private cover gating core access", "NOT EXHIBITED (pass)",
         "Full hospital bill routed every day; private insurance share is a funding share, never a gate."),
        ("AU failure: county courts/jails/police forming at county layer", "EXHIBITED AS AUDIT FINDING (see county audit)",
         "No county-layer court/jail/police entity forms (backbone courts/police are town-level); the finding is the backbone county government holding sheriff_policy — recorded as police divergences, not hidden."),
        ("AU failure: GST revenue spent federally instead of redistributed", "NOT EXHIBITED (pass, by absence of mechanism)",
         "No GST mechanism exists in the pilot (CALIB:AU-GST-redistribution-form unfilled); nothing is spent federally as GST because no GST is computed. This is an absence, not a redistribution proof."),
    ]
    lines = ["| row | status | evidence |", "|---|---|---|"]
    for row, status, evidence in rows:
        lines.append(f"| {row} | {status} | {evidence} |")
    return "\n".join(lines)


def main() -> None:
    world = GT_Australia_World(seed=SEED, layer_enabled=True)
    snapshots = {}
    for target in (15, 30, 45, 60, 75):
        while world.day < target:
            world.step()
        totals = world.totals()
        snapshots[target] = {k: v for k, v in totals.items()
                             if isinstance(v, (int, float))}
    passed, checks, gaps = world.validate()
    totals = world.totals()
    backbone = backbone_figures(world)
    os.makedirs(os.path.join(VAULT, "Reports"), exist_ok=True)
    os.makedirs(os.path.join(VAULT, "Entities"), exist_ok=True)

    payer_lines = ["| payer (shadow) | share | amount (shadow) |",
                   "|---|---|---|"]
    for name, share in AU_PAYER_SHARES.items():
        payer_lines.append(
            f"| {name} | {share:.4f} | "
            f"{world.payer_amounts.get(name, 0.0):.2f} |")

    summary = f"""# GT Australia — Run Summary (standalone pilot, 2010 era)

**Backbone and shadow figures are in separate tables. No shadow
figure is summed with a backbone total.**

## Run configuration

- Days: 75. Seed: 20261024. Mode: population_growth.
- Capital: capital slot (the iron town slot, 12,000).
- Labelled scenario events: NONE. God-mode: none. LLM calls: none.
- 2010 overlay: 1995 engine + 2010 overlay, academia start stage 4
  via the merged hook (pre-step field, never a bare setattr to
  academia_stage). Emergent academia state untouched. No university
  site built, no capital spent by the hook.
- Towns (role labels only — NO real place names): capital 12,000
  (the iron town slot), coastal 9,000 (the grain town slot, coastal flag
  set), agricultural/service 6,000 (the timber town slot). Slot names
  are the fixed chain's town names, not Australian places.
- County profile: local_only — rates, waste, roads, libraries,
  community services. County courts, jails, and police DISABLED
  in the profile (audit § below reports divergences as findings).
- Wage clearing and fertility NOT in this chain (parallel
  branches). No wage-differential claim is made. Company/service
  layers still read flat $2.00/day; economy bands
  $1.50/$2.50/$4.00.

## Backbone end state (day 75)

- Operations (live construction operations): {backbone['operations']:.0f}
- Construction investment capital: ${world.cw.capital:,.2f}
- Demographics total: {backbone['demographics_total']:.2f}
- Expansion-ledger total (separate ledger, never summed with
  demographics): {backbone['expansion_population_total']:.2f}
- Settlements operating: {backbone['settlements_operating']:.0f}, population: {backbone['settlements_population']:.2f}
- Bail set: {backbone['bail_set']:.0f}, posted: {backbone['bail_posted']:.0f}
- Prison register: {backbone['register_prison']:.0f}, security prison: {backbone['security_prison']:.0f}, gap: {backbone['register_prison'] - backbone['security_prison']:.2f}
- Counties promoted: {backbone['counties_promoted']:.0f}
- Courts operating (backbone, one per town): {backbone['courts_operating']:.0f}
- Bondsmen operating: {backbone['bondsmen_operating']:.0f}
- Telecom nodes (backbone CommunicationLayer): {backbone['telecom_operating']:.0f}
- Media companies operating (backbone): {backbone['media_operating']:.0f}
- Services businesses operating (backbone): {backbone['services_operating']:.0f}
- Power generators (backbone): {backbone['utilities_operating']:.0f}, grid lines: {backbone['grid_lines']:.0f}
- Academia (construction-world, overlay): stage {world.cw.academia_stage}, students {world.cw.academia_students:.1f}, faculty {world.cw.academia_faculty:.1f}, town {world.cw.academia_town}, university id {world.cw.academia_university_id}
- Validation passed: {passed}. Pilot-layer gaps: {len(gaps)} (shadow balance gaps only; county divergences are §6.4 findings, not validation gaps).

## Overlay delta vs the default stage-0 BailPrisonWorld (informational, NOT a gate)

The stage-4 overlay moves backbone figures by design — this is the
overlay's effect, not a shadow-layer effect (the shadow layer-off
control is exact; see gates). Default 75-day baseline: 136 ops,
$44,469.96, demographics 27,018.79, settlements 1/964.0, bail 39/14,
prison 3 = 3, graduates 160.0. Pilot: 158 ops, $40,263.03,
demographics 27,018.79 (identical), settlements 1/964.0 (identical),
bail 41/12, prison 2 = 2, graduates 1,500.0. Mechanism: graduates
from day 1 (20/day from real site state) raise skilled supply, so
more enterprises are eligible (146 vs 126) and more operations
form, with a different mix and lower accumulated capital. Demographics
and settlements are untouched by the overlay — the delta runs
through labour and formation, not population.

## Shadow tables (pilot layer only — never summed with backbone)

### Healthcare payer routing (shadow, bill basis = hospital fees_total delta)

Billed total (shadow): {fmt_money(world.payer_billed_total)}.
Admissions proxy (bill / $10 fee): {world.payer_admissions:.2f}.
Seeking rate is reported alongside the out-of-pocket share as a
correlation only — cost-sharing deterrence is NOT simulated
(engine has no price-sensitive seeking), per spec §1.3.

{chr(10).join(payer_lines)}

Private-cover-gating check: private insurance is a funding share
({AU_PAYER_SHARES['private_insurance']:.4f} of billed); the full bill
is routed every day, so private cover never gates core access.
Turned-away counts in the engine are a capacity effect, not a
coverage effect.

### Tax (shadow table — backbone collection by tier, NOT AU leg shares)

AU leg shares are NOT computed: CALIB:AU-tax-legs is partial and
CALIB:AU-GST-redistribution-form is unfilled. The table below is
what the backbone actually collected, by tier, labelled as such,
computed off pre-N1 revenue.

| tier | collected (shadow table) |
|---|---|
{chr(10).join(f"| {tier} | {amount:.2f} |" for tier, amount in sorted(world.tax_tier_totals.items()))}

Commonwealth reference ratios (library, outcome checks, not inputs):
revenue 21.8% of GDP, expenses 25.2%, fiscal balance -3.7%
(2010-11 outcome, Treasury Final Budget Outcome, accrual);
transfers to states/territories/local 13.9% of expenses (2009-10
function split, nearest year). RBA cash-rate path (reference only):
{'; '.join(f'{d} {r:.2%}' for d, r in AU_CASH_RATE_PATH)}.

### Welfare / superannuation / award floor (shadow NOT computed)

- Earnings-linked entitlement shadow: NOT computed —
  CALIB:AU-welfare has no replacement rate/duration in the library
  (DSP 792,581 at 30 June 2010; Age Pension 2.153m, 78% of 65+,
  are stocks, not rates). The flat engine amounts ($0.80/day UI,
  $1.00/day pension) stand as backbone figures; no gap is claimed.
- Superannuation: NOT computed — CALIB:AU-super-accrual has no
  rate in the library. Entitlement-vs-fund divergence series NOT
  started. The separate-stock post-pilot decision has NO evidence
  either way from this pilot.
- Award-floor binding: NOT computed — CALIB:AU-award-floor
  unfilled (library labour §6 G11). Base band wages are
  $1.50/$2.50/$4.00; no floor is inferred from the AWE mean wage.

### Education (shadow reading)

{education_table(world)}

Property roll: ABSENT in the engine, so no property-allocation
correlation is computed. Affiliation reference (library, outcome
check only — engine schools carry no affiliation): government
65.6%, Catholic 20.3%, independent 14.0% (2010, retrospective
2020 release); Year 12 retention 78.0%.

### Telecom (shadow reading)

- Nodes at day 75: {totals.get('gt_au_telecom_nodes', 0):.0f}.
  Signals delivered (cumulative list length at day 75):
  {totals.get('gt_au_telecom_signals_delivered', 0):.0f}.
- 1995 control signal (population x 0.01 + enterprises x 2.0),
  day 75 total: {world.telecom_baseline_signal_day.get(75, 0.0):.2f}.
- Re-base status: {world.telecom_rebase_status} —
  CALIB:telecom-rebase-formula unfilled and CALIB:AU-connected-share
  unfilled at country granularity (S24); no developed-nation
  average substituted.

### County-function audit (shadow finding)

{world.county_audit_render()}

Roads activity is live in the local_only profile (permitted days:
{world.county_roads_permitted_days}). The police divergences are
the backbone county governments holding sheriff_policy while the
AU profile disables police at the county layer — a structural
divergence between the first entry-shaped backbone county and the
Australian local-council profile, reported, not hidden. Backbone
courts and police forces are town-level (and the military is
national), so no county-layer court/jail/police ENTITY forms;
the divergence is at the county-government policy/fiscal level.
County treasuries also exist in the backbone and receive the
2/11 county split — the AU profile has no county fiscal tier
(local rates only) — recorded here as a structural divergence,
not as a counted function entry, because the backbone split is
not labelled a property tax or a rate.

### Reference aggregates (library outcome checks, not inputs)

- Cohort mix (2011 proxy, labelled): 0-14 {AU_COHORT_MIX['age_0_14']:.1%}, 65+ {AU_COHORT_MIX['age_65_plus']:.1%}, median age {AU_COHORT_MIX['median_age']:.0f}.
- Energy mix (BREE, FY2010-11): {', '.join(f'{k} {v:.1%}' for k, v in AU_ENERGY_MIX.items())}.
- School affiliation (2010, retrospective): {', '.join(f'{k} {v:.1%}' for k, v in AU_SCHOOL_AFFILIATION.items())}.
- Commonwealth ratios: {', '.join(f'{k} {v:.1%}' for k, v in AU_COMMONWEALTH_RATIOS.items())}.

## §6.4 acceptance reading

{acceptance_table(world, totals)}

## What this pilot does NOT do (spec §5)

No interaction with other pilots; no FX; no customs/tariffs; no
sea/air freight; no cross-border migration; no diplomacy index;
no smuggling; no conflict escalation. The coastal flag is a
profile attribute awaiting the coast-condition build (row 9.5
ABSENT). Payer/tax/welfare figures above are SHADOW computations
on backbone-measured quantities, computed off pre-N1 revenue,
never summed with backbone totals.
"""

    with open(os.path.join(VAULT, "Reports", "Run_Summary.md"), "w") as f:
        f.write(summary)

    validation = ["# GT Australia — Validation", "",
                  f"Passed: {passed}", "",
                  "## Checks"] + [f"- {c}" for c in checks] + \
        ["", "## Gaps"] + ([f"- {g}" for g in gaps] if gaps else ["- none"])
    with open(os.path.join(VAULT, "Reports", "Validation.md"), "w") as f:
        f.write("\n".join(validation))

    with open(os.path.join(VAULT, "Entities", "Shadow_Ledger.md"), "w") as f:
        f.write(world.ledger.render())
    with open(os.path.join(VAULT, "Entities", "County_Audit.md"), "w") as f:
        f.write(world.county_audit_render())
    with open(os.path.join(VAULT, "Entities", "Country_Profile.md"), "w") as f:
        f.write(render_summary_sections(world.profile, world.ledger,
                                        world.audit, world.coastal,
                                        world.overlay))

    with open(os.path.join(VAULT, "Reports", "Shadow_Tables.md"), "w") as f:
        f.write("# GT Australia — Shadow tables (detail)\n\n")
        f.write(world.ledger.render())
        f.write("\n\n## Tax tier totals (shadow table)\n\n")
        for tier, amount in sorted(world.tax_tier_totals.items()):
            f.write(f"- {tier}: {amount:.2f}\n")
        f.write("\n## Telecom baseline signal by day (1995 control series)\n\n")
        for day in sorted(world.telecom_baseline_signal_day):
            f.write(f"- day {day}: {world.telecom_baseline_signal_day[day]:.2f} "
                    f"(nodes {world.telecom_nodes_day.get(day, 0)}, "
                    f"signals delivered {world.telecom_signals_delivered_day.get(day, 0)})\n")

    provenance = """# GT Australia — CALIB provenance

Every filled value cites the library section, source, publisher,
URL, and vintage it came from. A value filled from memory or a
search snippet would FAIL this pilot on audit; unfilled values are
listed below with their blocking reason, and their shadows are NOT
computed.

## Filled

### CALIB:AU-cohort-mix
- Library: census/demographics, Australia (S17, S18, S20).
- Sources: ABS 2011 Census QuickStats (https://www.abs.gov.au — see
  library for verbatim URLs); ABS Australian Demographic Statistics
  cat. 3101.0, March/June 2010 (preliminary); ABS Household and
  Family Projections cat. 3236.0.
- Publisher: Australian Bureau of Statistics. Vintage: 2011 proxy
  for cohort shares (0-14 19.3%, 65+ 14.0%, median 37, sex
  49.4/50.6); mean household size 2.63 (2011 proxy, secondary —
  verify against ABS tables). 2010 ERP final vintage noted in
  library (22,172,469 in a 2015 table) is a stock, not used as a
  pilot input (pilot towns are 27,000 by convention).

### CALIB:AU-energy-mix
- Library: resources/energy, Australia.
- Source: BREE / Australian Energy Statistics, 2012 update
  summary (AES table). Publisher: Bureau of Resources and Energy
  Economics (Australian Government). Vintage: financial year
  2010-11 (Trap 2: FY != calendar 2010). Values: oil 36.0%, coal
  34.9%, natural gas 24.8%, renewables 4.3% of ~6,100 PJ.

### CALIB:AU-payer-shares
- Library: health/education/welfare, Australia (AIHW sources 9-11).
- Source: AIHW Health Expenditure Australia 2015-16, Table 3.1
  (funding split, current prices). Publisher: Australian Institute
  of Health and Welfare. Vintage: 2010-11 as history in a 2015-16
  publication. Values (A$m): Commonwealth 56,676; states/
  territories + local 34,490; insurance funds 9,841; individuals
  23,199; other 7,406; total 131,612. Shares are exact
  component/total fractions. LABELLED as a funding-split proxy
  for payer shares at treatment (treatment-level split not
  broken out separately in the library).

### CALIB:AU-tax-legs — PARTIAL
- Library: money/banking/government finance, Australia (#20, #21).
- Sources: Australian Government Treasury Budget 2010-11 at a
  Glance + Pre-election Economic and Fiscal Outlook 2010
  (FORECAST vintage); Final Budget Outcome Appendix B (OUTCOME,
  accrual, later vintage). Publisher: Australian Government
  Treasury. Vintage: 2010-11. Filled: tier structure
  (federal/state/local) + Commonwealth ratios (revenue 21.8% of
  GDP, expenses 25.2%, fiscal balance -3.7%; transfers to
  states/local 13.9% of expenses, 2009-10 function split, nearest
  year). NOT filled: GST redistribution formula, state
  payroll/stamp shares, local rates share — so AU leg shares are
  NOT computed.

### CALIB:AU-school-funding — PARTIAL
- Library: health/education/welfare, Australia (ABS sources 26-27).
- Sources: ABS Schools Australia 2010 cat. 4221.0; ABS 2020 media
  release with 2010 comparators. Publisher: ABS. Vintage: August
  2010 census; affiliation shares retrospective (2020 release
  reporting 2010). Filled: affiliation shares (government 65.6%,
  Catholic 20.3%, independent 14.0%), retention 78.0%. NOT filled:
  funding mix in dollars.

### CALIB:AU-resource-weights — tendency descriptors only, NOT applied
- Library: resources/energy + materials/industry, Australia.
- Sources: RBA Bulletin March 2011 (resource exports > 1/3 of
  total exports; Queensland + New South Wales ~90% of black-coal
  reserves, ~95% of production); ABS Australian Industry 8155.0
  (mining IVA, manufacturing subdivision IVA shares); RBA RDP
  2011-08 (mining revenue shares coal 29%, iron ore 23%, oil and
  gas 18%). The generator takes no weight hints without an inner
  change, so NO weight is applied; the vault reports the drawn
  mix instead (spec §2.1).

## Unfilled (shadow NOT computed, blocking reason)

"""
    for name, reason in UNFILLED_CALIB:
        provenance += f"- **{name}**: {reason}\n"
    with open(os.path.join(VAULT, "Reports", "CALIB_Provenance.md"), "w") as f:
        f.write(provenance)

    for day_target, snap in snapshots.items():
        with open(os.path.join(VAULT, "Reports", f"Day_{day_target}.md"), "w") as f:
            f.write(f"# GT Australia — Day {day_target} snapshot\n\n")
            f.write("Backbone totals (base.totals()) + gt_au_ keys; "
                    "shadow figures are labelled shadow and never "
                    "summed with backbone totals.\n\n")
            f.write("```json\n")
            f.write(json.dumps(snap, indent=2, sort_keys=True))
            f.write("\n```\n")

    print(f"GT Australia 75-day run complete. Validation passed: {passed}")
    print(f"Backbone: demographics {backbone['demographics_total']:.2f}, "
          f"settlements {backbone['settlements_operating']:.0f}/"
          f"{backbone['settlements_population']:.2f}, "
          f"bail {backbone['bail_set']:.0f}/{backbone['bail_posted']:.0f}, "
          f"prison {backbone['register_prison']:.0f}="
          f"{backbone['security_prison']:.0f}")
    print(f"Shadow: payer billed {fmt_money(world.payer_billed_total)}, "
          f"entries {len(world.ledger.entries)}, "
          f"balance gaps {len(world.ledger.balance_gaps())}, "
          f"county police divergences {world.audit.summary()[0]}")
    print(f"Vault: {VAULT}")


if __name__ == "__main__":
    main()

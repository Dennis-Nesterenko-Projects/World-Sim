"""Media and information industry — on top of the transport backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: MediaWorld (TransportWorld on PropertyWorld on
InsuranceWorld on HousingWorld: unified + governments +
institutions + services + courts/trades/classes/cultures +
companies/corporations + exchange + bracket taxes +
utilities + generalised waste hauling + communication/tech
from 1995 + all three budgets + families/dynasties +
housing + insurance/loss history + property management/
brokerage/individual landlords + transport/travellers/
accommodation).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
media company formation, article/broadcast, faction
influence change, grievance spread, or price-discovery
effect is scripted for a specific entity.

Run:  python run_media.py
Vault: Media_Vault/
Days:  75, seed 20261024

NO real LLM call, no voting, no god-mode force/spawn notes,
no rollback, no second country (the first entry only), no ageing.
"""

from __future__ import annotations
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import   VAULTS_ROOT

from world_sim.neutral_gen import (
    TOWN_IRON,
)


from world_sim.media import MediaWorld, MEDIUM_SPECS
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Media_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = MediaWorld(seed=SEED)
    cw = world.cw
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_media = set()
    firsts = {}

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    print("Day | Ops | Media cos | Coverage | News delivered | Faction delta | Price adj")
    for day in range(1, DAYS + 1):
        if day == 22:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw = world.prop.ins.housing.fam.comp.base.uw
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        for m in world.companies:
            if m.company_id not in seen_media:
                seen_media.add(m.company_id)
                comp = world.registry.companies[m.company_id]
                (VAULT / "Entities" / f"media_{m.company_id}.md").write_text(
                    f"# Media company — {comp.name}\n\n"
                    f"- Company: `{m.company_id}`, town: {m.town}, medium: {m.medium}, "
                    f"stance: {world.gov.factions.get(m.stance_faction, {}).get('name', m.stance_faction)}, "
                    f"status: {m.status}, seed capital: ${m.seed_capital:,.2f}, "
                    f"formed day: {m.formed_day}, failed day: {m.failed_day}, "
                    f"staff: {comp.staff:.0f}, credibility: {m.credibility:.2f}\n")
            if m.status == "operating":
                note_first(f"media_{m.town}", day,
                           f"{world.registry.companies[m.company_id].name} in {m.town} ({m.medium})")
            if m.status == "closed":
                note_first(f"media_closed_{m.town}", day,
                           f"{world.registry.companies[m.company_id].name} in {m.town}")
        if world.coverage:
            note_first("first_coverage", day, f"{len(world.coverage):,} coverage records")
        if world.news_delivered:
            note_first("first_news_delivered", day, f"{len(world.news_delivered)} news signals delivered")
        if world.faction_delta_by_faction:
            note_first("first_faction_delta", day,
                       f"media faction delta {sum(world.faction_delta_by_faction.values()):.4f}")
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "media_op": len([m for m in world.companies if m.status == "operating"]),
            "media_total": len(world.companies),
            "coverage": len(world.coverage),
            "news_delivered": len(world.news_delivered),
            "news_queued": len(world.news_queued),
            "spread_events": world.spread_events,
            "faction_delta": sum(world.faction_delta_by_faction.values()),
            "price_adj": world.price_adjustment_total,
            "trans_op": len([c for c in world.trans.companies if c.status == "operating"]),
            "pax_delivered": world.trans.pax_delivered,
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: ${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Media companies operating: {snap['media_op']} (total formed {snap['media_total']}), "
            f"coverage records: {snap['coverage']}, news delivered: {snap['news_delivered']} (queued {snap['news_queued']})\n"
            f"- Grievance spread events: {snap['spread_events']}, media faction delta: {snap['faction_delta']:.4f}, "
            f"price adjustment total: ${snap['price_adj']:,.2f}\n"
            f"- Transport companies operating: {snap['trans_op']}, passengers delivered: {snap['pax_delivered']:,.0f}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['media_op']} | {snap['coverage']} | "
                  f"{snap['news_delivered']} | {snap['faction_delta']:.4f} | ${snap['price_adj']:,.2f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Media report.
    lines = ["# Media\n\n",
             "Media and information industry as general markets, not preset lists. "
             "Medium specs are rows (print/broadcast/online by penetration and "
             "subscription price); medium is tech-gated at formation (online only "
             "after broadband_internet unlocks, broadcast once a telecom operates "
             "in town, print otherwise). Audience is aggregate (population x "
             "penetration), not named readers. Subscription revenue is an external "
             "flow like service revenue; advertising is a real transfer from up to "
             "3 richest operating companies in town ($2/day each), restricted to "
             "companies whose layer does not balance-check their cash (insurers, "
             "transport, accommodation, and property firms excluded — see media.py). Credibility "
             "starts 0.60, +0.01 on a high-grievance news day, -0.005 otherwise, "
             "clamped [0.30, 0.95], and scales the faction delta and the price "
             "adjustment. Faction stance at formation is the faction whose "
             "supported sectors best match the town's operating enterprises "
             "(counted, not preset; fallback: most influential faction). "
             "Grievance spread uses the communication layer's delay and the "
             "construction applicant_grievance stock (max-based, decaying), "
             "capped at 0.30 per delivery. Price discovery moves listed prices "
             "toward the country mean by 2% x credibility of the gap; trades "
             "also move prices, so the gap change is observed, not solely "
             "attributable — the cumulative adjustment is the attributable figure.\n\n",
             "## Media companies\n\n"]
    for m in world.companies:
        comp = world.registry.companies[m.company_id]
        stance = world.gov.factions.get(m.stance_faction, {}).get("name", m.stance_faction)
        lines.append(f"- {comp.name} ({m.town}, {m.medium}, {m.status}, formed day {m.formed_day}, "
                     f"failed day {m.failed_day}, staff {comp.staff:.0f}, stance {stance}): "
                     f"cash ${comp.cash:,.2f}, seed ${m.seed_capital:,.2f}, "
                     f"subscriptions ${m.sub_revenue_total:,.2f}, advertising ${m.ad_revenue_total:,.2f}, "
                     f"wages ${m.wages_total:,.2f}, maintenance ${m.maint_total:,.2f}, taxes ${m.taxes_total:,.2f}, "
                     f"audience cumulative {m.audience_total:,.0f}, coverage {m.coverage_total}, "
                     f"news stories {m.news_total}, credibility {m.credibility:.2f}\n")
    if not world.companies:
        lines.append("- none\n")
    lines.append("\n## Medium specs\n\n")
    for medium, spec in MEDIUM_SPECS.items():
        lines.append(f"- {medium}: penetration {spec['penetration']:.0%}, subscription ${spec['sub_price']:.2f}/audience/day\n")
    lines.append("\n## Measured effects\n\n")
    lines.append(f"- Faction influence from media (attributable delta): "
                 f"{ {world.gov.factions.get(k, {}).get('name', k): round(v, 4) for k, v in world.faction_delta_by_faction.items()} }, "
                 f"total {sum(world.faction_delta_by_faction.values()):.4f}\n")
    lines.append(f"- Faction influence now: "
                 f"{ {v['name']: round(v['influence'], 4) for v in world.gov.factions.values()} }\n")
    lines.append(f"- Grievance spread: {world.spread_events} delivery events, "
                 f"{world.spread_grievance_total:.3f} grievance points applied, "
                 f"news filed {sum(m.news_total for m in world.companies)}, "
                 f"signals delivered {len(world.news_delivered)}, queued {len(world.news_queued)}\n")
    lines.append(f"- Price discovery: cumulative media adjustment ${world.price_adjustment_total:,.2f}, "
                 f"town-mean gap at first media day ${world.price_gap_first if world.price_gap_first is not None else 0.0:,.2f}, "
                 f"gap at day 75 ${world.price_gap_end if world.price_gap_end is not None else 0.0:,.2f}\n")
    lines.append("\n## Coverage by town and topic\n\n")
    for town in TOWNS:
        here = [c for c in world.coverage if c.town == town]
        news = [c for c in here if c.topic == "high_grievance"]
        lines.append(f"- {town}: coverage {len(here)}, high-grievance stories {len(news)}, "
                     f"audience cumulative {sum(c.audience for c in here):,.0f}\n")
    lines.append("\n## Media events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    for town in TOWNS:
        if not any(m.town == town for m in world.companies):
            lines.append(f"- {town}: no media company formed; reported as a zero, not filled\n")
    (VAULT / "Reports" / "Media.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital ${snap['capital']:,.0f}, academia stage {snap['academia']}, "
                     f"media operating {snap['media_op']}, coverage {snap['coverage']}, "
                     f"news delivered {snap['news_delivered']}, spread events {snap['spread_events']}, "
                     f"faction delta {snap['faction_delta']:.4f}, price adj ${snap['price_adj']:,.2f}\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Media events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    media_op = len([m for m in world.companies if m.status == "operating"])
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Media and information industry\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No media company formation, article/broadcast, faction influence change, grievance spread, or price-discovery effect was scripted for a specific entity.\n\n"
        "## Media proof\n\n"
        f"- Media companies: {len(world.companies)} formed; operating at end: {media_op}; "
        f"firsts: { {k: v for k, v in firsts.items() if k.startswith('media_')} }.\n"
        f"- Coverage records: {len(world.coverage)}; high-grievance stories: {sum(m.news_total for m in world.companies)}; "
        f"news signals delivered: {len(world.news_delivered)}, queued: {len(world.news_queued)}.\n"
        f"- Faction influence from media (attributable): { {world.gov.factions.get(k, {}).get('name', k): round(v, 4) for k, v in world.faction_delta_by_faction.items()} }, "
        f"total {sum(world.faction_delta_by_faction.values()):.4f}.\n"
        f"- Grievance spread: {world.spread_events} delivery events, {world.spread_grievance_total:.3f} points applied.\n"
        f"- Price discovery: cumulative media adjustment ${world.price_adjustment_total:,.2f}; "
        f"town-mean gap at first media day ${world.price_gap_first if world.price_gap_first is not None else 0.0:,.2f}, "
        f"gap at day 75 ${world.price_gap_end if world.price_gap_end is not None else 0.0:,.2f}.\n"
        f"- Media revenue: subscriptions ${sum(m.sub_revenue_total for m in world.companies):,.2f}, "
        f"advertising ${sum(m.ad_revenue_total for m in world.companies):,.2f}.\n\n"
        "## Construction vs transport run\n\n"
        f"- Construction end state: {ops} operations, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Transport run (comparison): 164 operations, stage 4, capital $40,984.29, 3 transport companies, 7,396 passengers delivered, 3 accommodation businesses.\n\n"
        "## Honest caveats\n\n"
        "- Audience is aggregate, not named readers; individual reader identities are NOT claimed.\n"
        "- One media company per town at a time in this build (a replacement may form if the first closes).\n"
        "- Price-gap change is observed, not solely attributable (trades also move prices); the cumulative media adjustment is the attributable figure.\n"
        "- Subscription revenue is an external flow like service revenue; advertising is a real transfer from advertisers.\n"
        "- Any medium, town, or effect that did not form in the run is proved in tests only and reported as a zero in Media.md, not filled.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or outlet names.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"media {len(world.companies)} (operating {media_op}), "
          f"coverage {len(world.coverage)}, news delivered {len(world.news_delivered)}, "
          f"faction delta {sum(world.faction_delta_by_faction.values()):.4f}, "
          f"price adj ${world.price_adjustment_total:,.2f}, validate {passed}")


if __name__ == "__main__":
    run()

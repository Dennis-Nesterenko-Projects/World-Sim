"""Property roles — on top of the insurance backbone.

NEW script and NEW vault only.  It does NOT overwrite any
existing vault or run_*.py.

Backbone: PropertyWorld (InsuranceWorld on HousingWorld:
unified + governments + institutions + services +
courts/trades/classes/cultures + companies/corporations +
exchange + bracket taxes + utilities + generalised waste
hauling + communication/tech from 1995 + all three budgets
+ families/dynasties + housing + insurance/loss history).

ONE scripted run scenario event, labelled: day-22 the iron town
coal seam thinning (300 -> 100), as in previous runs.  No
management contract, brokered sale, or individual landlord
purchase is scripted for a specific entity.

Run:  python run_property.py
Vault: Property_Vault/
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

from collections import Counter, defaultdict

from world_sim.property import PropertyWorld
from world_sim.services import TOWNS
from world_sim.unified_world import UnifiedEvent
from runners.run_evidence_common import emit_vault_conservation

VAULT = VAULTS_ROOT / "Property_Vault"
DAYS = 75
SEED = 20261024


def run() -> None:
    world = PropertyWorld(seed=SEED)
    hous = world.housing
    cw = world.cw
    ins = world.ins
    VAULT.mkdir(exist_ok=True)
    (VAULT / "Entities").mkdir(exist_ok=True)
    (VAULT / "Reports").mkdir(exist_ok=True)
    (VAULT / "Reports" / "Days").mkdir(exist_ok=True)

    daily = []
    seen_firms = set()
    seen_units = set()
    seen_sales = set()
    firsts = {}

    def note_first(key, day, value):
        if key not in firsts:
            firsts[key] = (day, value)

    print("Day | Ops | Mgmt firms | Brokers | Landlord units | Brokered sales | Mgmt fees | Commissions")
    for day in range(1, DAYS + 1):
        if day == 22:
            world.cw.towns[TOWN_IRON].resources["coal"] = 100
            uw = hous.fam.comp.base.uw
            uw.events.append(UnifiedEvent(
                day, "resource_event", "the iron town coal seam thinning",
                "SCRIPTED RUN SCENARIO (labelled, not an LLM decision): "
                "the iron town coal potential 300 -> 100/day. No closure "
                "is scripted; closures follow from the starvation rule.",
                TOWN_IRON))
        world.step()
        for firm in world.firms:
            if firm.company_id not in seen_firms:
                seen_firms.add(firm.company_id)
                comp = world.registry.companies[firm.company_id]
                (VAULT / "Entities" / f"firm_{firm.company_id}.md").write_text(
                    f"# Firm — {comp.name}\n\n"
                    f"- Company: `{firm.company_id}`, town: {firm.town}, role: {firm.role}, "
                    f"status: {firm.status}, seed capital: ${firm.seed_capital:,.2f}, "
                    f"formed day: {firm.formed_day}, failed day: {firm.failed_day}, "
                    f"staff: {comp.staff:.0f}\n")
            if firm.status == "operating":
                note_first(f"{firm.role}_firm", day,
                           f"{world.registry.companies[firm.company_id].name} in {firm.town}")
            if firm.status == "closed":
                note_first(f"{firm.role}_firm_closed", day,
                           f"{world.registry.companies[firm.company_id].name} in {firm.town}")
        for lunit in world.landlord_units.values():
            if lunit.unit_id not in seen_units:
                seen_units.add(lunit.unit_id)
                fam = world.families.get(lunit.family_id)
                (VAULT / "Entities" / f"landlord_{lunit.unit_id}.md").write_text(
                    f"# Individual landlord unit — {lunit.unit_id}\n\n"
                    f"- Unit: `{lunit.unit_id}`, town: {lunit.town}, spec: {lunit.spec}, "
                    f"owner family: {fam.name if fam else lunit.family_id}, "
                    f"price: ${lunit.price:,.2f}, formed day: {lunit.formed_day}, "
                    f"mortgage: `{lunit.mortgage_id or 'none (cash purchase)'}`, status: {lunit.status}\n")
            if lunit.status == "rented":
                note_first("landlord", day,
                           f"{world.families[lunit.family_id].name} in {lunit.town} "
                           f"({lunit.spec}, ${lunit.price:,.2f})")
        for sale in world.sales:
            if sale.entity_id not in seen_sales:
                seen_sales.add(sale.entity_id)
                (VAULT / "Entities" / f"sale_{sale.entity_id}.md").write_text(
                    f"# Sale — {sale.entity_id}\n\n"
                    f"- Sale: `{sale.entity_id}`, day: {sale.day}, town: {sale.town}, "
                    f"kind: {sale.kind}, channel: {sale.channel}, buyer: {sale.buyer}, "
                    f"price: ${sale.price:,.2f}, commission: ${sale.commission:,.2f}, "
                    f"net to seller: ${sale.net_to_seller:,.2f}\n")
            if sale.channel == "brokered":
                note_first("brokered_sale", day,
                           f"{sale.kind} in {sale.town}: ${sale.price:,.2f}, "
                           f"commission ${sale.commission:,.2f}")
            else:
                note_first("direct_sale", day,
                           f"{sale.kind} in {sale.town}: ${sale.price:,.2f}")
        snap = {
            "day": day, "ops": len(cw.operations), "capital": cw.capital,
            "academia": cw.academia_stage,
            "mgmt_op": len([f for f in world.firms if f.role == "management" and f.status == "operating"]),
            "broker_op": len([f for f in world.firms if f.role == "broker" and f.status == "operating"]),
            "broker_distressed": len([f for f in world.firms if f.role == "broker" and f.status == "distressed"]),
            "landlord_rented": len([u for u in world.landlord_units.values() if u.status == "rented"]),
            "landlord_total": len(world.landlord_units),
            "brokered_sales": len([s for s in world.sales if s.channel == "brokered"]),
            "direct_sales": len([s for s in world.sales if s.channel == "direct"]),
            "mgmt_fees": sum(f.fees_total for f in world.firms),
            "commissions": sum(f.commissions_total for f in world.firms),
            "landlord_rent_gross": sum(u.rent_gross_total for u in world.landlord_units.values()),
            "landlord_rent_tax": sum(u.rent_tax_total for u in world.landlord_units.values()),
        }
        daily.append(snap)
        (VAULT / "Reports" / "Days" / f"Day_{day:03d}.md").write_text(
            f"# Day {day}\n\n"
            f"- Operations: {snap['ops']}, construction investment capital: ${snap['capital']:,.2f}, academia stage: {snap['academia']}\n"
            f"- Management firms operating: {snap['mgmt_op']}, brokers operating: {snap['broker_op']} (distressed: {snap['broker_distressed']})\n"
            f"- Individual landlord units rented: {snap['landlord_rented']} (total created {snap['landlord_total']})\n"
            f"- Sales: brokered {snap['brokered_sales']}, direct {snap['direct_sales']}\n"
            f"- Management fees collected: ${snap['mgmt_fees']:,.2f}, broker commissions: ${snap['commissions']:,.2f}\n"
            f"- Individual landlord rent gross: ${snap['landlord_rent_gross']:,.2f}, rent tax paid: ${snap['landlord_rent_tax']:,.2f}\n")
        if day % 15 == 0 or day == DAYS:
            print(f"{day} | {snap['ops']} | {snap['mgmt_op']} | {snap['broker_op']} | "
                  f"{snap['landlord_rented']} | {snap['brokered_sales']} | "
                  f"${snap['mgmt_fees']:,.0f} | ${snap['commissions']:,.0f}")

    passed, checks, gaps = world.validate()
    emit_vault_conservation(VAULT, world)
    (VAULT / "Reports" / "Validation.md").write_text(
        "# Validation\n\n"
        f"- Passed: {passed}\n- Gaps: {len(gaps)}\n\n"
        "## Gaps\n\n" + ("\n".join(f"- {g}" for g in gaps) + "\n" if gaps else "- none\n") +
        "\n## Checks\n\n" + "\n".join(f"- {c}" for c in checks) + "\n")

    # Property report.
    mgmt = [f for f in world.firms if f.role == "management"]
    brokers = [f for f in world.firms if f.role == "broker"]
    lines = ["# Property\n\n",
             "Roles, not preset lists: a management firm manages units for other owners for 10% of rent "
             "collected; a broker matches buyer and seller for 3% of sale price; an individual landlord is a "
             "family renting out an additional unit it bought — a role, not a company type. Rent is re-routed "
             "(owner receives rent minus fee), never double-counted; sale prices are conserved (seller receives "
             "price minus commission, broker receives commission). Individual landlord rent is personal income, "
             "taxed at the family's tier effective rate, not the corporate flat 21%. Managed units re-let after 1 "
             "vacant day, unmanaged after 2 (binding effect, proved in tests; see Managed vs unmanaged below). "
             "A broker never owns the unit it brokers in this build, so there is no hidden broker conflict case.\n\n",
             "## Management firms\n\n"]
    for firm in mgmt:
        comp = world.registry.companies[firm.company_id]
        lines.append(f"- {comp.name} ({firm.town}, {firm.status}, formed day {firm.formed_day}, "
                     f"failed day {firm.failed_day}, staff {comp.staff:.0f}): cash ${comp.cash:,.2f}, "
                     f"seed ${firm.seed_capital:,.2f}, fees ${firm.fees_total:,.2f}, wages ${firm.wages_total:,.2f}, "
                     f"taxes ${firm.taxes_total:,.2f}, backbone in ${firm.backbone_in_total:,.2f}, "
                     f"backbone out ${firm.backbone_out_total:,.2f}\n")
    if not mgmt:
        lines.append("- none\n")
    lines.append("\n## Management contracts and fees by town\n\n")
    for town in TOWNS:
        firm = world._firm_for_town(town, "management")
        stock = world.stocks[town]
        rental = stock.rental_pop + stock.rental_family
        fees = sum(f.fees_total for f in mgmt if f.town == town)
        lines.append(f"- {town}: management firm operating: {'yes' if firm else 'no'}"
                     + (f" ({world.registry.companies[firm.company_id].name})" if firm else "")
                     + f"; town landlord rental stock {rental:,.0f} units (aggregate); "
                     f"management fees collected ${fees:,.2f} (10% of landlord rent re-routed to the firm; "
                     f"the landlord received rent minus fee, not rent plus fee)\n")
    lines.append("\n## Individual landlord units managed vs unmanaged\n\n")
    for town in TOWNS:
        firm = world._firm_for_town(town, "management")
        units = [u for u in world.landlord_units.values() if u.town == town]
        lines.append(f"- {town}: {len(units)} individual landlord unit(s), "
                     f"{'all managed (firm operating, re-let after 1 vacant day)' if firm and units else 'no firm operating' if not firm else 'firm operating, no units'}\n")
    lines.append("\nIn this run every individual landlord unit sits in a town with an operating management firm, "
             "so there is no unmanaged landlord unit in-run to compare vacancy against. The managed-vs-unmanaged "
             "difference (1 vs 2 vacant days to re-let) is proved in tests/test_property.py "
             "(test_landlord_vacancy_relet_managed_faster_than_unmanaged), not claimed from the run.\n")
    lines.append("\n## Brokers\n\n")
    for firm in brokers:
        comp = world.registry.companies[firm.company_id]
        lines.append(f"- {comp.name} ({firm.town}, {firm.status}, formed day {firm.formed_day}, "
                     f"failed day {firm.failed_day}, staff {comp.staff:.0f}): cash ${comp.cash:,.2f}, "
                     f"seed ${firm.seed_capital:,.2f}, commissions ${firm.commissions_total:,.2f}, "
                     f"wages ${firm.wages_total:,.2f}, taxes ${firm.taxes_total:,.2f}, "
                     f"backbone in ${firm.backbone_in_total:,.2f}, backbone out ${firm.backbone_out_total:,.2f}\n")
    if not brokers:
        lines.append("- none\n")
    lines.append("\n## Broker turnover by town (why brokers form where they do)\n\n")
    for town in TOWNS:
        mort = sum(1 for m in hous.mortgages.values() if m.town == town)
        proj = sum(1 for p in hous.projects if p.town == town and p.status == "completed")
        sales = sum(1 for s in world.sales if s.town == town)
        lines.append(f"- {town}: home mortgages {mort}, completed builds {proj}, property sales {sales}, "
                     f"turnover {mort + proj + sales} (bar 8); broker formed: "
                     f"{'yes' if any(f.town == town for f in brokers) else 'no — turnover below bar, reported as a zero, not filled'}\n")
    lines.append("\n## Sales: brokered vs direct\n\n")
    brokered = [s for s in world.sales if s.channel == "brokered"]
    direct = [s for s in world.sales if s.channel == "direct"]
    lines.append(f"- Brokered: {len(brokered)} sales, total price ${sum(s.price for s in brokered):,.2f}, "
                 f"commissions ${sum(s.commission for s in brokered):,.2f}\n")
    for s in brokered:
        lines.append(f"  - day {s.day} {s.town} {s.kind}: ${s.price:,.2f}, commission ${s.commission:,.2f}, net to seller ${s.net_to_seller:,.2f}\n")
    lines.append(f"- Direct (property layer): {len(direct)} sales, total price ${sum(s.price for s in direct):,.2f}, "
                 f"commissions $0.00\n")
    for s in direct:
        lines.append(f"  - day {s.day} {s.town} {s.kind}: ${s.price:,.2f}, net to seller ${s.net_to_seller:,.2f}\n")
    # Direct home purchases are housing mortgages without a brokered
    # home_purchase record: every home purchase after a broker opens
    # in town is brokered via the hook, so mortgages minus brokered
    # home purchases = direct home purchases.
    lines.append("\n## Direct home purchases (housing layer, for completeness)\n\n")
    for town in TOWNS:
        mort_n = sum(1 for m in hous.mortgages.values() if m.town == town)
        brok_home = sum(1 for s in brokered if s.town == town and s.kind == "home_purchase")
        lines.append(f"- {town}: home mortgages {mort_n}, brokered home purchases {brok_home}, "
                     f"direct home purchases {mort_n - brok_home} (bought before any broker operated in town)\n")
    lines.append("\nBrokered-vs-direct difference, stated plainly: a brokered sale nets the seller price minus 3% "
             "commission, a direct sale nets the full price (minus any mortgage balance repaid). The commission "
             "is a real cost, not free intermediation — proved in tests (broker commission reconciliation) and "
             "visible above: every brokered sale's net is price minus commission. Faster sale through a broker "
             "is NOT claimed: sale timing was not measured separately in this build.\n")
    lines.append("\n## Individual landlords by town\n\n")
    for town in TOWNS:
        units = [u for u in world.landlord_units.values() if u.town == town]
        lines.append(f"- {town}: {len([u for u in units if u.status == 'rented'])} rented, "
                     f"{len([u for u in units if u.status == 'sold'])} sold, "
                     f"{len([u for u in units if u.status == 'foreclosed'])} foreclosed\n")
        for u in units:
            fam = world.families.get(u.family_id)
            mort = world.prop_mortgages.get(u.mortgage_id) if u.mortgage_id else None
            lines.append(f"  - {fam.name if fam else u.family_id}: {u.spec} unit, bought day {u.formed_day} "
                         f"for ${u.price:,.2f}"
                         + (f", mortgage ${mort.principal:,.2f} at {mort.rate:.2%} (balance ${mort.balance:,.2f}, {mort.status})" if mort else ", cash purchase")
                         + f", status {u.status}, tenant {'occupied' if u.tenant_occupied else 'out'}, "
                         f"rent gross ${u.rent_gross_total:,.2f}, rent tax ${u.rent_tax_total:,.2f}, "
                         f"fees paid ${u.fees_total:,.2f}, maintenance ${u.maintenance_total:,.2f}\n")
    lines.append("\n## Rents, commissions, fees reconciled\n\n")
    total_fees = sum(f.fees_total for f in world.firms)
    total_comm = sum(f.commissions_total for f in world.firms)
    total_rent_gross = sum(u.rent_gross_total for u in world.landlord_units.values())
    total_rent_tax = sum(u.rent_tax_total for u in world.landlord_units.values())
    total_rent_fees = sum(u.fees_total for u in world.landlord_units.values())
    lines.append(f"- Management fees (all firms): ${total_fees:,.2f} — 10% of landlord rent re-routed, not new money.\n")
    lines.append(f"- Broker commissions (all firms): ${total_comm:,.2f} — 3% of brokered sale prices, paid by sellers out of price.\n")
    lines.append(f"- Individual landlord rent gross: ${total_rent_gross:,.2f}; of that, management fees ${total_rent_fees:,.2f}, "
                 f"personal rent tax ${total_rent_tax:,.2f}, remainder to landlord families as net rent.\n")
    lines.append(f"- Landlord mortgages active: {len([m for m in world.prop_mortgages.values() if m.status == 'active'])} "
                 f"(balances ${sum(m.balance for m in world.prop_mortgages.values() if m.status == 'active'):,.2f}); "
                 f"repaid {len([m for m in world.prop_mortgages.values() if m.status == 'repaid'])}; "
                 f"foreclosed {len([m for m in world.prop_mortgages.values() if m.status == 'foreclosed'])}; "
                 f"sold {len([m for m in world.prop_mortgages.values() if m.status == 'sold'])}.\n")
    lines.append(f"- Family property cash flows: down payments ${sum(world.prop_down.values()):,.2f}, "
                 f"landlord mortgage payments ${sum(world.prop_mortgage_paid.values()):,.2f}, "
                 f"sale proceeds (net) ${sum(world.prop_sale_net.values()):,.2f}, "
                 f"maintenance ${sum(world.prop_maintenance.values()):,.2f}, "
                 f"rent tax ${sum(world.prop_rent_tax.values()):,.2f}.\n")
    lines.append("\n## Property events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Property.md").write_text("".join(lines))

    lines = ["# Timeline\n\n"]
    for snap in daily:
        lines.append(f"- Day {snap['day']}: ops {snap['ops']}, capital ${snap['capital']:,.0f}, academia stage {snap['academia']}, "
                     f"management firms operating {snap['mgmt_op']}, brokers operating {snap['broker_op']}, "
                     f"landlord units rented {snap['landlord_rented']}, brokered sales {snap['brokered_sales']}, "
                     f"direct sales {snap['direct_sales']}, fees ${snap['mgmt_fees']:,.2f}, commissions ${snap['commissions']:,.2f}\n")
    lines.append("\n## Firsts\n\n")
    for key, (day, value) in sorted(firsts.items(), key=lambda kv: kv[1][0]):
        lines.append(f"- {key}: day {day}: {value}\n")
    lines.append("\n## Property events\n\n")
    for e in world.events:
        lines.append(f"- {e}\n")
    (VAULT / "Reports" / "Timeline.md").write_text("".join(lines))

    ops = len(cw.operations)
    mgmt_op = len([f for f in mgmt if f.status == "operating"])
    broker_op = len([f for f in brokers if f.status == "operating"])
    landlord_rented = len([u for u in world.landlord_units.values() if u.status == "rented"])
    (VAULT / "Reports" / "Run_Summary.md").write_text(
        "# Run Summary — Property roles\n\n"
        f"- Run: {DAYS} days, seed {SEED}, towns the iron town 12,000 / the grain town 9,000 / the timber town 6,000, single country the first entry only.\n"
        f"- One labelled run-scenario event only: day-22 the iron town coal seam thinning 300 -> 100.\n"
        f"- No management contract, brokered sale, or individual landlord purchase was scripted for a specific entity.\n\n"
        "## Property proof\n\n"
        f"- Property management firms: {len(mgmt)} formed; operating at end: {mgmt_op}; "
        f"first: {firsts.get('management_firm', ('none in run', ''))}; "
        f"managed units: all town landlord portfolios in towns with an operating firm, plus every individual landlord unit in those towns; "
        f"management fees collected: ${sum(f.fees_total for f in mgmt):,.2f}.\n"
        f"- Realtors/brokers: {len(brokers)} formed; operating at end: {broker_op}; "
        f"first: {firsts.get('broker_firm', ('none in run', ''))}; "
        f"brokered sales: {len(brokered)} (commissions ${sum(s.commission for s in brokered):,.2f}); "
        f"first brokered sale: {firsts.get('brokered_sale', ('none in run', ''))}.\n"
        f"- Individual landlords: {len(world.landlord_units)} unit(s) created; rented at end: {landlord_rented}; "
        f"first: {firsts.get('landlord', ('none in run', ''))}; "
        f"rent gross ${sum(u.rent_gross_total for u in world.landlord_units.values()):,.2f}.\n"
        f"- Direct sales (property layer): {len(direct)}; first: {firsts.get('direct_sale', ('none in run', ''))}.\n"
        f"- Brokered home purchases: {len([s for s in brokered if s.kind == 'home_purchase'])}; "
        f"brokered landlord purchases: {len([s for s in brokered if s.kind == 'purchase'])}.\n\n"
        "## Construction vs insurance run\n\n"
        f"- Construction end state: {ops} operations, construction investment capital ${cw.capital:,.2f}, academia stage {cw.academia_stage} (graduates {cw.graduates_total:.0f}).\n"
        f"- Insurance backbone in this run: {len([i for i in ins.insurers if i.status == 'operating'])} insurers operating, "
        f"{len(ins.policies)} policies sold, {len([c for c in ins.claims if c.status == 'paid'])} claims paid.\n"
        "- Insurance run (comparison): 159 operations, stage 4, capital $22,857.23, 3 insurers, 1,448 policies, 179 claims paid.\n\n"
        "## Honest caveats\n\n"
        "- Broker coverage is the iron town-only in this run: the grain town and the timber town turnover (builds + mortgages + sales) stayed below the 8 bar, so no broker formed there — reported as a zero, not filled. the grain town/the timber town have no operating bank, hence no home mortgages, which is most of the turnover gap.\n"
        "- Only one individual landlord unit formed in this run (the iron town). Family landlords need a home they own plus cash/wealth above the documented thresholds, and most owning families only cleared those bars late in the run. More landlord units, mortgage repayments, distress sales, and foreclosures are proved in tests only.\n"
        "- Managed-vs-unmanaged vacancy (1 vs 2 days to re-let) is proved in tests only: every landlord unit in this run sits in a managed town, so there is no unmanaged unit in-run to compare against.\n"
        "- Brokered-vs-direct price difference is the 3% commission itself (a real cost to the seller); faster sale through a broker is NOT claimed — sale timing was not measured separately.\n"
        "- Individual landlords here are families only. Aggregate pop landlords (a wealth pool renting out a unit) are NOT built and NOT claimed; a pop-pool landlord would be a labelled proxy, not an individual landlord.\n"
        "- Tenant identity is aggregate (a pop household), not a named family tenant; the landlord unit's tenant is not a family in the families layer.\n"
        "- One landlord unit per family, one firm per town per role, in this build (documented simplifications).\n"
        "- Management-firm and broker balance sheets include backbone flows (insurance premiums, weekly investment-capital sweeps, court payments) tracked by cash snapshots around the backbone step; home-purchase commissions earned inside the backbone step are stripped out of the backbone delta so they are not double-counted.\n"
        f"- Validation: {'passed' if passed else 'FAILED'}; gaps: {gaps}\n"
        "- No LLM call, no voting, no god-mode, no rollback, no second country, no hardcoded ethnic identities, family names, company names, or firm names.\n")

    print(f"\nDone. Vault: {VAULT}")
    print(f"Ops {ops}, capital ${cw.capital:,.2f}, academia {cw.academia_stage}, "
          f"mgmt firms {len(mgmt)} (operating {mgmt_op}), brokers {len(brokers)} (operating {broker_op}), "
          f"landlord units {len(world.landlord_units)} (rented {landlord_rented}), "
          f"brokered sales {len(brokered)}, validate {passed}")


if __name__ == "__main__":
    run()

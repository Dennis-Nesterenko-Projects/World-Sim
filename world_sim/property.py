"""Property roles for World-Sim, on top of the insurance backbone.

WHAT WAS MISSING, AND WHAT THIS ADDS
-------------------------------------
Housing had one landlord company per town, created by rule,
owning rental stock, collecting rent, paying maintenance, and
buying/selling in mortgage/foreclosure deals.  That is an
OWNER, not a manager and not a broker.  This layer adds the
three roles Dennis asked for, as general roles, not preset
lists:

  * Property management firms — companies that manage units
    for OTHER owners for a fee, without owning them.  A firm
    contracts with the town landlord company for its rental
    portfolio, and with individual landlords for their units.
    Fee: 10% of rent collected on managed units, documented,
    not a claim about any real market rate.  Rent is
    RE-ROUTED (landlord/owner receives rent minus fee, firm
    receives the fee), never double-counted.
  * Realtors/brokers — companies that match a buyer and a
    seller and take a commission on the sale, without owning
    the unit they broker.  Commission: 3% of sale price,
    documented, paid by the seller out of the price (buyer
    pays the price, seller receives price minus commission,
    broker receives commission).  Brokered sales are reported
    separately from direct sales, so the run shows whether
    brokers actually intermediated anything.  A broker never
    owns the unit it brokers in this build (no conflict case
    is hidden: if a broker ever did, it would be logged as a
    conflict — none occurs, because brokers do not buy units).
  * Individual landlords — a ROLE, not a company type.  A
    family (or, where no family exists, a documented
    aggregate pop wealth pool — not used here, because
    families exist in every town in this run; pop landlords
    are therefore NOT claimed) with wealth above a
    documented threshold buys an ADDITIONAL unit, beyond
    the home it occupies, and rents it out.  Rental income
    is PERSONAL income for the family, taxed at the family's
    tier effective rate from the graduated personal schedule
    (not the corporate flat 21%), maintenance is paid from
    family cash, vacancy risk is real (tenant leaves after
    3 days of unpaid maintenance, re-let after 1 vacant day
    if managed, 2 if unmanaged), and the unit passes on
    through the existing family succession rule (family-level
    ownership, control passes, owner field unchanged).

LANDLORD IS A ROLE
------------------
"Landlord" here means "owner renting out a unit".  A town
landlord company is a landlord, an individual landlord
family is a landlord, and a corporation that owns rental
units is a landlord — the role is the same, the legal form
differs.  An individual landlord is NOT a corporation and
is NOT listed as one; if it incorporated later, that would
follow the existing incorporation rule (not built here).

STOCK ACCOUNTING — WHY LANDLORD UNITS COUNT AS OWNER UNITS
-----------------------------------------------------------
Housing stock is aggregate counts: total = owner_pop +
owner_family + rental_pop + rental_family + vacant, checked
exactly.  A landlord unit is owned by a family, so it counts
in owner_family (units owned by families), even though a
tenant lives in it.  Tenant occupancy is tracked separately
on the landlord-unit record (tenant_occupied flag, vacant
days), so a tenant leaving does NOT move stock counts —
the unit is still owned, it is just empty until re-let.
That keeps stock accounting exact while vacancy risk stays
real (no rent while the tenant is out).  The tenant is a
pop household in aggregate, as with housing's pop rent:
pop rent is aggregate, not deducted from pop pools, and
individual-landlord rent is treated the same way — the
tenant's payment is an external flow like service revenue,
documented here so it is not mistaken for a pop-pool
deduction.  The landlord family's own cash, tax, fee,
maintenance, mortgage, and sale flows ARE real transfers
and reconcile in validate().

FORMATION — ORGANIC, THRESHOLD-BASED, NOT BY RULE
-------------------------------------------------
Management firms and brokers form when thresholds cross,
via proto days (3) + sponsor seed capital ($300, a real
transfer from a sponsor company in town, as with insurers)
+ 3-day premises + staff (5, hired from the town pool via
the services hire helper, as insurers do).  Thresholds:
  * Management: rental stock in town (rental_pop +
    rental_family) >= 100, and families in town >= 3.
  * Broker: housing stock in town >= 1,000, families in
    town >= 3, and housing turnover in town (home
    mortgages + completed builds + property sales) >= 8
    — a sales-volume/stock-turnover proxy in a 75-day run,
    documented as such, not a claim that stock size alone
    proves broker demand.  A brokerage is a 2-person
    office; a management firm is 5 staff, because it
    carries tenant placement and maintenance workload.
    Brokers earn commission on home purchases too (via
    the minimal housing broker hook), not only on
    landlord purchases — a brokerage that only ever saw
    landlord deals would starve between sales.
One firm per town per role at a time in this build (a
replacement may form if the first closes), documented as
a build simplification, not a market claim.  No firm name,
broker name, or landlord is hardcoded: names are generated
from town + role.

INDIVIDUAL LANDLORD PURCHASE
-----------------------------
A family qualifies when it already owns its home unit,
has cash >= $150 and cash + deposits >= $250, owns no
landlord unit yet (one per family in this build,
documented), and a vacant unit exists.  It buys the spec
its tier maps to (housing TIER_SPEC), at the housing
market price (rent x 240 x spec factor x condition).
With an operating bank in town it uses the housing
mortgage terms (20% down, 60-day term, bank supply/demand
rate, same affordability test as a home purchase: daily
income >= 2 x daily payment, bank cash covers the loan);
a family holding the full price in cash may buy outright
even when the bank cannot fund a loan, and without a bank
it may buy for cash in full.  If a broker
operates in town, the purchase is brokered (commission
3% paid by the seller, the town landlord company); if
not, it is direct.  A landlord mortgage is tracked in
THIS layer, not in the housing mortgage dict, so housing's
home-mortgage machinery (which would clear the family's
housing_status on foreclosure) never touches a landlord
unit; landlord mortgage payments are tracked separately
for the property-adjusted family book.

BINDING EFFECTS — WHY MANAGEMENT AND BROKERAGE MATTER
------------------------------------------------------
Managed units re-let after 1 vacant day, unmanaged after
2 — management genuinely shortens vacancy.  Managed
maintenance is paid through the firm (cost still from
owner cash, but the firm ensures it is paid from rent
first, in the rent step's order).  Brokered sales are the
only sales channel for landlord units in this build, and
their commission is a real cost to the seller, so a
brokered sale nets the seller less than a direct sale
would — the difference is reported, not hidden.

TAX
---
Management firms and brokers pay corporate tax (flat 21%
on cumulative profit, incremental, capped at cash, split
5/3/2/1 to governments, as with landlord companies).
Individual landlord rent is personal income: taxed at
the family's tier effective rate (tier daily tax per
worker / tier daily income, from the graduated personal
schedule), paid to governments split 5/3/2/1.  Firm and
broker balance sheets include backbone flows (the
companies layer's weekly reinvestment, court payments)
as backbone_in/backbone_out, tracked by cash snapshots
around the backbone step, as insurers do.

LIMITATIONS, STATED PLAINLY
----------------------------
- One landlord unit per family, one firm per town per
  role, in this build.
- Pop landlords (aggregate pools) are not built: families
  exist in every town, so individual landlords are
  families only here; a pop-pool landlord would be a
  separate, labelled proxy, not claimed.
- Tenant identity is aggregate (pop household), not a
  named family tenant; a landlord unit's tenant is not
  a family in the families layer.
- No real LLM call, no voting, no second country, no
  god-mode, no rollback, no ageing, no hardcoded ethnic
  identities, family names, company names, or firm names.
  Deterministic offsets use hashlib.md5, never Python
  hash().
"""

from __future__ import annotations
from world_sim.households import shadow_wage
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
)

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.companies import (
    Company, corporate_tax, personal_daily_tax_per_worker,
    PERSONAL_INCOME_BY_TIER,
)
from world_sim.housing import (
    HousingUnit, MAINTENANCE_PER_UNIT, MORTGAGE_DOWN_SHARE,
    MORTGAGE_TERM_DAYS, TIER_SPEC, mortgage_daily_payment,
    price_from_rent,
)
from world_sim.insurance import InsuranceWorld
from world_sim.institutions import interest_rate
from world_sim.services import TOWNS
from world_sim.wage_service import published_blended_wage as _wage_for

MGMT_FEE_RATE = 0.10
BROKER_COMMISSION_RATE = 0.03
FIRM_STAFF = 5
BROKER_STAFF = 2
BROKER_TURNOVER_MIN = 8
# Broker seed is larger than management seed, for a stated
# reason, not as a market claim: a broker's income is lumpy
# (commissions only when a sale closes), while it pays
# wages AND backbone insurance premiums (insurers sell
# policies to companies, ~$10/day observed) every day.
# With $300 seed, an early run starved a broker in ~30
# days before its first sale.  $1,000 seed carries a
# brokerage through a 75-day run at ~$14/day of fixed
# outgoings.  Management firms keep $300 seed because
# landlord-rent fees start the day they open.
BROKER_SEED_CAPITAL = 1000.0
FIRM_SKILLED_SHARE = 0.30
SEED_CAPITAL = 300.0
SPONSOR_MIN_CASH = 300.0
PROTO_DAYS = 3
PREMISES_DAYS = 3
MGMT_RENTAL_MIN = 100
BROKER_STOCK_MIN = 1000
FAMILIES_MIN = 3
LANDLORD_CASH_MIN = 150.0
LANDLORD_WEALTH_MIN = 250.0
MAX_LANDLORD_UNITS_PER_FAMILY = 1
DISTRESS_GRACE_DAYS = 10
RELET_MANAGED_DAYS = 1
RELET_UNMANAGED_DAYS = 2
MAINTENANCE_UNPAID_LIMIT = 3
MORTGAGE_GRACE_DAYS = 7
SALE_LOW_CASH_THRESHOLD = 20.0
SALE_LOW_CASH_DAYS = 5






@dataclass
class PropFirm:
    company_id: str
    town: str
    role: str  # management | broker
    status: str = "building"  # building | operating | distressed | closed
    premises_days_remaining: int = PREMISES_DAYS
    formed_day: Optional[int] = None
    failed_day: Optional[int] = None
    seed_capital: float = 0.0
    fees_total: float = 0.0
    commissions_total: float = 0.0
    wages_total: float = 0.0
    taxes_total: float = 0.0
    fees_today: float = 0.0
    commissions_today: float = 0.0
    backbone_in_total: float = 0.0
    backbone_out_total: float = 0.0
    distress_days: int = 0
    staff_lab: float = 0.0
    staff_skilled: float = 0.0


@dataclass
class LandlordUnit:
    unit_id: str
    family_id: str
    town: str
    spec: str
    price: float = 0.0
    status: str = "rented"  # rented | sold | foreclosed
    tenant_occupied: bool = True
    vacant_days: int = 0
    unpaid_maintenance_days: int = 0
    mortgage_id: str = ""
    formed_day: int = 0
    rent_gross_total: float = 0.0
    rent_tax_total: float = 0.0
    fees_total: float = 0.0
    maintenance_total: float = 0.0
    tenant_household_id: str = ""


@dataclass
class PropMortgage:
    entity_id: str
    unit_id: str
    town: str
    borrower_family_id: str
    bank_id: str
    principal: float = 0.0
    balance: float = 0.0
    rate: float = 0.0
    term: int = MORTGAGE_TERM_DAYS
    age: int = 0
    daily_payment: float = 0.0
    paid_total: float = 0.0
    interest_paid: float = 0.0
    arrears_days: int = 0
    status: str = "active"  # active | repaid | foreclosed | sold
    originated_day: int = 0


@dataclass
class PropSale:
    entity_id: str
    day: int
    town: str
    seller_family_id: str
    buyer: str
    price: float = 0.0
    commission: float = 0.0
    net_to_seller: float = 0.0
    channel: str = "direct"  # direct | brokered
    kind: str = "purchase"  # purchase | sale | foreclosure


class PropertyWorld:
    """InsuranceWorld + property management, brokerage, landlords."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.ins = InsuranceWorld(seed=seed, countries=countries)
        self.housing = self.ins.housing
        self.fam = self.ins.fam
        self.comp = self.ins.comp
        self.cw = self.ins.cw
        self.svc = self.ins.svc
        self.gov = self.ins.gov
        self.inst = self.ins.inst
        self.registry = self.ins.registry
        self.families = self.ins.families
        self.stocks = self.housing.stocks
        self.landlords = self.housing.landlords
        # Wire the minimal housing broker hook: home purchases
        # in a town with an operating broker pay commission
        # through _broker_home_sale (seller receives price
        # minus commission, broker receives commission).
        self.housing.broker_callback = self._broker_home_sale
        self.events: List[str] = []
        self.firms: List[PropFirm] = []
        self.landlord_units: Dict[str, LandlordUnit] = {}
        self.prop_mortgages: Dict[str, PropMortgage] = {}
        self.sales: List[PropSale] = []
        self._counter = 0
        self._proto: Dict[Tuple[str, str], int] = {}
        self._first_events: set = set()
        self._prev_succession: Dict[str, int] = {}
        self._next_attempt: Dict[str, int] = {}
        self._low_cash_days: Dict[str, int] = {}
        # Per-family property cash flows, for the adjusted book.
        # (Landlord rent NET of fee is already in
        # housing.fam_rent_received, so it is not added again
        # here; mortgage payments for landlord units are NOT
        # in housing.fam_mortgage_paid, so they are tracked here.)
        self.prop_down: Dict[str, float] = {}
        self.prop_mortgage_paid: Dict[str, float] = {}
        self.prop_sale_net: Dict[str, float] = {}
        self.prop_maintenance: Dict[str, float] = {}
        self.prop_rent_tax: Dict[str, float] = {}

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- helpers ------------------------------------------------------
    def _firm_for_town(self, town: str, role: str) -> Optional[PropFirm]:
        firms = [f for f in self.firms
                 if f.town == town and f.role == role
                 and f.status in ("operating", "distressed")]
        if not firms:
            return None
        from world_sim.entity_purse import ba3_off
        if ba3_off(self):
            return firms[0]
        assign = getattr(self, "_ba3_firm_assign", None)
        if assign is None:
            assign = self._ba3_firm_assign = {}
        cur = next((f for f in firms
                    if f.company_id == assign.get((town, role))), None)
        if cur is not None:
            return cur
        def _cash(f):
            c = self.registry.companies.get(f.company_id)
            return float(c.cash) if c is not None else 0.0
        cur = min(firms, key=lambda f: (-_cash(f), str(f.company_id)))
        assign[(town, role)] = cur.company_id
        return cur

    def _bank_for_town(self, town: str):
        banks = [i for i in self.inst.institutions
                 if i.kind == "bank" and i.status == "operating"
                 and i.town == town]
        if not banks:
            return None
        from world_sim.entity_purse import ba3_off
        if ba3_off(self):
            return banks[0]
        assign = getattr(self, "_ba3_bank_assign", None)
        if assign is None:
            assign = self._ba3_bank_assign = {}
        cur = next((i for i in banks
                    if i.entity_id == assign.get(town)), None)
        if cur is not None:
            return cur
        cur = min(banks, key=lambda i: (
            -float(getattr(i, "cash", 0.0)), str(i.entity_id)))
        assign[town] = cur.entity_id
        return cur

    def _tenant_household_id(self, lunit) -> str:
        cur = str(getattr(lunit, "tenant_household_id", "") or "")
        roster = getattr(self.housing, "household_roster", None)
        households = list(getattr(roster, "households", []) or [])
        if cur and any(h.household_id == cur for h in households):
            return cur
        cands = sorted(
            (h for h in households
             if h.town == lunit.town and h.tenure == "renter"),
            key=lambda h: str(h.household_id))
        claimed = {str(getattr(u, "tenant_household_id", "") or "")
                   for u in getattr(self, "landlord_units", {}).values()
                   if u is not lunit}
        cands = [h for h in cands
                 if str(h.household_id) not in claimed]
        if not cands:
            return ""
        suffix = "".join(ch for ch in str(lunit.unit_id) if ch.isdigit())
        idx = (int(suffix) if suffix else 0) % len(cands)
        hid = str(cands[idx].household_id)
        try:
            lunit.tenant_household_id = hid
        except Exception:
            pass
        return hid

    def _pay_tax(self, comp: Company, profit_day: float) -> float:
        """Corporate tax for a firm, incremental, capped at cash."""
        if profit_day != 0:
            comp.profit_total += profit_day
        due = corporate_tax(comp.profit_total)
        pay = due - comp.tax_paid_total
        if pay > 0:
            pay = min(pay, max(0.0, comp.cash))
            if pay > 0:
                comp.cash -= pay
                comp.taxes_total += pay
                comp.tax_paid_total += pay
                try:
                    self.comp._pay_tax_to_governments(
                        comp.town, pay, bracket_key="corporate_flat_21pct")
                except Exception:
                    pass
                return pay
        return 0.0

    def _pay_personal_tax(self, fam, amount: float) -> None:
        try:
            self.comp._pay_tax_to_governments(
                fam.town, amount, tier_key=f"personal_{fam.tier}")
        except Exception:
            pass

    def _eff_rent(self, town: str) -> float:
        stock = self.stocks[town]
        return stock.rent * (0.5 + 0.5 * stock.condition)

    # -- formation ------------------------------------------------------
    def _formation_ready(self, town: str, role: str) -> bool:
        stock = self.stocks[town]
        fams = sum(1 for f in self.families.values() if f.town == town)
        if fams < FAMILIES_MIN:
            return False
        if role == "management":
            return (stock.rental_pop + stock.rental_family) >= MGMT_RENTAL_MIN
        # Broker: stock size + families + housing turnover in
        # town (home mortgages + completed builds + property
        # sales) at or above 8 — a sales-volume/stock-turnover
        # proxy.  The bar is deliberately higher than one
        # transaction, and a brokerage is a 2-person office
        # ($4/day wages) with $1,000 seed, because both
        # choices exist to avoid a failure mode observed in
        # early runs: brokers formed day 6-8 on a
        # 1-transaction bar with 5 staff, paid $10/day out
        # of seed with no sales to commission, and closed
        # before ever brokering anything; and a broker
        # forming only once turnover exists earns
        # commissions on home purchases (via the housing
        # broker hook) as well as on landlord purchases,
        # which is what keeps it alive between sales.  If
        # turnover never reaches the bar in a town, no
        # broker forms there, and that zero is reported,
        # not filled.
        tx = sum(1 for m in self.housing.mortgages.values() if m.town == town)
        tx += sum(1 for p in self.housing.projects
                  if p.town == town and p.status == "completed")
        tx += sum(1 for s in self.sales if s.town == town)
        return stock.total >= BROKER_STOCK_MIN and tx >= BROKER_TURNOVER_MIN

    def _try_form_firm(self, town: str, role: str) -> None:
        existing = self._firm_for_town(town, role)
        building = next((f for f in self.firms
                         if f.town == town and f.role == role
                         and f.status == "building"), None)
        if existing is not None or building is not None:
            return
        if not self._formation_ready(town, role):
            return
        key = (town, role)
        self._proto[key] = self._proto.get(key, 0) + 1
        if self._proto[key] < PROTO_DAYS:
            return
        # BA3 6435: named sponsor assignment below.
        # Sponsor: town landlord company first, else richest
        # operating company in town with enough cash.
        seed = BROKER_SEED_CAPITAL if role == "broker" else SEED_CAPITAL
        landlord = self.landlords.get(town)
        sponsor = None
        if landlord is not None and landlord.status == "operating" \
                and landlord.cash >= seed:
            sponsor = landlord
        else:
            cands = [c for c in self.registry.companies.values()
                     if c.town == town and c.status == "operating"
                     and c.kind != "insurance" and c.cash >= seed]
            if cands:
                cands.sort(key=lambda c: (-c.cash, c.entity_id))
                sponsor = cands[0]
        if sponsor is None:
            return
        sponsor.cash -= seed
        from world_sim.entity_purse import ba3_off as _b3s
        if not _b3s(self):
            sponsor.sponsor_seed_out_total = float(getattr(
                sponsor, "sponsor_seed_out_total", 0.0)) + seed
        name = f"{town} Property Management" if role == "management" \
            else f"{town} Realty"
        kind = "property_management" if role == "management" \
            else "real_estate_broker"
        comp = Company(
            entity_id=self.registry._next_id("company"), name=name,
            town=town, kind=kind, sector=kind, cash=seed,
            cash_start=seed, formed_day=self.day)
        self.registry.add(comp)
        self.firms.append(PropFirm(
            company_id=comp.entity_id, town=town, role=role,
            status="building", seed_capital=seed))
        self.events.append(
            f"day {self.day}: {role} firm premises building in {town}: "
            f"{name} (sponsor {sponsor.name} transferred "
            f"${seed:,.2f} seed capital)")

    def _step_formation(self) -> None:
        for town in sorted(TOWNS):
            for role in ("management", "broker"):
                self._try_form_firm(town, role)
        for firm in list(self.firms):
            if firm.status != "building":
                continue
            firm.premises_days_remaining -= 1
            if firm.premises_days_remaining > 0:
                continue
            comp = self.registry.companies[firm.company_id]
            staff_n = BROKER_STAFF if firm.role == "broker" else FIRM_STAFF
            lab, sk = self.svc._hire_staff(firm.town, staff_n, FIRM_SKILLED_SHARE)
            firm.staff_lab, firm.staff_skilled = lab, sk
            comp.staff_lab, comp.staff_skilled = lab, sk
            comp.staff = lab + sk
            comp.workforce = comp.staff
            if comp.staff > 0:
                firm.status = "operating"
                firm.formed_day = self.day
                self.events.append(
                    f"day {self.day}: {firm.role} firm operating in {firm.town}: "
                    f"{comp.name} (staff {comp.staff:.0f}, seed ${firm.seed_capital:,.2f})")
            else:
                firm.status = "closed"
                firm.failed_day = self.day
                comp.status = "closed"
                self.events.append(
                    f"day {self.day}: {firm.role} firm in {firm.town} failed at formation: no staff available")

    def _close_firm(self, firm: PropFirm) -> None:
        comp = self.registry.companies[firm.company_id]
        try:
            self.svc._release_staff(firm.town, firm.staff_lab, firm.staff_skilled)
        except Exception:
            pass
        comp.status = "closed"
        firm.status = "closed"
        firm.failed_day = self.day
        self.events.append(
            f"day {self.day}: {firm.role} firm CLOSED in {firm.town}: {comp.name} "
            f"(cash ${comp.cash:,.2f} after {DISTRESS_GRACE_DAYS}-day grace; "
            f"contracts end, managed units become unmanaged)")

    def _step_firm_wages_tax(self) -> None:
        for firm in list(self.firms):
            if firm.status not in ("operating", "distressed"):
                continue
            comp = self.registry.companies[firm.company_id]
            wages = comp.staff * _wage_for(self.cw, firm.town)
            comp.cash -= wages
            comp.wages_total += wages
            firm.wages_total += wages
            shadow_wage(self, firm.town, "property", getattr(comp, "entity_id", ""), wages, comp.staff, "published_blended")
            profit_day = firm.fees_today + firm.commissions_today - wages
            tax = self._pay_tax(comp, profit_day)
            firm.taxes_total += tax
            firm.fees_today = 0.0
            firm.commissions_today = 0.0
            if comp.cash < 0:
                firm.distress_days += 1
                firm.status = "distressed"
                if firm.distress_days >= DISTRESS_GRACE_DAYS:
                    self._close_firm(firm)
            else:
                firm.distress_days = 0
                firm.status = "operating"

    # -- managed landlord portfolio fee --------------------------------
    def _step_managed_landlord_fee(self, rent_before: Dict[str, float]) -> None:
        for town in TOWNS:
            firm = self._firm_for_town(town, "management")
            if firm is None:
                continue
            delta = self.housing.rent_total_by_town.get(town, 0.0) - rent_before.get(town, 0.0)
            if delta <= 0:
                continue
            landlord = self.landlords.get(town)
            if landlord is None or landlord.status != "operating":
                continue
            fee = min(MGMT_FEE_RATE * delta, max(0.0, landlord.cash))
            if fee <= 0:
                continue
            landlord.cash -= fee
            comp = self.registry.companies[firm.company_id]
            comp.cash += fee
            comp.revenue_total += fee
            firm.fees_total += fee
            firm.fees_today += fee
            self._event_once(
                f"mgmt_fee_{town}",
                f"day {self.day}: first management fee in {town}: "
                f"{comp.name} collected ${fee:,.2f} (10% of ${delta:,.2f} landlord rent)")

    def _broker_home_sale(self, town: str, price: float, buyer_name: str) -> float:
        """Housing broker hook: commission on a home purchase.

        Called by HousingWorld._maybe_purchase when a family
        buys its home.  Returns the commission (0 if no broker
        operates in town).  The broker's cash and commission
        totals move here; the seller's reduced receipt is
        applied by the caller, so the price is conserved:
        seller (price - commission) + broker (commission)
        = buyer price.  Recorded as a brokered home_purchase
        sale, reported separately from landlord purchases.
        """
        broker = self._firm_for_town(town, "broker")
        if broker is None:
            return 0.0
        commission = BROKER_COMMISSION_RATE * price
        bcomp = self.registry.companies[broker.company_id]
        bcomp.cash += commission
        bcomp.revenue_total += commission
        broker.commissions_total += commission
        broker.commissions_today += commission
        seller = self.landlords.get(town)
        self.sales.append(PropSale(
            entity_id=self._next_id("prop_sale"), day=self.day, town=town,
            seller_family_id=seller.entity_id if seller else "",
            buyer=buyer_name, price=price, commission=commission,
            net_to_seller=price - commission, channel="brokered",
            kind="home_purchase"))
        return commission

    # -- individual landlords ------------------------------------------
    def _landlord_units_for(self, family_id: str) -> List[LandlordUnit]:
        return [u for u in self.landlord_units.values()
                if u.family_id == family_id and u.status == "rented"]

    def _buy_landlord_unit(self, fam) -> Optional[LandlordUnit]:
        """Buy one additional unit to rent out, or None."""
        if self.housing._family_unit(fam.entity_id) is None:
            return None
        if len(self._landlord_units_for(fam.entity_id)) >= MAX_LANDLORD_UNITS_PER_FAMILY:
            return None
        if self.day < self._next_attempt.get(fam.entity_id, 0):
            return None
        stock = self.stocks[fam.town]
        if stock.vacant < 1.0:
            self._next_attempt[fam.entity_id] = self.day + 7
            return None
        if fam.cash < LANDLORD_CASH_MIN \
                or fam.cash + fam.deposit < LANDLORD_WEALTH_MIN:
            self._next_attempt[fam.entity_id] = self.day + 7
            return None
        spec = TIER_SPEC.get(fam.tier, "standard")
        price = price_from_rent(stock.rent, spec, stock.condition)
        bank = self._bank_for_town(fam.town)
        down = price
        loan = 0.0
        rate = 0.0
        daily = 0.0
        mort = None
        if bank is not None:
            # Mortgage first, on housing terms; but a family
            # with full cash may still buy outright when the
            # bank cannot fund the loan or the affordability
            # test fails — a cash buyer does not need a loan.
            # (Without this fallback, a cash-poor bank would
            # block even a family holding more than the price
            # in cash, which is not how a purchase works.)
            down = round(price * MORTGAGE_DOWN_SHARE, 2)
            loan = price - down
            demand = sum(m.balance for m in self.prop_mortgages.values()
                         if m.town == fam.town and m.status == "active")
            supply = bank.deposits + bank.equity
            # Registry (phase 2): the borrowing family's own country's
            # policy rate prices the mortgage, not the first entry's.
            from world_sim.country_registry import get_registry
            _country = get_registry(self.cw).country_of_town(fam.town) or PRIMARY_COUNTRY_ID
            rate = interest_rate(demand, supply, _country)
            daily = mortgage_daily_payment(loan, rate)
            daily_income = PERSONAL_INCOME_BY_TIER.get(fam.tier, 2.0) * len(fam.members)
            if fam.cash < down or daily_income < 2.0 * daily or bank.cash < loan:
                if fam.cash >= price:
                    down, loan, rate, daily = price, 0.0, 0.0, 0.0
                else:
                    self._next_attempt[fam.entity_id] = self.day + 7
                    return None
        elif fam.cash < price:
            self._next_attempt[fam.entity_id] = self.day + 7
            return None
        broker = self._firm_for_town(fam.town, "broker")
        commission = BROKER_COMMISSION_RATE * price if broker is not None else 0.0
        seller = self.landlords[fam.town]
        # Seller receives price minus commission; buyer pays price.
        seller.cash += price - commission
        seller.revenue_total += price - commission
        if broker is not None:
            bcomp = self.registry.companies[broker.company_id]
            bcomp.cash += commission
            bcomp.revenue_total += commission
            broker.commissions_total += commission
            broker.commissions_today += commission
        fam.cash -= down
        self.prop_down[fam.entity_id] = self.prop_down.get(fam.entity_id, 0.0) + down
        if loan > 0 and bank is not None:
            bank.cash -= loan
            bank.loans_outstanding += loan
        stock.vacant -= 1.0
        stock.owner_family += 1.0
        unit = HousingUnit(
            entity_id=self.housing._next_id("housing_unit"), town=fam.town,
            spec=spec, status="rented", owner_family_id=fam.entity_id,
            landlord_company_id=seller.entity_id, price=price,
            formed_day=self.day)
        self.housing.units[unit.entity_id] = unit
        lunit = LandlordUnit(
            unit_id=unit.entity_id, family_id=fam.entity_id, town=fam.town,
            spec=spec, price=price, status="rented", tenant_occupied=True,
            formed_day=self.day)
        if loan > 0 and bank is not None:
            mort = PropMortgage(
                entity_id=self._next_id("prop_mortgage"), unit_id=unit.entity_id,
                town=fam.town, borrower_family_id=fam.entity_id,
                bank_id=bank.entity_id, principal=loan, balance=loan,
                rate=rate, daily_payment=daily, originated_day=self.day)
            self.prop_mortgages[mort.entity_id] = mort
            lunit.mortgage_id = mort.entity_id
            unit.mortgage_id = mort.entity_id
        self.landlord_units[lunit.unit_id] = lunit
        channel = "brokered" if broker is not None else "direct"
        self.sales.append(PropSale(
            entity_id=self._next_id("prop_sale"), day=self.day, town=fam.town,
            seller_family_id=seller.entity_id, buyer=fam.name, price=price,
            commission=commission, net_to_seller=price - commission,
            channel=channel, kind="purchase"))
        self.events.append(
            f"day {self.day}: INDIVIDUAL LANDLORD: {fam.name} buys a {spec} unit in "
            f"{fam.town} for ${price:,.2f} (down ${down:,.2f}, loan ${loan:,.2f}"
            + (f" at {rate:.2%}" if loan > 0 else ", cash purchase")
            + f", {channel}"
            + (f", broker commission ${commission:,.2f}" if broker is not None else "")
            + ") to rent out")
        return lunit

    def _landlord_rent_for_unit(self, lunit: LandlordUnit) -> None:
        fam = self.families.get(lunit.family_id)
        if fam is None or lunit.status != "rented":
            return
        if self.day < lunit.formed_day + 1:
            return
        if not lunit.tenant_occupied:
            lunit.vacant_days += 1
            managed = self._firm_for_town(lunit.town, "management") is not None
            relet_after = RELET_MANAGED_DAYS if managed else RELET_UNMANAGED_DAYS
            if lunit.vacant_days >= relet_after:
                lunit.tenant_occupied = True
                lunit.vacant_days = 0
                self.events.append(
                    f"day {self.day}: tenant re-let in {lunit.town} for {fam.name} "
                    f"({'managed' if managed else 'unmanaged'}, "
                    f"{relet_after} vacant day(s))")
            return
        gross = self._eff_rent(lunit.town)
        firm = self._firm_for_town(lunit.town, "management")
        fee = MGMT_FEE_RATE * gross if firm is not None else 0.0
        taxable = gross - fee
        rate = (personal_daily_tax_per_worker(fam.tier)
                / PERSONAL_INCOME_BY_TIER.get(fam.tier, 2.0)) \
            if fam.tier in PERSONAL_INCOME_BY_TIER else 0.0
        tax = taxable * rate
        net = taxable - tax
        _ba3_off = bool(getattr(
            getattr(self, "cw", None), "_ba3_off_flag", False))
        if _ba3_off:
            fam.cash += net
            self.housing.fam_rent_received[fam.entity_id] = \
                self.housing.fam_rent_received.get(fam.entity_id, 0.0) + net
            self.prop_rent_tax[fam.entity_id] = \
                self.prop_rent_tax.get(fam.entity_id, 0.0) + tax
            if tax > 0:
                self._pay_personal_tax(fam, tax)
            if fee > 0 and firm is not None:
                fcomp = self.registry.companies[firm.company_id]
                fcomp.cash += fee
                fcomp.revenue_total += fee
                firm.fees_total += fee
                firm.fees_today += fee
            lunit.rent_tax_total += tax
            lunit.fees_total += fee
        else:
            # BA3 Q3 (6424): tenant unnamed, no landlord
            # credit/tax/fee until settlement; one payable
            # per property/day, creditor named landlord.
            from world_sim.entity_purse import note_payable, payable_row
            _tenant_id = self._tenant_household_id(lunit)
            note_payable(self, payable_row(
                debtor_class="household",
                debtor_id=_tenant_id,
                debtor_kind=("" if _tenant_id else "property_tenant_unresolved"),
                creditor_class="family",
                creditor_id=str(fam.entity_id),
                kind="property_rent", original=net,
                incurred_day=int(self.day),
                source_leg_id=(
                    f"ba3:property_rent:{lunit.unit_id}:"
                    f"{int(self.day)}"),
                town=str(lunit.town)))
        lunit.rent_gross_total += gross
        # Maintenance, paid from family cash (firm arranges it
        # when managed, cost still from owner cash).
        # BA3 Q4 (6424): counterparty unnamed -> unresolved
        # payable, cash unchanged, unpaid days accrue.
        if not bool(getattr(getattr(self, "cw", None),
                            "_ba3_off_flag", False)):
            from world_sim.entity_purse import accumulate_unpaid
            _firm = self._firm_for_town(lunit.town, "management")
            _payee = (self.registry.companies.get(_firm.company_id)
                      if _firm is not None
                      else self.landlords.get(lunit.town))
            _paid = 0.0
            if _payee is not None:
                _paid = min(MAINTENANCE_PER_UNIT,
                            max(0.0, float(fam.cash)))
                if _paid > 0.0:
                    fam.cash -= _paid
                    _payee.cash += _paid
                    self.prop_maintenance[fam.entity_id] = \
                        self.prop_maintenance.get(fam.entity_id, 0.0) + _paid
                    lunit.maintenance_total += _paid
            accumulate_unpaid(
                self, due=MAINTENANCE_PER_UNIT, paid=_paid,
                debtor_class="family",
                debtor_id=str(fam.entity_id),
                creditor_class="company",
                creditor_id=str(_payee.entity_id) if _payee is not None else "",
                creditor_kind=("" if _payee is not None else "maintenance_unresolved"),
                kind="property_maintenance",
                incurred_day=int(self.day),
                source_leg_id=(f"ba3:maintenance:{lunit.unit_id}"),
                town=str(lunit.town))
            if _paid >= MAINTENANCE_PER_UNIT:
                lunit.unpaid_maintenance_days = 0
            if _paid < MAINTENANCE_PER_UNIT:
                lunit.unpaid_maintenance_days += 1
                if lunit.unpaid_maintenance_days >= MAINTENANCE_UNPAID_LIMIT:
                    lunit.tenant_occupied = False
                    lunit.vacant_days = 0
                    lunit.unpaid_maintenance_days = 0
                    self.events.append(
                        f"day {self.day}: tenant leaves {fam.name} landlord unit in "
                        f"{lunit.town} after {MAINTENANCE_UNPAID_LIMIT} days of unpaid maintenance")
        elif fam.cash >= MAINTENANCE_PER_UNIT:
            fam.cash -= MAINTENANCE_PER_UNIT
            self.prop_maintenance[fam.entity_id] = \
                self.prop_maintenance.get(fam.entity_id, 0.0) + MAINTENANCE_PER_UNIT
            lunit.maintenance_total += MAINTENANCE_PER_UNIT
            lunit.unpaid_maintenance_days = 0
        else:
            lunit.unpaid_maintenance_days += 1
            if lunit.unpaid_maintenance_days >= MAINTENANCE_UNPAID_LIMIT:
                lunit.tenant_occupied = False
                lunit.vacant_days = 0
                lunit.unpaid_maintenance_days = 0
                self.events.append(
                    f"day {self.day}: tenant leaves {fam.name}'s landlord unit in "
                    f"{lunit.town} after {MAINTENANCE_UNPAID_LIMIT} days of unpaid maintenance")

    def _step_prop_mortgages(self) -> None:
        for mort in list(self.prop_mortgages.values()):
            if mort.status != "active":
                continue
            fam = self.families.get(mort.borrower_family_id)
            bank = next((i for i in self.inst.institutions
                         if i.entity_id == mort.bank_id), None)
            if fam is None or bank is None:
                continue
            mort.age += 1
            due = mort.daily_payment
            if fam.cash >= due:
                principal_part = mort.principal / mort.term
                interest_part = due - principal_part
                fam.cash -= due
                bank.cash += due
                bank.loans_outstanding = max(0.0, bank.loans_outstanding - principal_part)
                bank.equity += interest_part
                mort.balance = max(0.0, mort.balance - principal_part)
                mort.paid_total += due
                mort.interest_paid += interest_part
                mort.arrears_days = 0
                self.prop_mortgage_paid[fam.entity_id] = \
                    self.prop_mortgage_paid.get(fam.entity_id, 0.0) + due
                if mort.balance <= 1e-6 or mort.age >= mort.term:
                    mort.status = "repaid"
                    self.events.append(
                        f"day {self.day}: landlord mortgage {mort.entity_id} repaid by "
                        f"{fam.name} (principal ${mort.principal:,.2f}, interest "
                        f"${mort.interest_paid:,.2f})")
            else:
                mort.arrears_days += 1
                if mort.arrears_days >= MORTGAGE_GRACE_DAYS:
                    self._foreclose_landlord_unit(mort)

    def _foreclose_landlord_unit(self, mort: PropMortgage) -> None:
        fam = self.families.get(mort.borrower_family_id)
        lunit = self.landlord_units.get(mort.unit_id)
        unit = self.housing.units.get(mort.unit_id)
        stock = self.stocks[mort.town]
        landlord = self.landlords[mort.town]
        bank = next((i for i in self.inst.institutions
                     if i.entity_id == mort.bank_id), None)
        balance = mort.balance
        market = price_from_rent(stock.rent, lunit.spec, stock.condition) \
            if lunit is not None else 0.0
        sold = False
        if bank is not None and unit is not None and landlord.cash >= market and market > 0:
            landlord.cash -= market
            bank.cash += market
            bank.loans_outstanding = max(0.0, bank.loans_outstanding - balance)
            bank.equity += (market - balance)
            sold = True
        elif bank is not None:
            bank.loans_outstanding = max(0.0, bank.loans_outstanding - balance)
            bank.equity -= balance
        mort.status = "foreclosed"
        if lunit is not None:
            lunit.status = "foreclosed"
        if unit is not None:
            unit.status = "foreclosed"
            unit.owner_family_id = ""
            stock.owner_family -= 1.0
            stock.vacant += 1.0
        if fam is not None:
            self.sales.append(PropSale(
                entity_id=self._next_id("prop_sale"), day=self.day, town=mort.town,
                seller_family_id=fam.entity_id, buyer=landlord.name if landlord else "",
                price=market, commission=0.0, net_to_seller=0.0,
                channel="direct", kind="foreclosure"))
        self.events.append(
            f"day {self.day}: FORECLOSURE (landlord unit): "
            f"{fam.name if fam else mort.borrower_family_id} loses {mort.unit_id} in "
            f"{mort.town} after {MORTGAGE_GRACE_DAYS} arrears days "
            f"(balance ${balance:,.2f}, market ${market:,.2f}, "
            f"{'sold to landlord' if sold else 'written off by bank'})")

    def _sell_landlord_unit(self, fam, lunit: LandlordUnit) -> bool:
        stock = self.stocks[lunit.town]
        landlord = self.landlords[lunit.town]
        market = price_from_rent(stock.rent, lunit.spec, stock.condition)
        if landlord.cash < market:
            return False
        broker = self._firm_for_town(lunit.town, "broker")
        commission = BROKER_COMMISSION_RATE * market if broker is not None else 0.0
        mort = self.prop_mortgages.get(lunit.mortgage_id) if lunit.mortgage_id else None
        balance = mort.balance if (mort is not None and mort.status == "active") else 0.0
        bank = None
        if mort is not None and mort.status == "active":
            bank = next((i for i in self.inst.institutions
                         if i.entity_id == mort.bank_id), None)
            if bank is not None:
                bank.cash += balance
                bank.loans_outstanding = max(0.0, bank.loans_outstanding - balance)
            mort.status = "sold"
        net = market - balance - commission
        landlord.cash -= market
        fam.cash += net
        self.prop_sale_net[fam.entity_id] = \
            self.prop_sale_net.get(fam.entity_id, 0.0) + net
        if broker is not None:
            bcomp = self.registry.companies[broker.company_id]
            bcomp.cash += commission
            bcomp.revenue_total += commission
            broker.commissions_total += commission
            broker.commissions_today += commission
        unit = self.housing.units.get(lunit.unit_id)
        if unit is not None:
            unit.status = "vacant"
            unit.owner_family_id = ""
        stock.owner_family -= 1.0
        stock.vacant += 1.0
        lunit.status = "sold"
        channel = "brokered" if broker is not None else "direct"
        self.sales.append(PropSale(
            entity_id=self._next_id("prop_sale"), day=self.day, town=lunit.town,
            seller_family_id=fam.entity_id, buyer=landlord.name, price=market,
            commission=commission, net_to_seller=net, channel=channel, kind="sale"))
        self.events.append(
            f"day {self.day}: SALE (landlord unit): {fam.name} sells {lunit.unit_id} in "
            f"{lunit.town} for ${market:,.2f} (mortgage balance ${balance:,.2f}, "
            f"commission ${commission:,.2f}, net ${net:,.2f} to family, {channel})")
        return True

    def _step_landlord_units(self) -> None:
        # Rent / maintenance / tenant churn for existing units.
        for lunit in list(self.landlord_units.values()):
            if lunit.status == "rented":
                self._landlord_rent_for_unit(lunit)
        # Distress sales, then purchases, then succession.
        for fam in list(self.families.values()):
            units = self._landlord_units_for(fam.entity_id)
            if units:
                if fam.cash < SALE_LOW_CASH_THRESHOLD:
                    self._low_cash_days[fam.entity_id] = \
                        self._low_cash_days.get(fam.entity_id, 0) + 1
                else:
                    self._low_cash_days[fam.entity_id] = 0
                if self._low_cash_days.get(fam.entity_id, 0) >= SALE_LOW_CASH_DAYS:
                    if self._sell_landlord_unit(fam, units[0]):
                        self._low_cash_days[fam.entity_id] = 0
            else:
                self._low_cash_days[fam.entity_id] = 0
        for fam in list(self.families.values()):
            self._buy_landlord_unit(fam)
        for fam in list(self.families.values()):
            prev = self._prev_succession.get(fam.entity_id, 0)
            if fam.succession_count > prev:
                units = self._landlord_units_for(fam.entity_id)
                if units:
                    self.events.append(
                        f"day {self.day}: LANDLORD INHERITED: {len(units)} landlord unit(s) "
                        f"of {fam.name} pass to new head {fam.head_name} "
                        f"(family-level ownership, control passes, unit owner unchanged)")
                self._prev_succession[fam.entity_id] = fam.succession_count
            elif fam.entity_id not in self._prev_succession:
                self._prev_succession[fam.entity_id] = fam.succession_count

    # -- one day --------------------------------------------------------
    def step(self) -> None:
        firm_cash_before = {}
        firm_comm_before = {}
        for firm in self.firms:
            comp = self.registry.companies.get(firm.company_id)
            if comp is not None:
                firm_cash_before[firm.company_id] = comp.cash
                firm_comm_before[firm.company_id] = firm.commissions_total
        rent_before = dict(self.housing.rent_total_by_town)
        # Day first: the broker hook runs INSIDE the backbone
        # step (housing purchases), and it stamps sales with
        # self.day — so self.day must already be the day being
        # simulated before ins.step() runs, not only after.
        # (ins.day starts at 0 and becomes 1 on the first step,
        # so ins.day + 1 is the day being simulated; after the
        # step, self.day = ins.day gives the same value.)
        self.day = self.ins.day + 1
        self.ins.step()
        self.day = self.ins.day
        for firm in self.firms:
            comp = self.registry.companies.get(firm.company_id)
            if comp is None or firm.company_id not in firm_cash_before:
                continue
            # The home-purchase broker hook runs INSIDE the
            # backbone step (housing purchases), so commission
            # earned there is property income, not backbone
            # income: strip it out of the backbone delta, or
            # the firm balance would double-count it (the
            # commission is already in commissions_total).
            earned_during_backbone = (firm.commissions_total
                                      - firm_comm_before[firm.company_id])
            delta = (comp.cash - firm_cash_before[firm.company_id]
                     - earned_during_backbone)
            if delta < 0:
                firm.backbone_out_total += -delta
            elif delta > 0:
                firm.backbone_in_total += delta
        self._step_formation()
        self._step_prop_mortgages()
        self._step_managed_landlord_fee(rent_before)
        self._step_landlord_units()
        self._step_firm_wages_tax()

    def run(self, days: int) -> "PropertyWorld":
        for _ in range(days):
            self.step()
        return self

    # -- validation -----------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.ins.validate()
        for g in base_gaps:
            if "insurance-adjusted family book" in g:
                continue
            gaps.append(g)
        for c in base_checks:
            if "insurance-adjusted family book" in c:
                continue
            checks.append(c)
        # Property-adjusted family book.
        for fam in self.families.values():
            budget = self.fam.budgets.household.get(fam.entity_id)
            if budget is None:
                gaps.append(f"{fam.name}: no household budget")
                continue
            from world_sim.entity_purse import ba3_off as _b3v
            _inc = budget.income_total if _b3v(self) else float(getattr(budget,"income_paid_total",0.0))
            _sp = budget.spending_total if _b3v(self) else float(getattr(budget,"spending_paid_total",0.0))
            _tax = budget.tax_total if _b3v(self) else float(getattr(budget,"tax_paid_total",0.0))
            expected = (fam.cash_start + _inc
                        - _sp - _tax
                        + fam.dividends_total - fam.share_purchases
                        + fam.share_sales
                        - self.housing.fam_down.get(fam.entity_id, 0.0)
                        - self.housing.fam_mortgage_paid.get(fam.entity_id, 0.0)
                        + self.housing.fam_sale_proceeds.get(fam.entity_id, 0.0)
                        + self.housing.fam_rent_received.get(fam.entity_id, 0.0)
                        - self.ins.fam_premiums_paid.get(fam.entity_id, 0.0)
                        + self.ins.fam_claims_received.get(fam.entity_id, 0.0)
                        - self.prop_down.get(fam.entity_id, 0.0)
                        - self.prop_mortgage_paid.get(fam.entity_id, 0.0)
                        + self.prop_sale_net.get(fam.entity_id, 0.0)
                        - self.prop_maintenance.get(fam.entity_id, 0.0))
            # NOTE: prop_rent_tax is NOT subtracted here:
            # fam_rent_received already holds rent NET of fee
            # and tax (the family only ever received the net),
            # so subtracting tax again would double-count it.
            # prop_rent_tax is tracked for reporting the tax
            # governments received, not for the family book.
            actual = fam.cash + fam.deposit
            if abs(expected - actual) > 1.0:
                gaps.append(f"{fam.name}: property-adjusted family book off by "
                            f"${actual - expected:,.2f} (expected ${expected:,.2f}, "
                            f"actual ${actual:,.2f})")
            else:
                checks.append(f"{fam.name} ({fam.town}): property-adjusted family book reconciles")
        # Firm / broker balance sheets.
        for firm in self.firms:
            comp = self.registry.companies.get(firm.company_id)
            if comp is None:
                gaps.append(f"firm {firm.company_id}: company missing")
                continue
            expected = (firm.seed_capital + firm.fees_total + firm.commissions_total
                        - firm.wages_total - firm.taxes_total
                        + firm.backbone_in_total - firm.backbone_out_total)
            if firm.status != "closed" and abs(comp.cash - expected) > 1.0:
                gaps.append(f"{comp.name}: firm balance off by ${comp.cash - expected:,.2f} "
                            f"(cash ${comp.cash:,.2f}, expected ${expected:,.2f})")
            else:
                checks.append(f"{comp.name} ({firm.town}, {firm.role}, {firm.status}): cash "
                              f"${comp.cash:,.2f} = seed ${firm.seed_capital:,.2f} + fees "
                              f"${firm.fees_total:,.2f} + commissions ${firm.commissions_total:,.2f} "
                              f"- wages ${firm.wages_total:,.2f} - taxes ${firm.taxes_total:,.2f}")
            if firm.status == "operating" and comp.staff <= 0:
                gaps.append(f"{comp.name}: operating with no staff")
        # Landlord mortgage balances are a subset of bank loans.
        for bank in self.inst.institutions:
            if bank.kind == "bank" and bank.status == "operating":
                bal = sum(m.balance for m in self.prop_mortgages.values()
                          if m.bank_id == bank.entity_id and m.status == "active")
                if bal > bank.loans_outstanding + 1.0:
                    gaps.append(f"{bank.name}: landlord mortgage balances ${bal:,.2f} exceed "
                                f"bank loans ${bank.loans_outstanding:,.2f}")
                else:
                    checks.append(f"{bank.name}: landlord mortgage balances ${bal:,.2f} within "
                                  f"bank loans ${bank.loans_outstanding:,.2f}")
        # Totals.
        checks.append(f"management firms operating: "
                      f"{len([f for f in self.firms if f.role == 'management' and f.status == 'operating'])}")
        checks.append(f"brokers operating: "
                      f"{len([f for f in self.firms if f.role == 'broker' and f.status == 'operating'])}")
        checks.append(f"individual landlord units rented: "
                      f"{len([u for u in self.landlord_units.values() if u.status == 'rented'])}")
        checks.append(f"brokered sales: "
                      f"{len([s for s in self.sales if s.channel == 'brokered'])} "
                      f"(commissions ${sum(s.commission for s in self.sales if s.channel == 'brokered'):,.2f})")
        checks.append(f"direct sales: "
                      f"{len([s for s in self.sales if s.channel == 'direct'])}")
        return len(gaps) == 0, checks, gaps

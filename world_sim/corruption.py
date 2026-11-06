"""Corruption as a modelled system for World-Sim, on top of the
in-country expansion backbone.

WHAT WAS MISSING, AND WHAT THIS ADDS
--------------------------------------
Until now, utility privatisation happened only through a
policy-pressure proxy (strongest faction influence >= 0.80
AND town authority trust < 0.40, in world_sim/companies.py
_step_privatisation, explicitly documented as NOT a
corruption model).  There was no payment, no interested
party, no detection, and no consequence for a decision
bought rather than earned.  This layer adds corruption as
a general mechanism — payments, discretionary decisions,
detection, and consequences — not a preset scandal list,
and not a moral label: every corrupt act is a reconciled
cash transfer plus a changed backbone outcome, and every
detection is a process (investigation, then a fine and a
sanction), not an instant punishment label.

THE MECHANISM, IN FOUR PARTS
-----------------------------
1. Opportunity + incentive.  Each day, for each backbone
   town, a corrupt decision may form if an interested
   party exists and discretion exists.  Discretion is
   measured from backbone state, not invented: the town
   construction authority's trust, the relevant government
   holder's trust, and faction pressure (the strongest
   faction's influence).  Formation probability is
   clamp(0.10 + 0.50 * (1 - authority trust), 0.05, 0.40),
   drawn deterministically (md5), with a 5-day cooldown
   per town and at most one new decision per town per day.
   The payer is the richest operating registry company in
   the town whose kind is NOT in the balance-checked set
   (insurance, transport, accommodation, property
   management, real-estate broker, media — the same
   accounting boundary the media layer uses for
   advertisers, because those layers balance-check their
   companies' cash exactly and a post-backbone deduction
   would land after their last snapshot).  For tax
   waivers the payer is further restricted to
   construction/service companies, because those are
   the kinds levied daily through _levy_taxes: lantern
   companies are explicitly NOT bracket-taxed in the
   companies layer, and housing landlord tax is levied
   through a separate housing path, so a waiver set on
   either would expire unused.  The payment
   is clamp(15% of the payer's cash, $20, $75) — a
   meaningful share of a typical company cash balance
   (median ~$300 in the expansion run), not a token.
   The payment is a real transfer: payer cash falls by
   exactly the payment, and the office-holder's benefit
   ledger (this layer's account for that holder, since
   backbone office-holders have no cash account of their
   own) rises by exactly the payment.  Payer cash
   before/after is recorded per decision, and the
   payment identity (payments = benefits held + fines
   paid) is validated exactly.

2. Three decision types, all from existing systems
   (rotated per town so no single type dominates):
   (a) permit_flip — a construction permit denied at
       least 5 days ago is re-filed through the backbone's
       own reapply mechanism (cw.reapply_permit, which
       no backbone layer calls), with its appeal bonus
       raised from 0.05 to 0.30 for the corrupt filing.
       The backbone then decides the new application by
       its own rules; the decision counts as outcome-
       changed only if the new application is later
       approved (approved or approved_with_conditions).
       A flip that is denied again is reported as paid
       but not flipped — the payment is not refunded.
   (b) utility_privatisation — a still-public operating
       utility in the town is converted to private
       operation (ownership public -> private, billing
       price x1.20, privatised_day set), exactly the
       effect of the policy path, but triggered by a
       payment instead of by the faction/trust proxy.
       The next day's backbone utility billing uses the
       x1.20 multiplier, so billed revenue genuinely
       rises.  Corrupt privatisation is reported
       separately from policy privatisation: a utility
       whose privatised day matches a corruption record
       is corruption-driven; the day-53 the grain town and
       day-57 the timber town privatisation in the companies
       run are policy-driven and are not re-labelled.
   (c) tax_waiver — the payer's corporate tax for the
       next backbone day is waived through a minimal
       documented hook in world_sim/companies.py
       (_levy_taxes: a company id in
       corruption_tax_waivers has its corporate tax due
       advanced as paid without cash leaving and
       without revenue reaching any government, and
       the waived amount is recorded in
       corruption_tax_waived).  Personal withholding is
       NOT waived.  The waiver expires unused after 3
       days if the company owes no corporate tax in
       that window, and the decision is then reported
       as paid but not realised.  The waived amount is
       a real government revenue loss, measured as
       waived tax, not as a label.

3. Detection as a process.  From the day after formation,
   each undetected decision faces a daily detection draw
   (deterministic md5), with probability
       p = clamp(0.03 + 0.12*(1 - oversight)
                 + 0.08*media_credibility
                 + 0.05*court_legitimacy
                 + 0.04*town_grievance, 0.03, 0.40),
   where oversight is the mean of the authority
   government's trust and the town construction
   authority's trust, media_credibility is the operating
   outlet's credibility in the town (0 if none), and
   court_legitimacy is the operating court's legitimacy
   in the town (0 if none).  Stronger oversight lowers
   detection only through the (1 - oversight) term;
   media, courts, and grievance raise it — all existing
   systems, documented here.  On detection the decision
   enters investigation for INVESTIGATION_DAYS days;
   only then is the consequence applied, so detection
   is not an instant punishment.

4. Consequences that change real state.  On conviction
   (investigation complete): a fine of 2x the payment
   (the courts layer's white-collar multiple) is paid
   from the holder's benefit ledger into the authority
   government's treasury (gov.add_revenue, so the
   government balance still reconciles); if the benefit
   ledger holds less than the fine, the shortfall is
   recorded as unpaid, never taken from elsewhere —
   the holder has no other cash account.  The holder is
   sanctioned: holder influence -0.20, holder approval
   -0.30, authority government trust -0.15 (all
   clamped at 0), which genuinely changes later routed
   permit scoring (holder_term) and the policy
   privatisation trigger.  The sanctioned authority
   cannot be bribed again for SANCTION_COOLDOWN days.
   A decision's holder is the government holder read
   at formation (town holder for permits/utilities,
   county holder for tax waivers) — never a hardcoded
   name.

LIMITATIONS, STATED PLAINLY
----------------------------
- The holder benefit ledger is this layer's account:
  backbone office-holders have no cash account, so a
  benefit ledger is created here rather than pretending
  a family or government treasury received the payment.
  Fines are paid from that ledger into a government
  treasury; unpaid fine shortfalls are reported, not
  hidden by taking cash from a company or treasury.
- One new decision per town per day, 5-day cooldown
  per town, one sanction cooldown per authority.
- Permit flips use the backbone reapply path, so a
  flipped permit still faces backbone scoring, backlog
  review time, and site construction; a flip is not a
  guaranteed site.
- Tax waivers waive corporate tax only, for one
  backbone day, and only if tax is actually due.
- No real LLM call, no voting, no second country, no
  god-mode, no rollback, no ageing, no hardcoded ethnic
  identities, family names, company names, or corrupt-
  actor names.  Deterministic draws use hashlib.md5,
  never Python hash().
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from world_sim.expansion import ExpansionWorld
from world_sim.governments import TOWN_COUNTY
from world_sim.services import TOWNS

# Payer kinds that balance-check their cash exactly in their
# own layer (same boundary the media layer uses for
# advertisers): never chosen as bribe payers, because a
# post-backbone deduction would land after their last
# snapshot and break their exact balance equation.
EXCLUDED_PAYER_KINDS = frozenset({
    "insurance", "transport", "accommodation",
    "property_management", "real_estate_broker", "media",
})

DECISION_TYPES = ("permit_flip", "utility_privatisation", "tax_waiver")
FORMATION_COOLDOWN_DAYS = 5
SANCTION_COOLDOWN_DAYS = 30
INVESTIGATION_DAYS = 3
PAYMENT_MIN = 20.0
PAYMENT_MAX = 75.0
PAYMENT_SHARE = 0.15
CORRUPT_APPEAL_BONUS = 0.30
FINE_MULTIPLE = 2.0
WAIVER_EXPIRY_DAYS = 3
PRIVATE_MARKUP = 1.20


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def md5_draw(key: str) -> float:
    """Deterministic draw in [0, 1) from a key string."""
    return (int(hashlib.md5(key.encode()).hexdigest(), 16) % 10000) / 10000.0


@dataclass
class CorruptDecision:
    decision_id: str
    day: int
    town: str
    kind: str  # permit_flip | utility_privatisation | tax_waiver
    payer_company_id: str
    payer_name: str
    authority_id: str
    holder_name: str
    payment: float = 0.0
    payer_cash_before: float = 0.0
    payer_cash_after: float = 0.0
    status: str = "active"  # active | detected | convicted | undetected
    detected_day: Optional[int] = None
    investigation_days_remaining: int = 0
    convicted_day: Optional[int] = None
    fine_due: float = 0.0
    fine_paid: float = 0.0
    fine_unpaid: float = 0.0
    outcome_changed: bool = False
    outcome_detail: str = ""
    # permit_flip tracking
    source_permit_id: str = ""
    new_permit_id: str = ""
    # utility tracking
    utility_kind: str = ""
    utility_billed_at_flip: float = 0.0
    # tax waiver tracking
    waived_amount: float = 0.0
    waiver_expires_day: Optional[int] = None
    detection_probability: float = 0.0


class CorruptionWorld:
    """ExpansionWorld + corruption: payments, decisions,
    detection, and consequences, all reconciled."""

    def __init__(self, seed: int = 20261024, countries=None):
        self.seed = seed
        self.day = 0
        self.exp = ExpansionWorld(seed=seed, countries=countries)
        self.media = self.exp.media
        self.trans = self.exp.trans
        self.prop = self.exp.prop
        self.ins = self.exp.ins
        self.housing = self.exp.housing
        self.fam = self.exp.fam
        self.comp = self.exp.comp
        self.cw = self.exp.cw
        self.svc = self.exp.svc
        self.gov = self.exp.gov
        self.inst = self.exp.inst
        self.registry = self.exp.registry
        self.families = self.exp.families
        self.events: List[str] = []
        # GRIEVANCE-TRUTH AUDIT: fallback flags (G8 trust, G6 grievance).
        self.trust_fallback_used: bool = False
        self.grievance_fallback_used: bool = False
        self.grievance_fallback_towns: List[str] = []
        self.decisions: List[CorruptDecision] = []
        self._counter = 0
        self._last_decision_day: Dict[str, int] = {}
        self._sanctioned_until: Dict[str, int] = {}
        self._decisions_by_town: Dict[str, int] = {t: 0 for t in TOWNS}
        self._used_permit_ids: set = set()
        self._corrupt_privatised: set = set()  # (town, utility kind)
        self.benefit_ledger: Dict[str, float] = {}  # authority_id -> held
        self.payments_total: float = 0.0
        self.fines_paid_total: float = 0.0
        self.fines_unpaid_total: float = 0.0
        self.waived_total: float = 0.0
        self.gov_fine_revenue: Dict[str, float] = {}
        self._first_events: set = set()

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter:04d}"

    def _event_once(self, key: str, text: str) -> None:
        if key not in self._first_events:
            self._first_events.add(key)
            self.events.append(text)

    # -- helpers ------------------------------------------------------
    def _town_gov_id(self, town: str) -> str:
        return f"town_{town.lower()}"

    def _authority_gov(self, town: str, kind: str):
        if kind == "tax_waiver":
            return self.gov.governments.get(TOWN_COUNTY[town])
        return self.gov.governments.get(self._town_gov_id(town))

    def _authority_trust(self, town: str, kind: str) -> float:
        # GRIEVANCE-TRUTH AUDIT (D8 step 4, G8): the 0.60
        # fallback is legitimate -- it IS the seeded trust
        # value for both authority kinds -- but it is now
        # labelled (trust_fallback_used), and FIREWALLED from
        # the scar machinery: this function only READS, it
        # never writes a Government.trust field, and a missing
        # government never acquires a scar record through it.
        gov = self._authority_gov(town, kind)
        if gov is None:
            self.trust_fallback_used = True
        gov_trust = gov.trust if gov is not None else 0.60
        cw_auth = self.cw.authorities.get(town)
        if cw_auth is None:
            self.trust_fallback_used = True
        cw_trust = cw_auth.trust if cw_auth is not None else 0.60
        return (gov_trust + cw_trust) / 2.0

    def _media_credibility(self, town: str) -> float:
        for m in self.media.companies:
            if m.town == town and m.status in ("operating", "distressed"):
                return m.credibility
        return 0.0

    def _court_legitimacy(self, town: str) -> float:
        for c in self.comp.courts:
            if getattr(c, "town", None) == town and c.status == "operating":
                return c.legitimacy
        return 0.0

    def _detection_probability(self, town: str, kind: str) -> float:
        oversight = self._authority_trust(town, kind)
        try:
            grievance = self.gov.town_grievance(town)
        except Exception:
            # GRIEVANCE-TRUTH AUDIT: 0.0 fallback, now labelled.
            self.grievance_fallback_used = True
            towns = getattr(self, "grievance_fallback_towns", None)
            if towns is None:
                towns = []
                self.grievance_fallback_towns = towns
            if town not in towns:
                towns.append(town)
            grievance = 0.0
        p = (0.03 + 0.12 * (1.0 - oversight)
             + 0.08 * self._media_credibility(town)
             + 0.05 * self._court_legitimacy(town)
             + 0.04 * grievance)
        return clamp(p, 0.03, 0.40)

    # Kinds levied daily through CompaniesWorld._levy_taxes,
    # hence the only kinds a corporate-tax waiver can bite on.
    TAXED_PAYER_KINDS = frozenset({"construction", "service"})

    def _payer_for(self, town: str, kind: str = "") -> Optional[object]:
        if kind == "tax_waiver":
            kinds = self.TAXED_PAYER_KINDS
        else:
            kinds = None
        cands = [c for c in self.registry.companies.values()
                 if c.town == town and c.status == "operating"
                 and c.kind not in EXCLUDED_PAYER_KINDS
                 and (kinds is None or c.kind in kinds)
                 and c.cash >= PAYMENT_MIN]
        if not cands:
            return None
        cands.sort(key=lambda c: (-c.cash, c.entity_id))
        return cands[0]

    def _payment_for(self, payer) -> float:
        return clamp(PAYMENT_SHARE * payer.cash, PAYMENT_MIN, PAYMENT_MAX)

    # -- decision formation -------------------------------------------
    def _eligible_permit(self, town: str):
        """A denied permit, cooldown met, not already used, whose
        reapplication the backbone will accept (tried in order,
        most recently denied first)."""
        denied = [p for p in self.cw.permits
                  if p.town == town and p.status == "denied"
                  and p.entity_id not in self._used_permit_ids
                  and p.denied_day is not None
                  and self.day >= p.denied_day + 5]
        denied.sort(key=lambda p: (-(p.denied_day or 0), p.entity_id))
        for cand in denied[:10]:
            # Reapply is only attempted at formation time if it
            # would succeed; a None return means the backbone
            # backlog cap for that output/kind is hit, so try
            # the next candidate.  The successful reapplication
            # is the one recorded; failed attempts create no
            # permit (see _apply_for_permit: None on cap).
            new = self.cw.reapply_permit(cand.entity_id)
            if new is not None:
                return cand, new
        return None, None

    def _backlog_discretion(self, authority) -> float:
        """Discretion from one authority's queue: queued staff-days
        as a fraction of 3x its daily capacity (the stagnation
        line), capped at 0.10; zero capacity with a non-empty queue
        is the full 0.10. Read via getattr so pre-capacity
        checkpoints and standalone layers without a governments
        queue still run (discretion 0.0 there).
        """
        if authority is None:
            return 0.0
        queue_cost = sum(float(getattr(i, "cost", 0.0))
                         for i in getattr(authority, "queue", []) or [])
        if queue_cost <= 0:
            return 0.0
        cap = float(getattr(authority, "staff", 0.0))
        if cap <= 0:
            return 0.10
        return min(0.10, queue_cost / (3.0 * cap) * 0.10)

    def _try_form(self, town: str) -> None:
        if self.day - self._last_decision_day.get(town, -99) < FORMATION_COOLDOWN_DAYS:
            return
        # Rotation: cycle the three decision types per town so
        # no single type dominates the run.
        idx = self._decisions_by_town.get(town, 0)
        order = [DECISION_TYPES[(idx + k) % len(DECISION_TYPES)]
                 for k in range(len(DECISION_TYPES))]
        # Formation probability from authority trust (all kinds
        # share the town's discretion climate, documented).
        trust = self._authority_trust(town, "permit_flip")
        # Bureaucratic discretion (D8 step 7, design §3.1/§6 B6):
        # a backlogged authority's discretion feeds corruption
        # FORMATION — it never buys queue position. The cap rises
        # 0.40 -> 0.50 so discretion is load-bearing at the top of
        # the range, stated here and in the vault.
        authority = self._authority_gov(town, "permit_flip")
        discretion = self._backlog_discretion(authority)
        p_form = clamp(0.10 + 0.50 * (1.0 - trust) + discretion, 0.05, 0.50)
        if md5_draw(f"corrupt-form|{town}|{self.day}") >= p_form:
            return
        for kind in order:
            authority = self._authority_gov(town, kind)
            if authority is None:
                continue
            if self.day < self._sanctioned_until.get(authority.entity_id, 0):
                continue
            payer = self._payer_for(town, kind)
            if payer is None:
                continue
            made = self._make_decision(town, kind, payer, authority)
            if made is not None:
                self._last_decision_day[town] = self.day
                self._decisions_by_town[town] = self._decisions_by_town.get(town, 0) + 1
                return

    def _make_decision(self, town: str, kind: str, payer, authority) -> Optional[CorruptDecision]:
        payment = self._payment_for(payer)
        if payer.cash < payment:
            return None
        dec = CorruptDecision(
            decision_id=self._next_id("corrupt"),
            day=self.day, town=town, kind=kind,
            payer_company_id=payer.entity_id, payer_name=payer.name,
            authority_id=authority.entity_id,
            holder_name=authority.holder.name,
            payment=payment, payer_cash_before=payer.cash,
            detection_probability=self._detection_probability(town, kind))
        if kind == "permit_flip":
            source, new = self._eligible_permit(town)
            if source is None or new is None:
                return None
            new.appeal_bonus = CORRUPT_APPEAL_BONUS
            dec.source_permit_id = source.entity_id
            dec.new_permit_id = new.entity_id
            dec.outcome_detail = (f"denied permit {source.entity_id} "
                                  f"({source.output}) re-filed as {new.entity_id} "
                                  f"with corrupt appeal bonus {CORRUPT_APPEAL_BONUS:.2f}")
            self._used_permit_ids.add(source.entity_id)
        elif kind == "utility_privatisation":
            utils = [u for u in self.comp.utilities
                     if u.town == town and u.status == "operating"
                     and u.ownership == "public"
                     and (town, u.kind) not in self._corrupt_privatised]
            if not utils:
                return None
            utils.sort(key=lambda u: u.kind)
            util = utils[0]
            util.ownership = "private"
            util.privatised_day = self.day
            util.price_multiplier = PRIVATE_MARKUP
            dec.utility_kind = util.kind
            dec.utility_billed_at_flip = util.billed_total
            dec.outcome_changed = True
            dec.outcome_detail = (f"{util.kind} utility in {town} privatised "
                                  f"by payment (price x{PRIVATE_MARKUP:.2f} from "
                                  f"next billing); billed at flip "
                                  f"${util.billed_total:,.2f}")
            self._corrupt_privatised.add((town, util.kind))
        elif kind == "tax_waiver":
            dec.waiver_expires_day = self.day + WAIVER_EXPIRY_DAYS
            dec.outcome_detail = "corporate tax waiver set for next backbone day"
        else:
            return None
        # The payment itself: real transfer, recorded before/after.
        payer.cash -= payment
        dec.payer_cash_after = payer.cash
        self.payments_total += payment
        self.benefit_ledger[authority.entity_id] = (
            self.benefit_ledger.get(authority.entity_id, 0.0) + payment)
        if kind == "tax_waiver":
            # Waiver applies to the NEXT backbone day's levy.
            try:
                self.comp.corruption_tax_waivers.add(payer.entity_id)
            except AttributeError:
                self.comp.corruption_tax_waivers = {payer.entity_id}
        self.decisions.append(dec)
        self.events.append(
            f"day {self.day}: CORRUPT DECISION ({kind}) in {town}: "
            f"{payer.name} paid ${payment:,.2f} to holder "
            f"{authority.holder.name} ({authority.name}); "
            f"payer cash ${dec.payer_cash_before:,.2f} -> "
            f"${dec.payer_cash_after:,.2f}. {dec.outcome_detail}")
        return dec

    # -- detection and consequences ------------------------------------
    def _step_investigations(self) -> None:
        for dec in list(self.decisions):
            if dec.status == "active":
                if self.day <= dec.day:
                    continue
                p = self._detection_probability(dec.town, dec.kind)
                dec.detection_probability = p
                if md5_draw(f"corrupt-detect|{dec.decision_id}|{self.day}") < p:
                    dec.status = "detected"
                    dec.detected_day = self.day
                    dec.investigation_days_remaining = INVESTIGATION_DAYS
                    self.events.append(
                        f"day {self.day}: CORRUPTION DETECTED in {dec.town}: "
                        f"{dec.kind} decision {dec.decision_id} "
                        f"(payment ${dec.payment:,.2f}, holder "
                        f"{dec.holder_name}); investigation "
                        f"{INVESTIGATION_DAYS} days")
            elif dec.status == "detected":
                dec.investigation_days_remaining -= 1
                if dec.investigation_days_remaining <= 0:
                    self._convict(dec)

    def _convict(self, dec: CorruptDecision) -> None:
        dec.status = "convicted"
        dec.convicted_day = self.day
        dec.fine_due = FINE_MULTIPLE * dec.payment
        held = self.benefit_ledger.get(dec.authority_id, 0.0)
        dec.fine_paid = min(dec.fine_due, max(0.0, held))
        dec.fine_unpaid = dec.fine_due - dec.fine_paid
        self.benefit_ledger[dec.authority_id] = held - dec.fine_paid
        self.fines_paid_total += dec.fine_paid
        self.fines_unpaid_total += dec.fine_unpaid
        gov = self.gov.governments.get(dec.authority_id)
        # D16 unification, split: fine REVENUE stays pot-capped
        # (only paid fines reach the treasury); the SANCTION is
        # unconditional on conviction, regardless of fine_paid —
        # a conviction against an empty benefit pot previously
        # imposed no sanction at all. The bribery-eligibility
        # cooldown below and the trust cooldown in record_sanction
        # are both day + 30 and are set together, so the two clocks
        # agree by construction.
        if gov is not None and dec.fine_paid > 0:
            gov.add_revenue(dec.fine_paid)
            self.gov_fine_revenue[dec.authority_id] = (
                self.gov_fine_revenue.get(dec.authority_id, 0.0) + dec.fine_paid)
        if gov is not None:
            gov.holder.influence = max(0.0, gov.holder.influence - 0.20)
            gov.holder.approval = max(0.0, gov.holder.approval - 0.30)
            gov.record_sanction(self.day, dec.holder_name, dec.fine_unpaid)
            self._sanctioned_until[dec.authority_id] = self.day + SANCTION_COOLDOWN_DAYS
        self.events.append(
            f"day {self.day}: CORRUPTION CONVICTION in {dec.town}: "
            f"{dec.kind} decision {dec.decision_id}: fine due "
            f"${dec.fine_due:,.2f}, paid ${dec.fine_paid:,.2f} "
            f"from holder benefit ledger to {gov.name if gov is not None else dec.authority_id} "
            f"treasury, unpaid ${dec.fine_unpaid:,.2f}; holder "
            f"{dec.holder_name} sanctioned unconditionally "
            f"(influence/approval/trust cut, scar recorded)")

    # -- outcome tracking ----------------------------------------------
    def _track_outcomes(self) -> None:
        # Permit flips: did the corrupt reapplication approve?
        permits_by_id = {p.entity_id: p for p in self.cw.permits}
        for dec in self.decisions:
            if dec.kind == "permit_flip" and dec.new_permit_id in permits_by_id:
                new = permits_by_id[dec.new_permit_id]
                if new.status in ("approved", "approved_with_conditions") and not dec.outcome_changed:
                    dec.outcome_changed = True
                    dec.outcome_detail += (f"; corrupt reapplication APPROVED "
                                           f"on day {self.day} (was denied)")
                    self.events.append(
                        f"day {self.day}: corrupt permit flip SUCCEEDED in "
                        f"{dec.town}: {dec.new_permit_id} approved "
                        f"(source {dec.source_permit_id} was denied)")
                elif new.status == "denied" and not dec.outcome_changed:
                    dec.outcome_detail = (f"corrupt reapplication {dec.new_permit_id} "
                                          f"denied again on day {self.day}; "
                                          f"payment not refunded")
        # Tax waivers: read what the backbone hook recorded, then
        # clear it so a later day's levy is never double-counted.
        waived = getattr(self.comp, "corruption_tax_waived", {}) or {}
        for dec in self.decisions:
            if dec.kind == "tax_waiver" and dec.payer_company_id in waived:
                amt = waived.pop(dec.payer_company_id, 0.0)
                if amt > 0 and dec.waived_amount == 0.0:
                    dec.waived_amount = amt
                    dec.outcome_changed = True
                    dec.outcome_detail = (f"corporate tax waived "
                                          f"${amt:,.2f} on day {self.day}; "
                                          f"government revenue lost by that amount")
                    self.waived_total += amt
                    self.events.append(
                        f"day {self.day}: corrupt tax waiver REALISED in "
                        f"{dec.town}: {dec.payer_name} tax waived "
                        f"${amt:,.2f}")
        # Expire unused waivers.
        for dec in self.decisions:
            if (dec.kind == "tax_waiver" and not dec.outcome_changed
                    and dec.waiver_expires_day is not None
                    and self.day >= dec.waiver_expires_day):
                try:
                    self.comp.corruption_tax_waivers.discard(dec.payer_company_id)
                except Exception:
                    pass
                dec.waiver_expires_day = None
                dec.outcome_detail = ("tax waiver expired unused (no "
                                      "corporate tax due in window); "
                                      "payment not refunded")

    def _step_corruption(self) -> None:
        self._step_investigations()
        self._track_outcomes()
        for town in sorted(TOWNS):
            self._try_form(town)

    # -- one day --------------------------------------------------------
    def step(self) -> None:
        self.day = self.exp.day + 1
        self.exp.step()
        self.day = self.exp.day
        self._step_corruption()

    def run(self, days: int) -> "CorruptionWorld":
        for _ in range(days):
            self.step()
        return self

    # -- reporting helpers ----------------------------------------------
    def decisions_by_kind(self) -> Dict[str, List[CorruptDecision]]:
        out: Dict[str, List[CorruptDecision]] = {k: [] for k in DECISION_TYPES}
        for dec in self.decisions:
            out[dec.kind].append(dec)
        return out

    def policy_privatised_utilities(self):
        """Utilities privatised by the policy proxy, i.e. NOT in
        this layer's corrupt-privatisation set."""
        out = []
        for u in self.comp.utilities:
            if u.ownership == "private" and (u.town, u.kind) not in self._corrupt_privatised:
                out.append(u)
        return out

    # -- validation ------------------------------------------------------
    def validate(self):
        checks: List[str] = []
        gaps: List[str] = []
        passed, base_checks, base_gaps = self.exp.validate()
        checks.extend(base_checks)
        gaps.extend(base_gaps)
        # Payment identity: payments = benefits held + fines paid.
        held = sum(self.benefit_ledger.values())
        if abs(self.payments_total - (held + self.fines_paid_total)) > 1.0:
            gaps.append(f"corruption payments do not reconcile: payments "
                        f"${self.payments_total:,.2f} != held ${held:,.2f} "
                        f"+ fines paid ${self.fines_paid_total:,.2f}")
        else:
            checks.append(f"corruption payments reconcile: ${self.payments_total:,.2f} "
                          f"= held ${held:,.2f} + fines paid ${self.fines_paid_total:,.2f} "
                          f"(unpaid fines ${self.fines_unpaid_total:,.2f} separate)")
        # Payer deductions reconcile with payments.
        deducted = sum(d.payer_cash_before - d.payer_cash_after for d in self.decisions)
        if abs(deducted - self.payments_total) > 1.0:
            gaps.append(f"payer deductions do not reconcile: deducted "
                        f"${deducted:,.2f} != payments ${self.payments_total:,.2f}")
        else:
            checks.append(f"payer deductions reconcile: ${deducted:,.2f} "
                          f"across {len(self.decisions)} decisions")
        # Government fine revenue matches decisions.
        fine_sum = sum(d.fine_paid for d in self.decisions)
        if abs(fine_sum - self.fines_paid_total) > 1.0:
            gaps.append("government fine revenue does not match decisions")
        else:
            checks.append(f"government fine revenue: ${fine_sum:,.2f} "
                          f"from {sum(1 for d in self.decisions if d.status == 'convicted')} convictions")
        # Waived tax matches decisions.
        waived_sum = sum(d.waived_amount for d in self.decisions)
        if abs(waived_sum - self.waived_total) > 1.0:
            gaps.append("waived tax does not match decisions")
        else:
            checks.append(f"waived corporate tax: ${waived_sum:,.2f}")
        # Corrupt-privatised utilities are private at x1.20.
        for (town, kind) in self._corrupt_privatised:
            utils = [u for u in self.comp.utilities if u.town == town and u.kind == kind]
            if not utils or utils[0].ownership != "private" or abs(utils[0].price_multiplier - PRIVATE_MARKUP) > 1e-9:
                gaps.append(f"corrupt-privatised utility {town} {kind} is not private at x1.20")
        # Permit flip new permits exist.
        permits_by_id = {p.entity_id: p for p in self.cw.permits}
        for dec in self.decisions:
            if dec.kind == "permit_flip" and dec.new_permit_id not in permits_by_id:
                gaps.append(f"permit flip {dec.decision_id}: new permit missing")
        checks.append(f"corrupt decisions: {len(self.decisions)} "
                      f"({', '.join(f'{k} {len(v)}' for k, v in self.decisions_by_kind().items())}); "
                      f"outcome-changed {sum(1 for d in self.decisions if d.outcome_changed)}; "
                      f"detected {sum(1 for d in self.decisions if d.status in ('detected', 'convicted'))}; "
                      f"convicted {sum(1 for d in self.decisions if d.status == 'convicted')}")
        return len(gaps) == 0, checks, gaps

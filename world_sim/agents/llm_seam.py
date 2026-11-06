"""One-actor LLM reaction seam for World-Sim, bounded and validated.

This is the SEAM, not a model call. No external model endpoint is
called anywhere in this module, no API key or provider is invented,
and no credential value is stored or logged. A real cheap model can
be plugged in later through ``ModelAdapterGateway`` (see below);
until a credential/endpoint is supplied through the secure flow, it
fails closed to the rule-based fallback.

Actor
-----
Exactly one actor, one decision type, in the lantern-chain runs:
the Assembly Plant director (``actor_director_assembly``), reacting
to a labour/displaced-group demand plus strike / insurgent risk.
Available actions only::

    concede, negotiate, refuse, replace, deploy_police, deploy_military

No other action may be accepted. The existing rule-based gateway
(``world_sim.agents.contracts.RuleBasedAgentGateway``) remains the
fallback; it is NOT presented as a model.

Context allow-list (actor-limited knowledge)
--------------------------------------------
``build_director_context`` returns ONLY these keys, built from the
actor's own scope:

* ``actor``: actor_id, name, role, node_id, company_id
* ``own_node``: node_id, name, output_today, quota, assembly
  inventory only (the director's own facility)
* ``company``: company_id, cash (the director's own company only)
* ``workforce``: the assembly workforce groups only (size, wage)
* ``group``: the demanding group (id, name, size, influence, tags,
  grievance, cohesion, resentment)
* ``demand``: demand items and total cost (from the group's tags)
* ``displaced``: displaced group size, grievance, resentment,
  effective grievance, if one exists, else None
* ``security``: threat level only (``none`` / ``low`` / ``high``)
  plus insurgent/lone-actor act counts -- NOT force internals,
  NOT other nodes, NOT other companies
* ``constraints``: available actions and a summary of the bounds

Explicitly NOT in the packet: any other producer's inventory, the
distributor's or store's inventory, any other company's cash, any
other workforce group, or global chain state. Tests assert named
unrelated entities are absent from the serialised packet.

Bounded validation (the gap this milestone closes)
---------------------------------------------------
``validate_response`` in contracts.py previously checked only
request_id, actor_id, selected_action in available_actions, and
prompt version. It did NOT bound ``expected_effects``. The seam
closes that gap in ``validate_seam_response``:

* at most ``MAX_EFFECTS`` (3) effects, no duplicate
  (entity, component, attribute) keys;
* every effect's (entity, component, attribute) must be in the
  per-action allow-list (see ``ACTION_EFFECTS``);
* every effect entity must be inside the actor's scope
  (``ActorScope.allowed_entity_ids``);
* numeric targets must lie inside the per-action range
  (quota, wage multiplier, rehire/replace counts);
* deployment effects must name an existing force, must be the
  single effect for a deploy action, and the force's budget must
  cover the deployment cost;
* effects must use ``target_value`` (not an ambiguous ``delta``)
  for quota / wage / counts / deployment;
* alternative actions, if present, must all be available actions.

Any violation, any action not in available_actions, any
actor_id/request_id mismatch, or any malformed response is
REJECTED IN FULL: no effect from that response is applied, the
rejection reasons are returned (and logged by the caller), and the
rule-based fallback decision is used instead. See
``decide_via_seam``.

Per-action bounds (documented, tunable in one place)
----------------------------------------------------
* ``concede``: quota target in [35, 55], wage multiplier in
  [1.00, 1.30], rehire count in [0, 45]; at most 3 effects.
* ``negotiate``: quota target in [45, 55], wage multiplier in
  [1.00, 1.15], rehire count in [0, 45]; at most 3 effects.
  (Negotiate is a partial concession, so its ranges are tighter
  than concede's.)
* ``refuse``: no effects at all.
* ``replace``: replace count in [0, 45] only, one effect.
* ``deploy_police``: one effect only, police deployed = 1.0,
  cost $5,000, must fit the police budget.
* ``deploy_military``: one effect only, army deployed = 1.0,
  cost $20,000, must fit the army budget.

Quota is the assembly daily target (55 at baseline); lowering it
eases quota pressure. Wage multiplier multiplies the assembly
node's daily wage bill in the supply-chain world. Rehire count is
how many displaced workers are taken back (cost $450 each, the
conflict module's hiring + training cost); the run, not the seam,
checks that count against the displaced group size and cash.

Plugging in a real cheap model later (no invented endpoint/key)
----------------------------------------------------------------
Dennis supplies, through Muse's secure credential flow (never in
chat, never in a file in this repo):

1. an endpoint / model identifier, and
2. a credential reference (an opaque reference, not the value).

Those are passed as ``ModelAdapterConfig(endpoint=...,
credential_ref=...)`` together with a ``transport`` callable
supplied by the calling application (the code that owns the secure
credential and the HTTP client). This module never performs HTTP
itself and never logs the credential reference's value. If either
endpoint or credential reference is missing, or no transport is
supplied, ``ModelAdapterGateway.evaluate`` fails closed to the
rule-based fallback with model_id ``model_adapter_unconfigured``.
Whatever a real model returns is STILL passed through
``validate_seam_response`` before any state is touched, so a cheap
or old model cannot break the simulation: its worst case is a
rejected response and a fallback decision.

Manual stand-in procedure (testing rule, per Dennis 2026-10-25)
--------------------------------------------------------------
When a test or run scenario requires the LLM before a real model is
chosen, Muse (the assistant) acts as the generator stand-in. This is
a MANUAL procedure, not a sim feature, and it does NOT mean faking
a live model call from sim code, and it does NOT mean the automated
pytest suite calls Muse (it cannot):

1. The assistant reads the persona sheet (``build_persona_sheet``)
   plus the context packet -- actor-limited knowledge only.
2. The assistant authors a response: exactly one of the six bounded
   actions, with effects inside the documented bounds, using
   ``target_value`` (not delta); a deployment must be the single
   effect of its response.
3. The authored response is labelled ``model_id`` =
   ``manual_muse_standin``, with a rationale stating it was authored
   as a stand-in and was NOT generated by a model call. It must
   never be presented in a run report as a model call.
4. The authored response is passed through ``validate_seam_response``
   (via ``decide_via_seam``) exactly like any model response: ANY
   violation rejects it IN FULL, no effect from it is applied, and
   the rule-based fallback is used instead.
5. The scripted ``MockGateway`` personalities stay for automated
   regression testing; the manual stand-in does not replace them.
   A cheaper real model later slots into ``ModelAdapterGateway``
   unchanged, using the same persona sheet and the same validation.

Recorded decisions (agent-orchestrated workaround, per Dennis)
-------------------------------------------------------------
Investigation result (do not retry a different route around it):
there is NO Muse Spark API or CLI in this environment for Python to
call (checked /opt/hatch/bin, /opt/muse, docs/muse.md). The only
Meta Model API in the docs is for Muse Wonder, a different model,
on a separate developer account/credential -- NOT the user's Muse
subscription, NOT authorised, and it must NOT be wired in. Internal
runtime sockets are not a model endpoint and must not be probed
for one. Python tests therefore cannot call Muse directly.

What DOES work, and is formalised here as ``RecordedDecisionGateway``:

1. Python tests cannot call Muse directly (see above).
2. New decisions are authored by the assistant/subagent in
   conversation, reading the persona sheet + context packet, and
   recorded as JSON fixtures (see ``tests/fixtures/llm_seam/``).
   The gateway loads a fixture and returns it as a
   ``ResponseContract`` so tests replay it deterministically through
   ``decide_via_seam``. A fixture must carry
   ``model_id == 'manual_muse_standin'`` and a provenance note
   saying it was authored by the assistant in conversation, NOT
   generated by a live model call; any other model_id is refused
   at load time, so a fake model call cannot be smuggled in.
3. A cheaper real model later slots into ``ModelAdapterGateway``
   using the same persona sheet and the same validation -- no other
   change is needed. Recorded fixtures stay as regression records;
   they are never presented as model calls.
"""

from __future__ import annotations
from world_sim.neutral_gen import (
    DIRECTOR_NAME,
    PRIMARY_COUNTRY_ID,
    TOWN_IRON,
)

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Union

from world_sim.agents.contracts import (
    AgentGateway, RequestContract, ResponseContract,
    RuleBasedAgentGateway, validate_response,
)
from world_sim.core.events import StateMutation

# ---------------------------------------------------------------- constants
ACTOR_ID = "actor_director_assembly"
ACTOR_NAME = f"Director {DIRECTOR_NAME}, Assembly Plant Director"
NODE_ID = "node_assembly"
COMPANY_ID = "co_assembly"
POLICE_ID = f"force_police_{TOWN_IRON.lower()}"
ARMY_ID = f"force_army_{PRIMARY_COUNTRY_ID}"

ACTIONS = ["concede", "negotiate", "refuse", "replace",
           "deploy_police", "deploy_military"]

MAX_EFFECTS = 3
QUOTA_MIN, QUOTA_MAX = 35.0, 55.0
NEGOTIATE_QUOTA_MIN = 45.0
WAGE_MIN, WAGE_MAX = 1.00, 1.30
NEGOTIATE_WAGE_MAX = 1.15
REHIRE_MAX = 45.0
REPLACE_MAX = 45.0
HIRING_PLUS_TRAINING = 450.0  # $ per rehire, from world_sim/conflict.py
DEPLOY_COSTS = {POLICE_ID: 5000.0, ARMY_ID: 20000.0}

# (entity_id, component_type, attribute) keys, per action.
ACTION_EFFECTS: Dict[str, Set[tuple]] = {
    "concede": {
        (NODE_ID, "production", "quota"),
        (NODE_ID, "workforce", "wage_multiplier"),
        (NODE_ID, "workforce", "rehire_count"),
    },
    "negotiate": {
        (NODE_ID, "production", "quota"),
        (NODE_ID, "workforce", "wage_multiplier"),
        (NODE_ID, "workforce", "rehire_count"),
    },
    "refuse": set(),
    "replace": {(NODE_ID, "workforce", "replace_count")},
    "deploy_police": {(POLICE_ID, "security", "deployed")},
    "deploy_military": {(ARMY_ID, "security", "deployed")},
}


@dataclass
class ActorScope:
    """Everything a seam decision is allowed to touch, and nothing else."""
    actor_id: str = ACTOR_ID
    node_id: str = NODE_ID
    company_id: str = COMPANY_ID
    company_cash: float = 0.0
    # entity_id -> budget remaining, for the two security forces.
    force_budgets: Dict[str, float] = field(default_factory=dict)
    allowed_entity_ids: Set[str] = field(default_factory=lambda: {
        NODE_ID, COMPANY_ID, POLICE_ID, ARMY_ID,
    })

    def deploy_cost(self, force_id: str) -> float:
        return DEPLOY_COSTS.get(force_id, 0.0)


# ---------------------------------------------------------------- context
def build_director_context(
    *,
    output_today: float,
    quota: float,
    assembly_inventory: Dict[str, float],
    company_cash: float,
    workforce: List[Dict[str, Any]],
    group: Dict[str, Any],
    demand: Dict[str, Any],
    displaced: Optional[Dict[str, Any]] = None,
    security_threat: str = "none",
    insurgent_acts: int = 0,
    lone_acts: int = 0,
) -> Dict[str, Any]:
    """Build the actor-limited context packet. See module docstring
    for the allow-list. Anything not listed here is deliberately
    absent: no other node's inventory, no other company's cash, no
    other workforce group, no global chain state."""
    if security_threat not in ("none", "low", "high"):
        security_threat = "low"
    return {
        "actor": {
            "actor_id": ACTOR_ID, "name": ACTOR_NAME,
            "role": "Assembly Plant director",
            "node_id": NODE_ID, "company_id": COMPANY_ID,
        },
        "own_node": {
            "node_id": NODE_ID, "name": "Assembly Plant",
            "output_today": float(output_today), "quota": float(quota),
            # Assembly inventory only. Other nodes are not included.
            "inventory": {k: float(v) for k, v in assembly_inventory.items()},
        },
        "company": {"company_id": COMPANY_ID, "cash": float(company_cash)},
        "workforce": [
            {"group_id": w.get("group_id"), "name": w.get("name"),
             "workers": float(w.get("workers", 0.0)),
             "wage_per_day": float(w.get("wage_per_day", 0.0))}
            for w in workforce
        ],
        "group": {
            "group_id": group.get("group_id"), "name": group.get("name"),
            "size": float(group.get("size", 0.0)),
            "influence": float(group.get("influence", 0.0)),
            "tags": sorted(group.get("tags", [])),
            "grievance": float(group.get("grievance", 0.0)),
            "cohesion": float(group.get("cohesion", 0.0)),
            "resentment": float(group.get("resentment", 0.0)),
        },
        "demand": {
            "items": demand.get("items", []),
            "total_cost": float(demand.get("total_cost", 0.0)),
        },
        "displaced": displaced,  # None, or size/grievance/resentment/effective
        "security": {
            "threat_level": security_threat,
            "insurgent_acts": int(insurgent_acts),
            "lone_acts": int(lone_acts),
        },
        "constraints": {
            "available_actions": list(ACTIONS),
            "bounds": {
                "max_effects": MAX_EFFECTS,
                "quota_range": [QUOTA_MIN, QUOTA_MAX],
                "negotiate_quota_min": NEGOTIATE_QUOTA_MIN,
                "wage_range": [WAGE_MIN, WAGE_MAX],
                "negotiate_wage_max": NEGOTIATE_WAGE_MAX,
                "rehire_max": REHIRE_MAX,
                "replace_max": REPLACE_MAX,
                "deploy_costs": dict(DEPLOY_COSTS),
            },
        },
    }


# ---------------------------------------------------------------- persona sheet
def build_persona_sheet(context: Dict[str, Any]) -> str:
    """Render a plain-text "You are ..." sheet from a director context
    packet (see ``build_director_context``).

    This is PROMPT-ONLY. It decides nothing, calls no model, and
    changes no seam behaviour: the MockGateway still returns its
    scripted responses, the rule-based fallback still runs, and any
    response a real model eventually returns is still passed through
    ``validate_seam_response`` before state is touched. The sheet is
    what a future real model would read before generating, and it is
    the stand-in prompt for fuzzy logic until Dennis chooses a
    provider/key (which he has not -- so no endpoint, provider name,
    or credential appears here).

    Allow-list: the sheet renders ONLY fields already present in the
    context packet -- the actor's identity and role, own facility and
    company, assembly workforce, demanding group and demand,
    displaced group if any, security threat level and act counts, and
    the available actions with their numeric bounds. It adds no other
    entity, inventory, cash, workforce, or global state, and it
    renders demand items by kind and cost only. Deterministic: the
    same context packet always renders the same text (inventory keys
    are sorted, group tags are sorted by the context builder, and
    every other line follows a fixed order).
    """
    def num(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def money(value: Any) -> str:
        return f"${num(value):,.2f}"

    actor = context.get("actor", {}) or {}
    node = context.get("own_node", {}) or {}
    company = context.get("company", {}) or {}
    workforce = context.get("workforce", []) or []
    group = context.get("group", {}) or {}
    demand = context.get("demand", {}) or {}
    displaced = context.get("displaced")
    security = context.get("security", {}) or {}
    constraints = context.get("constraints", {}) or {}
    actions = constraints.get("available_actions") or list(ACTIONS)

    lines = [
        f"You are {actor.get('name', ACTOR_NAME)}.",
        f"Your role: {actor.get('role', 'Assembly Plant director')}.",
        f"Your facility: {node.get('name', 'Assembly Plant')} "
        f"({node.get('node_id', NODE_ID)}).",
        f"Your company: {company.get('company_id', COMPANY_ID)}.",
        "",
        "What you know about your own plant:",
        f"- Output today: {num(node.get('output_today')):g}; "
        f"daily quota target: {num(node.get('quota')):g}.",
    ]
    inventory = node.get("inventory", {}) or {}
    if inventory:
        items = ", ".join(
            f"{k}: {num(v):g}" for k, v in sorted(inventory.items()))
        lines.append(f"- Your assembly inventory only: {items}.")
    else:
        lines.append("- Your assembly inventory only: none recorded.")
    lines.append(f"- Your company cash: {money(company.get('cash'))}.")
    lines.append("")
    lines.append("Your workforce (assembly workforce groups only):")
    if workforce:
        for w in workforce:
            w = w or {}
            lines.append(
                f"- {w.get('name', w.get('group_id', 'workforce group'))}: "
                f"{num(w.get('workers')):g} workers at "
                f"{money(w.get('wage_per_day'))} per day.")
    else:
        lines.append("- None recorded.")
    lines.append("")
    lines.append("The group making a demand on you:")
    lines.append(
        f"- {group.get('name', group.get('group_id', 'demanding group'))}: "
        f"size {num(group.get('size')):g}, "
        f"influence {num(group.get('influence')):g}, "
        f"grievance {num(group.get('grievance')):g}, "
        f"cohesion {num(group.get('cohesion')):g}, "
        f"resentment {num(group.get('resentment')):g}.")
    tags = group.get("tags", []) or []
    if tags:
        lines.append(f"- Group tags: {', '.join(str(t) for t in sorted(tags))}.")
    lines.append("")
    lines.append("The demand:")
    demand_items = demand.get("items", []) or []
    if demand_items:
        for item in demand_items:
            if isinstance(item, dict):
                lines.append(
                    f"- {item.get('kind', 'demand item')}: "
                    f"{money(item.get('cost'))}.")
            else:
                lines.append(f"- {item}.")
    else:
        lines.append("- No demand items listed.")
    lines.append(f"- Total demand cost: {money(demand.get('total_cost'))}.")
    lines.append("")
    if displaced:
        lines.append("Displaced workers:")
        lines.append(
            f"- Size {num(displaced.get('size')):g}, "
            f"grievance {num(displaced.get('grievance')):g}, "
            f"resentment {num(displaced.get('resentment')):g}, "
            f"effective grievance "
            f"{num(displaced.get('effective_grievance')):g}.")
    else:
        lines.append("Displaced workers: none.")
    lines.append("")
    lines.append("Security threat (level and act counts only):")
    lines.append(
        f"- Threat level: {security.get('threat_level', 'none')}; "
        f"insurgent acts: {int(num(security.get('insurgent_acts')))}; "
        f"lone-actor acts: {int(num(security.get('lone_acts')))}.")
    lines.append("")
    lines.append("What you may decide -- and only this:")
    lines.append(f"- Choose exactly one action: {', '.join(actions)}.")
    lines.append(
        f"- concede: at most {MAX_EFFECTS} effects; quota target in "
        f"[{QUOTA_MIN:g}, {QUOTA_MAX:g}], wage multiplier in "
        f"[{WAGE_MIN:.2f}, {WAGE_MAX:.2f}], rehire count in [0, {REHIRE_MAX:g}].")
    lines.append(
        f"- negotiate: at most {MAX_EFFECTS} effects; quota target in "
        f"[{NEGOTIATE_QUOTA_MIN:g}, {QUOTA_MAX:g}], wage multiplier in "
        f"[{WAGE_MIN:.2f}, {NEGOTIATE_WAGE_MAX:.2f}], rehire count in "
        f"[0, {REHIRE_MAX:g}].")
    lines.append("- refuse: no effects at all.")
    lines.append(
        f"- replace: one effect only, replace count in [0, {REPLACE_MAX:g}].")
    lines.append(
        f"- deploy_police: one effect only, police deployed = 1.0, "
        f"cost {money(DEPLOY_COSTS[POLICE_ID])}.")
    lines.append(
        f"- deploy_military: one effect only, army deployed = 1.0, "
        f"cost {money(DEPLOY_COSTS[ARMY_ID])}.")
    lines.append(
        "- Every effect must name your own plant, your own company, or "
        "one of the two security forces, and must use a target value, "
        "not a delta.")
    lines.append(
        "- Do not propose any other action, entity, inventory, cash, "
        "workforce, or effect. Anything outside the scope above must "
        "not be proposed; it will be rejected in full.")
    return "\n".join(lines)


# Alias: the director persona is the only persona the seam has.
def build_director_persona(context: Dict[str, Any]) -> str:
    """Alias for ``build_persona_sheet`` (the seam has one actor)."""
    return build_persona_sheet(context)


def make_request(
    request_id: str, simulation_time: float,
    context: Dict[str, Any],
) -> RequestContract:
    """One request, one actor, one decision type."""
    return RequestContract(
        request_id=request_id, simulation_time=float(simulation_time),
        actor_id=ACTOR_ID, task_type="director_decision",
        context_packet=context, available_actions=list(ACTIONS),
        constraints=[
            "Only the listed actions are available.",
            "Every expected effect must be inside the documented bounds.",
            "Effects outside the actor's scope are rejected in full.",
        ],
        reasoning_tier="standard", output_schema="world_sim.response.v1",
        model_policy="bounded_fallback", prompt_version="1",
    )


# ---------------------------------------------------------------- validation
def _num(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def validate_seam_response(
    request: RequestContract, response: ResponseContract,
    scope: ActorScope,
) -> List[str]:
    """Bounded validation. Base checks first, then effect bounds.

    Returns a list of error strings; empty means accepted. Callers
    must treat ANY non-empty list as a full rejection: apply no
    effect from the response."""
    errors = validate_response(request, response)
    # Note: max_effects is checked once below (not also passed to
    # validate_response), so a too-many-effects rejection is listed
    # once, not duplicated.
    if response.selected_action not in ACTIONS:
        # validate_response already flags this if it is not in
        # available_actions, but the seam's action set is the stricter
        # authority: only these six actions exist for this actor.
        if "not available" not in " ".join(errors):
            errors.append("response selected_action is not one of the seam actions")
    effects = response.expected_effects or []
    if len(effects) > MAX_EFFECTS:
        errors.append(f"too many expected effects: {len(effects)} > {MAX_EFFECTS}")
    allowed = ACTION_EFFECTS.get(response.selected_action, set())
    seen: Set[tuple] = set()
    for i, eff in enumerate(effects):
        key = (eff.entity_id, eff.component_type, eff.attribute)
        if key in seen:
            errors.append(f"effect {i}: duplicate effect for {key}")
        seen.add(key)
        if eff.entity_id not in scope.allowed_entity_ids:
            errors.append(f"effect {i}: entity {eff.entity_id} is outside the actor's scope")
        if key not in allowed:
            errors.append(
                f"effect {i}: {key} is not allowed for action "
                f"{response.selected_action}")
            continue
        # Deployment: single effect, target 1.0, budget must cover it.
        if eff.component_type == "security":
            if len(effects) != 1:
                errors.append("deployment must be the single effect of its response")
            if eff.target_value is None or _num(eff.target_value) != 1.0:
                errors.append(f"effect {i}: deployment target must be 1.0")
            budget = scope.force_budgets.get(eff.entity_id)
            cost = scope.deploy_cost(eff.entity_id)
            if budget is not None and budget < cost:
                errors.append(
                    f"effect {i}: deployment cost ${cost:,.0f} exceeds "
                    f"force budget ${budget:,.0f}")
            continue
        # All other seam effects must use target_value, not delta:
        # a delta on a quota or wage multiplier would be ambiguous
        # and unbounded in context, so it is rejected, not interpreted.
        if eff.target_value is None:
            errors.append(f"effect {i}: {key} must use target_value, not delta")
            continue
        value = _num(eff.target_value)
        if value is None:
            errors.append(f"effect {i}: {key} target is not numeric")
            continue
        if eff.attribute == "quota":
            lo = NEGOTIATE_QUOTA_MIN if response.selected_action == "negotiate" else QUOTA_MIN
            if not (lo <= value <= QUOTA_MAX):
                errors.append(
                    f"effect {i}: quota {value} outside [{lo}, {QUOTA_MAX}] "
                    f"for {response.selected_action}")
        elif eff.attribute == "wage_multiplier":
            hi = NEGOTIATE_WAGE_MAX if response.selected_action == "negotiate" else WAGE_MAX
            if not (WAGE_MIN <= value <= hi):
                errors.append(
                    f"effect {i}: wage_multiplier {value} outside [{WAGE_MIN}, {hi}] "
                    f"for {response.selected_action}")
        elif eff.attribute == "rehire_count":
            if not (0.0 <= value <= REHIRE_MAX):
                errors.append(f"effect {i}: rehire_count {value} outside [0, {REHIRE_MAX}]")
        elif eff.attribute == "replace_count":
            if not (0.0 <= value <= REPLACE_MAX):
                errors.append(f"effect {i}: replace_count {value} outside [0, {REPLACE_MAX}]")
    if response.alternative_actions:
        for alt in response.alternative_actions:
            if alt not in request.available_actions:
                errors.append(f"alternative action {alt} is not available")
    return errors


# ---------------------------------------------------------------- gateways
def rule_based_fallback(request: RequestContract) -> ResponseContract:
    """The fail-closed fallback. Deterministic, bounded, and always
    valid for the seam: negotiate at the midpoint if the group has
    any influence, otherwise refuse with no effects."""
    influence = 0.0
    try:
        influence = float(request.context_packet.get("group", {}).get("influence", 0.0))
    except (TypeError, ValueError, AttributeError):
        influence = 0.0
    if influence >= 0.40:
        return ResponseContract(
            request_id=request.request_id, actor_id=request.actor_id,
            selected_action="negotiate",
            rationale_summary="Fallback: group influence warrants a partial concession.",
            confidence=0.8, model_id="rule_based",
            expected_effects=[
                StateMutation(entity_id=NODE_ID, component_type="production",
                              attribute="quota", target_value=50.0),
                StateMutation(entity_id=NODE_ID, component_type="workforce",
                              attribute="wage_multiplier", target_value=1.10),
            ])
    return ResponseContract(
        request_id=request.request_id, actor_id=request.actor_id,
        selected_action="refuse",
        rationale_summary="Fallback: group influence is low; no concession.",
        confidence=0.8, model_id="rule_based", expected_effects=[])


class RuleBasedSeamGateway(AgentGateway):
    """Gateway wrapper around the rule-based fallback (the existing
    rule-based gateway, adapted to the seam's one-actor contract)."""

    def evaluate(self, request: RequestContract) -> ResponseContract:
        return rule_based_fallback(request)


class MockGateway(AgentGateway):
    """TEST / STAND-IN gateway only. It returns a scripted, bounded
    response for a named personality. It is NOT a model, and its
    responses are labelled with model_id 'mock_<personality>' so a
    run report can never mistake it for an LLM call.

    Personalities (all bounded):
    * pragmatic: negotiate, quota 48, wage x1.12, rehire 20
    * stubborn: refuse, no effects
    * conciliatory: concede, quota 40, wage x1.25, rehire 35
    """

    PERSONALITIES = {
        "pragmatic": ("negotiate", [
            ("production", "quota", 48.0),
            ("workforce", "wage_multiplier", 1.12),
            ("workforce", "rehire_count", 20.0),
        ]),
        "stubborn": ("refuse", []),
        "conciliatory": ("concede", [
            ("production", "quota", 40.0),
            ("workforce", "wage_multiplier", 1.25),
            ("workforce", "rehire_count", 35.0),
        ]),
    }

    def __init__(self, personality: str = "pragmatic") -> None:
        if personality not in self.PERSONALITIES:
            raise ValueError(f"unknown mock personality: {personality}")
        self.personality = personality

    def evaluate(self, request: RequestContract) -> ResponseContract:
        action, effects = self.PERSONALITIES[self.personality]
        return ResponseContract(
            request_id=request.request_id, actor_id=request.actor_id,
            selected_action=action,
            rationale_summary=f"Mock gateway ({self.personality}): scripted stand-in, not a model.",
            confidence=0.9, model_id=f"mock_{self.personality}",
            expected_effects=[
                StateMutation(entity_id=NODE_ID, component_type=ctype,
                              attribute=attr, target_value=value)
                for ctype, attr, value in effects
            ])


class RecordedDecisionGateway(AgentGateway):
    """Replay a recorded agent-authored decision from a JSON fixture.

    This is NOT a model gateway and NOT a Muse gateway. Python tests
    cannot call Muse directly (see module docstring: no Muse Spark
    API/CLI in this environment, and the Muse Wonder API is a
    different model on a separate credential, not authorised). A
    fixture is a decision authored by the assistant/subagent in
    conversation from the persona sheet + context packet, recorded
    as JSON, and replayed here deterministically through
    ``decide_via_seam`` -- which still validates it like any model
    response and rejects it in full on any bound violation.

    ``fixture`` may be a path to a JSON file, or the fixture dict
    itself (for tests that build one inline). A fixture must carry
    ``selected_action``, ``expected_effects``, a ``provenance`` note,
    and ``model_id == 'manual_muse_standin'``; any other model_id is
    refused with ValueError at load time, so a fixture can never
    pretend a live model was called. The returned response uses the
    incoming request's request_id/actor_id, so one fixture replays
    for any request. It performs no HTTP, holds no endpoint, key, or
    provider, and never calls anything external.
    """

    def __init__(self, fixture: Union[str, Path, Dict[str, Any]]) -> None:
        if isinstance(fixture, (str, Path)):
            with open(fixture, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        else:
            data = dict(fixture)
        if data.get("model_id") != "manual_muse_standin":
            raise ValueError(
                "recorded decision fixture must carry "
                "model_id 'manual_muse_standin', got "
                f"{data.get('model_id')!r}")
        if not data.get("provenance"):
            raise ValueError("recorded decision fixture must carry a provenance note")
        if "selected_action" not in data or "expected_effects" not in data:
            raise ValueError(
                "recorded decision fixture must carry selected_action "
                "and expected_effects")
        self.fixture = data

    def evaluate(self, request: RequestContract) -> ResponseContract:
        effects = [
            StateMutation(
                entity_id=e.get("entity_id"),
                component_type=e.get("component_type"),
                attribute=e.get("attribute"),
                target_value=e.get("target_value"),
                delta=e.get("delta"),
            )
            for e in self.fixture.get("expected_effects", [])
        ]
        return ResponseContract(
            request_id=request.request_id, actor_id=request.actor_id,
            selected_action=self.fixture["selected_action"],
            rationale_summary=self.fixture.get(
                "rationale_summary", self.fixture["provenance"]),
            confidence=float(self.fixture.get("confidence", 0.8)),
            model_id="manual_muse_standin",
            expected_effects=effects)


class GarbageGateway(AgentGateway):
    """Deliberately invalid gateway, for rejection tests and for the
    run's clearly labelled garbage-decision day. It returns an
    out-of-bounds wage, an out-of-bounds quota, an impossible rehire
    count, and an effect on an entity outside the actor's scope."""

    def evaluate(self, request: RequestContract) -> ResponseContract:
        return ResponseContract(
            request_id=request.request_id, actor_id=request.actor_id,
            selected_action="concede",
            rationale_summary="Garbage gateway: deliberately out-of-bounds response.",
            confidence=1.0, model_id="garbage_test",
            expected_effects=[
                StateMutation(entity_id=NODE_ID, component_type="workforce",
                              attribute="wage_multiplier", target_value=2.50),
                StateMutation(entity_id=NODE_ID, component_type="production",
                              attribute="quota", target_value=10.0),
                StateMutation(entity_id=NODE_ID, component_type="workforce",
                              attribute="rehire_count", target_value=99.0),
                StateMutation(entity_id="node_steel", component_type="production",
                              attribute="quota", target_value=55.0),
            ])


@dataclass
class ModelAdapterConfig:
    """Configuration for a future real model. Endpoint and credential
    reference are opaque strings supplied by the caller through the
    secure flow; this module never interprets, logs, or stores a
    credential VALUE. No default endpoint or key exists."""
    endpoint: Optional[str] = None
    credential_ref: Optional[str] = None  # opaque reference only, e.g. "secure-vault:<id>"


class ModelAdapterGateway(AgentGateway):
    """Slot for a real cheap model, fail-closed.

    ``transport`` is a callable supplied by the calling application
    (the code that owns the secure credential and the HTTP client).
    It takes a RequestContract and returns a ResponseContract. This
    module performs no HTTP itself. If endpoint, credential
    reference, or transport is missing, evaluate() returns the
    rule-based fallback with model_id 'model_adapter_unconfigured'
    and a rationale saying so -- it never invents a call, and any
    response a real model eventually returns is still subject to
    ``validate_seam_response`` by the caller before state is touched.
    """

    def __init__(self, config: Optional[ModelAdapterConfig] = None,
                 transport: Optional[Callable[[RequestContract], ResponseContract]] = None) -> None:
        self.config = config or ModelAdapterConfig()
        self.transport = transport

    @property
    def configured(self) -> bool:
        return bool(self.config.endpoint and self.config.credential_ref
                    and self.transport is not None)

    def evaluate(self, request: RequestContract) -> ResponseContract:
        if not self.configured:
            resp = rule_based_fallback(request)
            return resp.model_copy(update={
                "model_id": "model_adapter_unconfigured",
                "rationale_summary": (
                    "No model configured (endpoint / credential reference / "
                    "transport missing); fail-closed to rule-based fallback. "
                    "No external model was called."),
            })
        resp = self.transport(request)  # type: ignore[misc]
        # Tag the model id so the provenance is honest, without
        # inventing a provider name.
        return resp.model_copy(update={"model_id": "model_adapter"})


# ---------------------------------------------------------------- seam driver
@dataclass
class SeamDecision:
    """Result of one seam decision attempt. ``applied`` is the
    response whose effects the caller may apply; on rejection it is
    the fallback, and ``rejected`` is True with reasons listed."""
    response: ResponseContract
    applied: ResponseContract
    errors: List[str] = field(default_factory=list)
    rejected: bool = False


def decide_via_seam(
    gateway: AgentGateway, request: RequestContract, scope: ActorScope,
) -> SeamDecision:
    """Evaluate through a gateway, validate, and fail closed.

    On success, applied == the gateway response. On ANY validation
    failure, applied == the rule-based fallback and rejected == True,
    and NO effect from the rejected response may be applied by the
    caller (it must use ``applied`` only)."""
    response = gateway.evaluate(request)
    errors = validate_seam_response(request, response, scope)
    if errors:
        return SeamDecision(response=response, applied=rule_based_fallback(request),
                            errors=errors, rejected=True)
    return SeamDecision(response=response, applied=response, errors=[], rejected=False)


def apply_effects(effects: List[StateMutation]) -> Dict[str, float]:
    """Translate validated effects into a plain run-state dict.

    This is deliberately the ONLY place effects are interpreted, and
    callers must pass only validated (or fallback) effects. Returns
    e.g. {'quota': 48.0, 'wage_multiplier': 1.12, 'rehire_count': 20.0,
    'deploy_police': 1.0}. Unknown keys are ignored, never applied."""
    out: Dict[str, float] = {}
    for eff in effects:
        if eff.target_value is None:
            continue
        value = _num(eff.target_value)
        if value is None:
            continue
        if eff.attribute in ("quota", "wage_multiplier", "rehire_count", "replace_count"):
            out[eff.attribute] = value
        elif eff.component_type == "security" and eff.attribute == "deployed":
            out["deploy_police" if eff.entity_id == POLICE_ID else "deploy_military"] = value
    return out

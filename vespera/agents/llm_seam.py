"""One-actor LLM reaction seam for Vespera, bounded and validated.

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
(``vespera.agents.contracts.RuleBasedAgentGateway``) remains the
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
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set

from vespera.agents.contracts import (
    AgentGateway, RequestContract, ResponseContract,
    RuleBasedAgentGateway, validate_response,
)
from vespera.core.events import StateMutation

# ---------------------------------------------------------------- constants
ACTOR_ID = "actor_director_assembly"
ACTOR_NAME = "Director Selma Vance, Assembly Plant Director"
NODE_ID = "node_assembly"
COMPANY_ID = "co_assembly"
POLICE_ID = "force_police_ironbridge"
ARMY_ID = "force_army_valdris"

ACTIONS = ["concede", "negotiate", "refuse", "replace",
           "deploy_police", "deploy_military"]

MAX_EFFECTS = 3
QUOTA_MIN, QUOTA_MAX = 35.0, 55.0
NEGOTIATE_QUOTA_MIN = 45.0
WAGE_MIN, WAGE_MAX = 1.00, 1.30
NEGOTIATE_WAGE_MAX = 1.15
REHIRE_MAX = 45.0
REPLACE_MAX = 45.0
HIRING_PLUS_TRAINING = 450.0  # $ per rehire, from vespera/conflict.py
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
        reasoning_tier="standard", output_schema="vespera.response.v1",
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

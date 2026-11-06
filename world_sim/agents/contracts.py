from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional, Set
from pydantic import BaseModel, Field
from world_sim.core.events import SimulationEvent, StateMutation


class RequestContract(BaseModel):
    """
    Formal request contract sent from simulation engine to LLM agent.
    Following Section 2 of Prompt & LLM Interface Blueprint v0.4.
    """
    request_id: str
    simulation_time: float
    actor_id: str
    task_type: str
    context_packet: Dict[str, Any] = Field(default_factory=dict)
    available_actions: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)
    reasoning_tier: str = "standard"
    output_schema: str = "world_sim.response.v1"
    model_policy: str = "deterministic_fallback"
    prompt_version: str = "1"


class ResponseContract(BaseModel):
    """
    Formal response contract returned by LLM agent to simulation engine.
    Following Section 3 of Prompt & LLM Interface Blueprint v0.4.
    """
    request_id: str
    actor_id: str
    selected_action: str
    alternative_actions: List[str] = Field(default_factory=list)
    rationale_summary: str = ""
    assumptions: List[str] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    expected_effects: List[StateMutation] = Field(default_factory=list)
    information_gaps: List[str] = Field(default_factory=list)
    model_id: str = "rule_based"
    prompt_version: str = "1"


def validate_response(request: RequestContract, response: ResponseContract,
                      allowed_effects=None, max_effects=None) -> List[str]:
    """Reject malformed proposals before they can become simulation events.

    The original checks (request_id, actor_id, selected_action in
    available_actions, prompt_version) are unchanged and remain the
    default. The optional effect-bounds hook, added for the LLM seam
    (see world_sim/agents/llm_seam.py, which does the full per-action
    numeric/budget/scope validation), is only applied when a caller
    passes it: ``allowed_effects`` is a set of
    (entity_id, component_type, attribute) keys, and ``max_effects``
    caps the number of expected effects. Existing callers that pass
    only (request, response) are unaffected."""
    errors = []
    if response.request_id != request.request_id:
        errors.append("response request_id does not match request")
    if response.actor_id != request.actor_id:
        errors.append("response actor_id does not match request")
    if response.selected_action not in request.available_actions:
        errors.append("response selected_action is not available to actor")
    if response.prompt_version != request.prompt_version:
        errors.append("response prompt_version does not match request")
    effects = response.expected_effects or []
    if max_effects is not None and len(effects) > max_effects:
        errors.append(f"too many expected effects: {len(effects)} > {max_effects}")
    if allowed_effects is not None:
        for i, eff in enumerate(effects):
            key = (eff.entity_id, eff.component_type, eff.attribute)
            if key not in allowed_effects:
                errors.append(f"effect {i}: {key} is not in the allowed effects")
    return errors


class AgentGateway(ABC):
    """Abstract interface for LLM agent decision providers."""
    @abstractmethod
    def evaluate(self, request: RequestContract) -> ResponseContract:
        pass


class RuleBasedAgentGateway(AgentGateway):
    """
    Deterministic/Rule-based agent gateway for MVC testing and headless runs.
    Allows registering policy callbacks per actor or task_type.
    """
    def __init__(self) -> None:
        self._handlers: Dict[str, Callable[[RequestContract], ResponseContract]] = {}
        self._processed_requests: Set[str] = set()

    def register_handler(self, key: str, handler: Callable[[RequestContract], ResponseContract]) -> None:
        self._handlers[key] = handler

    def evaluate(self, request: RequestContract) -> ResponseContract:
        # Prevent processing the same request multiple times
        if request.request_id in self._processed_requests:
            return ResponseContract(
                request_id=request.request_id,
                actor_id=request.actor_id,
                selected_action="do_nothing",
                rationale_summary="Duplicate request ignored.",
                confidence=1.0,
                expected_effects=[]
            )
        self._processed_requests.add(request.request_id)
        if request.actor_id in self._handlers:
            return self._handlers[request.actor_id](request)
        if request.task_type in self._handlers:
            return self._handlers[request.task_type](request)
        # Default fallback
        action = request.available_actions[0] if request.available_actions else "no_action"
        return ResponseContract(
            request_id=request.request_id,
            actor_id=request.actor_id,
            selected_action=action,
            rationale_summary="Default fallback agent decision.",
            confidence=0.8
        )

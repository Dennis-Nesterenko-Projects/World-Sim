"""Tests for the one-actor LLM reaction seam (world_sim/agents/llm_seam.py).

No external model is called anywhere here. MockGateway is a scripted
stand-in, GarbageGateway is deliberately invalid, and
ModelAdapterGateway with no config must fail closed.
"""
from world_sim.neutral_gen import (
    PRIMARY_COUNTRY_ID,
    TOWN_IRON,
    COUNTRY_NAME,
    DIRECTOR_NAME,
)
import json
import unittest

from world_sim.agents.contracts import AgentGateway, ResponseContract
from world_sim.agents.llm_seam import (
    ACTIONS, ACTOR_ID, COMPANY_ID, NODE_ID, ActorScope, GarbageGateway,
    MockGateway, ModelAdapterConfig, ModelAdapterGateway,
    RecordedDecisionGateway, apply_effects,
    build_director_context, build_director_persona, build_persona_sheet,
    decide_via_seam, make_request,
    rule_based_fallback, validate_seam_response,
)
from world_sim.core.events import StateMutation


def scope(cash=500000.0):
    return ActorScope(company_cash=cash,
                      force_budgets={f"force_police_{TOWN_IRON.lower()}": 100000.0,
                                     f"force_army_{PRIMARY_COUNTRY_ID}": 500000.0})


def context():
    return build_director_context(
        output_today=0.0, quota=55.0,
        assembly_inventory={"housing": 110.0, "spring": 0.0},
        company_cash=499632.0,
        workforce=[{"group_id": "pop_assembly_workforce",
                    "name": "assembly workforce", "workers": 48, "wage_per_day": 10}],
        group={"group_id": "emergent_x", "name": "assembly workforce",
               "size": 31, "influence": 0.42, "tags": ["quota_push", "shortage"],
               "grievance": 0.82, "cohesion": 0.80, "resentment": 0.0},
        demand={"items": [{"kind": "lower_quota", "cost": 12320.0}],
                "total_cost": 15405.0},
        displaced={"size": 45, "grievance": 0.85, "resentment": 0.80,
                   "effective_grievance": 1.0},
        security_threat="high", insurgent_acts=1, lone_acts=0)


def request():
    return make_request("req_test_001", 11.0, context())


def resp(action, effects, **kw):
    base = dict(request_id="req_test_001", actor_id=ACTOR_ID,
                selected_action=action, rationale_summary="test",
                expected_effects=effects)
    base.update(kw)
    return ResponseContract(**base)


def eff(entity, ctype, attr, value):
    return StateMutation(entity_id=entity, component_type=ctype,
                         attribute=attr, target_value=value)


class TestSeamValidation(unittest.TestCase):
    def test_valid_bounded_response_accepted_and_applied(self):
        r = resp("negotiate", [
            eff(NODE_ID, "production", "quota", 48.0),
            eff(NODE_ID, "workforce", "wage_multiplier", 1.12),
            eff(NODE_ID, "workforce", "rehire_count", 20.0)])
        self.assertEqual(validate_seam_response(request(), r, scope()), [])
        applied = apply_effects(r.expected_effects)
        self.assertEqual(applied["quota"], 48.0)
        self.assertEqual(applied["wage_multiplier"], 1.12)
        self.assertEqual(applied["rehire_count"], 20.0)

    def test_out_of_bounds_effect_rejected_in_full_with_fallback(self):
        decision = decide_via_seam(GarbageGateway(), request(), scope())
        self.assertTrue(decision.rejected)
        self.assertTrue(decision.errors)
        # The fallback, not the garbage, is what the caller may apply.
        self.assertEqual(decision.applied.model_id, "rule_based")
        self.assertNotIn("node_steel",
                         [e.entity_id for e in decision.applied.expected_effects])

    def test_wage_out_of_bounds_rejected(self):
        r = resp("concede", [eff(NODE_ID, "workforce", "wage_multiplier", 2.5)])
        errors = validate_seam_response(request(), r, scope())
        self.assertTrue(any("wage_multiplier" in e for e in errors))

    def test_negotiate_tighter_bounds_rejected(self):
        # Quota 40 is fine for concede, but not for negotiate (>=45).
        r = resp("negotiate", [eff(NODE_ID, "production", "quota", 40.0)])
        self.assertTrue(validate_seam_response(request(), r, scope()))
        r2 = resp("concede", [eff(NODE_ID, "production", "quota", 40.0)])
        self.assertEqual(validate_seam_response(request(), r2, scope()), [])

    def test_refuse_with_effects_rejected(self):
        r = resp("refuse", [eff(NODE_ID, "production", "quota", 50.0)])
        self.assertTrue(validate_seam_response(request(), r, scope()))

    def test_action_not_available_rejected(self):
        r = resp("deploy_navy", [])
        self.assertTrue(validate_seam_response(request(), r, scope()))

    def test_actor_and_request_mismatch_rejected(self):
        r = resp("refuse", [], actor_id="someone_else")
        self.assertTrue(validate_seam_response(request(), r, scope()))
        r2 = resp("refuse", [], request_id="req_other")
        self.assertTrue(validate_seam_response(request(), r2, scope()))

    def test_out_of_scope_entity_rejected(self):
        r = resp("concede", [eff("node_steel", "production", "quota", 50.0)])
        errors = validate_seam_response(request(), r, scope())
        self.assertTrue(any("outside" in e for e in errors))

    def test_deploy_budget_checked(self):
        broke = ActorScope(company_cash=500000.0,
                           force_budgets={f"force_army_{PRIMARY_COUNTRY_ID}": 100.0})
        r = resp("deploy_military",
                 [eff(f"force_army_{PRIMARY_COUNTRY_ID}", "security", "deployed", 1.0)])
        self.assertTrue(validate_seam_response(request(), r, broke))
        r2 = resp("deploy_police",
                  [eff(f"force_police_{TOWN_IRON.lower()}", "security", "deployed", 1.0)])
        ok_scope = ActorScope(company_cash=500000.0,
                              force_budgets={f"force_police_{TOWN_IRON.lower()}": 100000.0})
        self.assertEqual(validate_seam_response(request(), r2, ok_scope), [])

    def test_delta_instead_of_target_rejected(self):
        bad = StateMutation(entity_id=NODE_ID, component_type="production",
                            attribute="quota", delta=-7.0)
        r = resp("negotiate", [bad])
        self.assertTrue(validate_seam_response(request(), r, scope()))

    def test_context_packet_does_not_leak_unrelated_entities(self):
        dump = json.dumps(context())
        for forbidden in ("node_steel", "node_housing", "node_spring",
                          "node_fastener", "node_distribution", "node_store",
                          "co_steel", "co_store", "node_cardboard"):
            self.assertNotIn(forbidden, dump)
        # What IS allowed: the actor's own node/company and the group.
        self.assertIn(NODE_ID, dump)
        self.assertIn(COMPANY_ID, dump)

    def test_fallback_used_on_garbage(self):
        decision = decide_via_seam(GarbageGateway(), request(), scope())
        self.assertTrue(decision.rejected)
        # Fallback for influence 0.42 is negotiate with bounded effects.
        self.assertEqual(decision.applied.selected_action, "negotiate")
        self.assertEqual(validate_seam_response(request(), decision.applied, scope()), [])

    def test_rule_based_fallback_is_bounded(self):
        fb = rule_based_fallback(request())
        self.assertEqual(validate_seam_response(request(), fb, scope()), [])

    def test_personalities_differ_within_bounds(self):
        decisions = {}
        for personality in ("pragmatic", "stubborn", "conciliatory"):
            d = decide_via_seam(MockGateway(personality), request(), scope())
            self.assertFalse(d.rejected, d.errors)
            decisions[personality] = d.applied
        self.assertEqual(decisions["pragmatic"].selected_action, "negotiate")
        self.assertEqual(decisions["stubborn"].selected_action, "refuse")
        self.assertEqual(decisions["conciliatory"].selected_action, "concede")
        # Same request, different bounded decisions: personality matters
        # without ever leaving the bounds.
        self.assertNotEqual(decisions["pragmatic"].expected_effects,
                            decisions["conciliatory"].expected_effects)
        for d in decisions.values():
            self.assertEqual(validate_seam_response(request(), d, scope()), [])
        self.assertTrue(all(d.model_id.startswith("mock_")
                            for d in decisions.values()))

    def test_model_adapter_fails_closed_without_config(self):
        gateway = ModelAdapterGateway()
        self.assertFalse(gateway.configured)
        d = decide_via_seam(gateway, request(), scope())
        # Unconfigured adapter returns fallback; decide_via_seam then
        # validates that fallback (which passes) -- no external call.
        self.assertFalse(d.rejected)
        self.assertEqual(d.applied.model_id, "model_adapter_unconfigured")
        # With a config but no transport, also fail closed.
        cfg = ModelAdapterConfig(endpoint="https://example.invalid/v1",
                                 credential_ref="secure-vault:example")
        d2 = decide_via_seam(ModelAdapterGateway(cfg), request(), scope())
        self.assertEqual(d2.applied.model_id, "model_adapter_unconfigured")

    def test_available_actions_are_exactly_the_six(self):
        self.assertEqual(ACTIONS, ["concede", "negotiate", "refuse", "replace",
                                   "deploy_police", "deploy_military"])
        self.assertEqual(request().available_actions, ACTIONS)


class TestPersonaSheet(unittest.TestCase):
    """The "You are X" sheet: prompt-only, actor-limited, deterministic.

    The sheet decides nothing and calls no model. It renders only
    fields already in the context packet, in a fixed order, so the
    same packet always renders the same text.
    """

    def test_sheet_contains_actor_role_actions_and_bounds(self):
        sheet = build_persona_sheet(context())
        self.assertIn(f"Director {DIRECTOR_NAME}", sheet)
        self.assertIn("Assembly Plant director", sheet)
        self.assertIn("Assembly Plant", sheet)
        for action in ACTIONS:
            self.assertIn(action, sheet)
        # Per-action bounds, as documented in llm_seam.py.
        self.assertIn("[35, 55]", sheet)       # concede quota
        self.assertIn("[45, 55]", sheet)       # negotiate quota
        self.assertIn("[1.00, 1.30]", sheet)   # concede wage
        self.assertIn("[1.00, 1.15]", sheet)   # negotiate wage
        self.assertIn("$5,000.00", sheet)      # police deployment cost
        self.assertIn("$20,000.00", sheet)     # army deployment cost
        # Own-scope figures from the standard context.
        self.assertIn("$499,632.00", sheet)
        self.assertIn("assembly workforce", sheet)
        self.assertIn("lower_quota", sheet)

    def test_sheet_contains_no_out_of_scope_entity(self):
        sheet = build_persona_sheet(context())
        for forbidden in ("node_steel", "node_housing", "node_spring",
                          "node_fastener", "node_distribution", "node_store",
                          "co_steel", "co_store", "node_cardboard",
                          f"{TOWN_IRON} Police", f"{COUNTRY_NAME} Army"):
            # Force names appear only as the two deployment actions;
            # no other force, node, or company may be named.
            if forbidden in (f"{TOWN_IRON} Police", f"{COUNTRY_NAME} Army"):
                continue
            self.assertNotIn(forbidden, sheet)
        self.assertIn(NODE_ID, sheet)
        self.assertIn(COMPANY_ID, sheet)

    def test_sheet_is_deterministic_and_alias_matches(self):
        sheet1 = build_persona_sheet(context())
        sheet2 = build_persona_sheet(context())
        self.assertEqual(sheet1, sheet2)
        self.assertEqual(build_director_persona(context()), sheet1)
        # A rebuilt context packet (same inputs) renders identically.
        self.assertEqual(build_persona_sheet(context()), sheet1)

    def test_sheet_with_no_displaced_group(self):
        ctx = context()
        ctx["displaced"] = None
        sheet = build_persona_sheet(ctx)
        self.assertIn("Displaced workers: none.", sheet)
        self.assertIn(f"Director {DIRECTOR_NAME}", sheet)

    def test_model_adapter_still_fails_closed_and_never_calls_transport(self):
        def _raising_transport(req):
            raise AssertionError("transport must not be called while unconfigured")

        # Fully unconfigured: no config, no transport.
        gateway = ModelAdapterGateway()
        self.assertFalse(gateway.configured)
        resp = gateway.evaluate(request())
        self.assertEqual(resp.model_id, "model_adapter_unconfigured")
        # Config present but no transport, and transport present but
        # no endpoint/credential: still fail closed, transport unused.
        self.assertFalse(ModelAdapterGateway(
            ModelAdapterConfig(endpoint="https://example.invalid/v1",
                               credential_ref="secure-vault:example")).configured)
        resp2 = ModelAdapterGateway(
            transport=_raising_transport).evaluate(request())
        self.assertEqual(resp2.model_id, "model_adapter_unconfigured")

    def test_mock_does_not_read_the_sheet(self):
        # Building the sheet must not change scripted mock decisions:
        # the mock returns its fixed personality response regardless.
        _sheet = build_persona_sheet(context())
        decision = decide_via_seam(MockGateway("pragmatic"), request(), scope())
        self.assertFalse(decision.rejected, decision.errors)
        self.assertEqual(decision.applied.model_id, "mock_pragmatic")
        self.assertEqual(decision.applied.selected_action, "negotiate")


class _AuthoredGateway(AgentGateway):
    """Test helper: returns one fixed, manually authored response.

    This is NOT a model gateway and NOT a Muse gateway: the response
    is written by hand in the test below, labelled
    'manual_muse_standin', exactly as the manual stand-in procedure
    in llm_seam.py's docstring describes. No model is called, and no
    code in the sim calls Muse."""

    def __init__(self, response):
        self._response = response

    def evaluate(self, request):
        return self._response


def manual_standin_response(**overrides):
    """The exact manually authored stand-in response used below.

    Valid as written: negotiate, quota 48 (negotiate range [45, 55]),
    wage multiplier 1.12 (negotiate cap 1.15), rehire 20 (max 45).
    Label and rationale state plainly that this was authored as a
    stand-in, not generated by a model call."""
    base = dict(
        request_id="req_test_001", actor_id=ACTOR_ID,
        selected_action="negotiate",
        rationale_summary=(
            "Manually authored as a stand-in by the assistant reading "
            "the persona sheet; not generated by a model call."),
        confidence=0.8, model_id="manual_muse_standin",
        expected_effects=[
            eff(NODE_ID, "production", "quota", 48.0),
            eff(NODE_ID, "workforce", "wage_multiplier", 1.12),
            eff(NODE_ID, "workforce", "rehire_count", 20.0),
        ])
    base.update(overrides)
    return ResponseContract(**base)


class TestManualMuseStandin(unittest.TestCase):
    """Manual stand-in procedure (see llm_seam.py docstring).

    When a scenario requires the LLM before a real model is chosen,
    the assistant authors a response from the persona sheet. That
    response goes through the same validation as any model response:
    valid applies, broken-bound rejects in full with fallback. The
    label must never claim a real model was called."""

    def test_valid_manual_standin_applies(self):
        authored = manual_standin_response()
        self.assertEqual(authored.model_id, "manual_muse_standin")
        self.assertIn("not generated by a model call",
                      authored.rationale_summary)
        decision = decide_via_seam(
            _AuthoredGateway(authored), request(), scope())
        self.assertFalse(decision.rejected, decision.errors)
        self.assertEqual(decision.applied, authored)
        self.assertEqual(decision.applied.selected_action, "negotiate")
        applied = apply_effects(decision.applied.expected_effects)
        self.assertEqual(applied["quota"], 48.0)
        self.assertEqual(applied["wage_multiplier"], 1.12)
        self.assertEqual(applied["rehire_count"], 20.0)

    def test_broken_bound_manual_standin_rejected_in_full_with_fallback(self):
        # Deliberately break one bound: wage 2.50 is above the 1.15
        # negotiate cap (and the 1.30 concede cap). Everything from
        # this response must be dropped, not partially applied.
        broken = manual_standin_response(expected_effects=[
            eff(NODE_ID, "production", "quota", 48.0),
            eff(NODE_ID, "workforce", "wage_multiplier", 2.50),
            eff(NODE_ID, "workforce", "rehire_count", 20.0),
        ])
        decision = decide_via_seam(
            _AuthoredGateway(broken), request(), scope())
        self.assertTrue(decision.rejected)
        self.assertTrue(decision.errors)
        self.assertEqual(decision.applied.model_id, "rule_based")
        self.assertNotEqual(decision.applied, broken)
        self.assertEqual(validate_seam_response(request(), decision.applied, scope()), [])

    def test_manual_standin_label_never_claims_a_model_call(self):
        authored = manual_standin_response()
        self.assertFalse(authored.model_id.startswith("mock_"))
        self.assertFalse(authored.model_id.startswith("model_adapter"))
        self.assertNotIn("model called", authored.model_id)
        # The mock personalities are untouched by this procedure.
        decision = decide_via_seam(MockGateway("stubborn"), request(), scope())
        self.assertEqual(decision.applied.model_id, "mock_stubborn")
        self.assertEqual(decision.applied.selected_action, "refuse")


class TestRecordedDecisionGateway(unittest.TestCase):
    """Agent-orchestrated + recorded decisions (see llm_seam.py).

    Python tests cannot call Muse directly, so decisions are authored
    by the assistant in conversation from the persona sheet + context
    and recorded as JSON fixtures. The gateway replays a fixture
    through the same validation as any model response. The first
    fixture is the demonstrated decision: context group influence
    0.65, grievance 0.70, company cash $8,500, security low --
    authored negotiate, quota 45.0, wage x1.15, rehire 25."""

    def fixture_path(self, name):
        import pathlib
        return (pathlib.Path(__file__).parent / "fixtures" / "llm_seam" / name)

    def test_demonstrated_recorded_decision_applies_exactly(self):
        gateway = RecordedDecisionGateway(
            self.fixture_path("recorded_negotiate_valid.json"))
        decision = decide_via_seam(gateway, request(), scope())
        self.assertFalse(decision.rejected, decision.errors)
        self.assertEqual(decision.applied.model_id, "manual_muse_standin")
        self.assertEqual(decision.applied.selected_action, "negotiate")
        applied = apply_effects(decision.applied.expected_effects)
        # Exactly the demonstrated values, nothing else.
        self.assertEqual(applied, {"quota": 45.0, "wage_multiplier": 1.15,
                                   "rehire_count": 25.0})
        self.assertIn("Not generated by a model call",
                      decision.applied.rationale_summary)

    def test_fixture_provenance_states_no_live_model_call(self):
        import json
        with open(self.fixture_path("recorded_negotiate_valid.json"),
                  encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["model_id"], "manual_muse_standin")
        self.assertIn("NOT generated by a live model call", data["provenance"])
        self.assertEqual(data["context_summary"]["group_influence"], 0.65)
        self.assertEqual(data["context_summary"]["company_cash"], 8500.0)
        self.assertEqual(data["context_summary"]["security_threat"], "low")

    def test_out_of_bounds_recorded_decision_rejected_with_fallback(self):
        gateway = RecordedDecisionGateway(
            self.fixture_path("recorded_negotiate_out_of_bounds.json"))
        decision = decide_via_seam(gateway, request(), scope())
        self.assertTrue(decision.rejected)
        self.assertTrue(any("wage_multiplier" in e for e in decision.errors))
        self.assertEqual(decision.applied.model_id, "rule_based")
        self.assertNotEqual(decision.applied,
                            gateway.evaluate(request()))

    def test_gateway_refuses_a_fixture_claiming_a_model(self):
        with self.assertRaises(ValueError):
            RecordedDecisionGateway({
                "model_id": "some_live_model",
                "provenance": "would be a fake model call",
                "selected_action": "refuse", "expected_effects": []})
        with self.assertRaises(ValueError):
            RecordedDecisionGateway({
                "model_id": "manual_muse_standin",
                "selected_action": "refuse", "expected_effects": []})

    def test_recorded_replay_is_deterministic(self):
        gateway = RecordedDecisionGateway(
            self.fixture_path("recorded_negotiate_valid.json"))
        first = gateway.evaluate(request())
        second = RecordedDecisionGateway(
            self.fixture_path("recorded_negotiate_valid.json")).evaluate(request())
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()

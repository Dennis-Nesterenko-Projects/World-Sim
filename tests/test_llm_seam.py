"""Tests for the one-actor LLM reaction seam (vespera/agents/llm_seam.py).

No external model is called anywhere here. MockGateway is a scripted
stand-in, GarbageGateway is deliberately invalid, and
ModelAdapterGateway with no config must fail closed.
"""
import json
import unittest

from vespera.agents.contracts import ResponseContract
from vespera.agents.llm_seam import (
    ACTIONS, ACTOR_ID, COMPANY_ID, NODE_ID, ActorScope, GarbageGateway,
    MockGateway, ModelAdapterConfig, ModelAdapterGateway, apply_effects,
    build_director_context, decide_via_seam, make_request,
    rule_based_fallback, validate_seam_response,
)
from vespera.core.events import StateMutation


def scope(cash=500000.0):
    return ActorScope(company_cash=cash,
                      force_budgets={"force_police_ironbridge": 100000.0,
                                     "force_army_valdris": 500000.0})


def context():
    return build_director_context(
        output_today=0.0, quota=55.0,
        assembly_inventory={"housing": 110.0, "spring": 0.0},
        company_cash=499632.0,
        workforce=[{"group_id": "pop_assembly_labourers",
                    "name": "Assembly Labourers", "workers": 48, "wage_per_day": 10}],
        group={"group_id": "emergent_x", "name": "Assembly Labourers",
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
                           force_budgets={"force_army_valdris": 100.0})
        r = resp("deploy_military",
                 [eff("force_army_valdris", "security", "deployed", 1.0)])
        self.assertTrue(validate_seam_response(request(), r, broke))
        r2 = resp("deploy_police",
                  [eff("force_police_ironbridge", "security", "deployed", 1.0)])
        ok_scope = ActorScope(company_cash=500000.0,
                              force_budgets={"force_police_ironbridge": 100000.0})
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


if __name__ == "__main__":
    unittest.main()

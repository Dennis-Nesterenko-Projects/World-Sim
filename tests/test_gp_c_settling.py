"""GP-C settling suite: GP5 signal path + GP6 observation log + GP9 war payment.

Each check runs on live code (world.step / declare_war), both seeds
(20261024 + 20261025) where a seed applies. No labels: a check
passes only when the live write/read happened.

GP23 verification (gaps-log:15261): "A live belief writer exists, or
the stock is marked inert." Live writer: ContextRetriever.observe /
observe_signal (world_sim/agents/memory.py) -> InformationGraph
.record_belief (world_sim/core/graphs.py:94); live-run proof is
test_gp23_live_writer_without_restore below.
"""
import unittest

from world_sim.agents.memory import confidence_for_provenance
from world_sim.communication import DelayedSignal
from world_sim.core.envelope import Component, EntityEnvelope
from world_sim.core.relationships import Relationship
from world_sim.core.types import scalar_val
from world_sim.governments import Government, OfficeHolder
from world_sim.household_cash import HouseholdCashLedger
from world_sim.neutral_gen import (
    SECOND_COUNTRY_NAME,
    TOWN_GRAIN,
    TOWN_IRON,
)
from world_sim.simulation import LegacyDemoOrchestrator
from world_sim.war import (
    WarLayer,
    declare_war,
    household_pool_balance,
)

SEEDS = (20261024, 20261025)


def _demo_world(world_seed: int) -> LegacyDemoOrchestrator:
    world = LegacyDemoOrchestrator(world_seed=world_seed)
    mayor = EntityEnvelope(entity_id="mayor", entity_type="government", name="Mayor")
    mayor.attach_component(Component(component_type="governance", attributes={"budget": scalar_val(10.0)}))
    treasury = EntityEnvelope(entity_id="treasury", entity_type="facility", name="Treasury")
    treasury.attach_component(Component(component_type="finance", attributes={"reserves": scalar_val(999.0)}))
    world.add_entity(mayor)
    world.add_entity(treasury)
    world.add_relationship(Relationship(
        relationship_id="rel_mayor_treasury", relationship_type="oversees",
        source="mayor", target="treasury"))
    return world


def _government(treasury: float = 100000.0) -> Government:
    return Government(
        entity_id="country_x", name="X", level="country",
        towns=(TOWN_GRAIN, TOWN_IRON),
        holder=OfficeHolder(entity_id="h1", name="H", office="head",
                            influence=0.5, approval=0.5),
        treasury=treasury, start_treasury=treasury)


def _signal(from_town: str, kind: str, value: float, delay: int) -> DelayedSignal:
    return DelayedSignal(
        day_sent=0, day_delivered=delay, from_town=from_town,
        to_town="MayorTown", kind=kind, value=value,
        sender_actor="country_x",
        content_id=f"sig:{kind}:0:{from_town}:MayorTown:0",
        provenance=f"CommunicationLayer:{from_town}:0:delay={delay}")


class TestGpCSettling(unittest.TestCase):
    def test_gp6_observation_log_written_by_live_step_both_seeds(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                world = _demo_world(seed)
                world.step()
                beliefs = world.graph_manager.information_graph.get_all_beliefs("mayor")
                observed = [b for b in beliefs
                            if b.target_entity_id == "treasury"
                            and b.target_component == "finance"
                            and b.target_attribute == "reserves"]
                self.assertEqual(len(observed), 1)
                self.assertEqual(observed[0].believed_value, 999.0)
                self.assertEqual(observed[0].confidence, 0.9)
                self.assertEqual(observed[0].recorded_at, 0.0)

    def test_gp6_confidence_varies_with_provenance_both_seeds(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                self.assertEqual(confidence_for_provenance("direct"), 0.9)
                self.assertEqual(confidence_for_provenance(
                    "CommunicationLayer:Fenley:0:delay=1"), 0.8)
                self.assertEqual(confidence_for_provenance(
                    "CommunicationLayer:Fenley:0:delay=3"), 0.6)
                self.assertLess(confidence_for_provenance(
                    "CommunicationLayer:Fenley:0:delay=3"), 1.0)

    def test_gp5_signal_path_direct_vs_delayed_both_seeds(self):
        for seed in SEEDS:
            with self.subTest(seed=seed):
                world = _demo_world(seed)
                direct = world.context_retriever.observe_signal(
                    "mayor", _signal("TreasuryTown", "price", 12.5, 0), 0.0)
                delayed = world.context_retriever.observe_signal(
                    "mayor", _signal("TreasuryTown", "price", 12.5, 2), 2.0)
                self.assertEqual(direct.confidence, 0.9)
                self.assertEqual(delayed.confidence, 0.7)
                self.assertNotEqual(direct.confidence, delayed.confidence)
                self.assertEqual(direct.target_component, "signal")
                self.assertEqual(delayed.target_component, "signal")
                self.assertEqual(delayed.believed_value, 12.5)
                beliefs = world.graph_manager.information_graph.get_all_beliefs("mayor")
                self.assertEqual(len([b for b in beliefs
                                      if b.target_component == "signal"]), 1)

    def test_gp9_declare_war_pays_from_treasury_and_bonds(self):
        layer = WarLayer()
        gov = _government()
        ledger = HouseholdCashLedger()
        ledger.credit(TOWN_GRAIN, "wages_net", 5000.0)
        ledger.credit(TOWN_IRON, "wages_net", 100.0)
        result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 100.0,
                             "limited", 3, gov, ledger,
                             [TOWN_GRAIN, TOWN_IRON])
        self.assertEqual(result["cost"].total_first_month, 6000.0)
        self.assertEqual(result["raised"], 3100.0)
        self.assertEqual(len(result["contributions"]), 2)
        self.assertAlmostEqual(gov.treasury, 100000.0 - 6000.0 + 3100.0)
        self.assertTrue(gov.reconciles())
        self.assertEqual(ledger.pools[TOWN_GRAIN].balance, 2000.0)
        self.assertEqual(ledger.pools[TOWN_IRON].balance, 0.0)
        self.assertEqual(ledger.pools[TOWN_GRAIN].outflows["bonds_bought"], 3000.0)
        self.assertEqual(ledger.pools[TOWN_IRON].outflows["bonds_bought"], 100.0)
        self.assertTrue(ledger.identities_ok())
        self.assertTrue(all(r.fork_pending is False
                            for r in layer.war_rounds.household_finance))

    def test_gp9_contribution_capped_and_skipped_at_empty_pool(self):
        layer = WarLayer()
        gov = _government()
        ledger = HouseholdCashLedger()
        ledger.ensure_pool(TOWN_GRAIN)
        ledger.credit(TOWN_IRON, "wages_net", 50.0)
        result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                             "limited", 3, gov, ledger,
                             [TOWN_GRAIN, TOWN_IRON])
        self.assertEqual(result["cost"].total_first_month, 600.0)
        self.assertEqual(result["raised"], 50.0)
        self.assertEqual(len(result["contributions"]), 1)
        self.assertEqual(result["contributions"][0].household_id, TOWN_IRON)
        self.assertAlmostEqual(gov.treasury, 100000.0 - 600.0 + 50.0)
        self.assertTrue(gov.reconciles())

    def test_gp9_pool_reader_returns_zero_without_pool(self):
        ledger = HouseholdCashLedger()
        self.assertEqual(household_pool_balance(ledger, "Nowhere"), 0.0)
        self.assertEqual(household_pool_balance(None, TOWN_GRAIN), 0.0)

    def test_gp23_live_writer_without_restore(self):
        """GP23: a belief is present after a live world.step with no
        checkpoint restore anywhere in the path (this world has no
        checkpoint store, so restore is not even callable)."""
        for seed in SEEDS:
            with self.subTest(seed=seed):
                world = _demo_world(seed)
                self.assertIsNone(world.checkpoint_store)
                world.step()
                beliefs = world.graph_manager.information_graph.get_all_beliefs("mayor")
                self.assertTrue(len(beliefs) >= 1)
                snapshot_beliefs = world.graph_manager.snapshot()["beliefs"]
                self.assertTrue(len(snapshot_beliefs) >= 1)


if __name__ == "__main__":
    unittest.main()

import unittest
from world_sim.core.graphs import GraphManager, ObservationRecord
from world_sim.core.relationships import Relationship, Directionality


class TestGraphs(unittest.TestCase):
    def setUp(self):
        self.gm = GraphManager()

    def test_entity_graph_bidirectional(self):
        rel = Relationship(
            relationship_id="alliance_1",
            relationship_type="defense_pact",
            source="nation_x",
            target="nation_y",
            directionality=Directionality.BIDIRECTIONAL
        )
        self.gm.entity_graph.add_relationship(rel)

        # Query from both directions
        self.assertIn("nation_y", self.gm.entity_graph.get_neighbors("nation_x"))
        self.assertIn("nation_x", self.gm.entity_graph.get_neighbors("nation_y"))

    def test_dependency_graph_traversal(self):
        # fuel_price -> electricity_price -> industrial_output -> employment
        self.gm.dependency_graph.add_dependency("electricity_price", "fuel_price")
        self.gm.dependency_graph.add_dependency("industrial_output", "electricity_price")
        self.gm.dependency_graph.add_dependency("employment", "industrial_output")

        downstream = self.gm.dependency_graph.get_downstream_dependents("fuel_price")
        self.assertEqual(downstream, ["electricity_price", "industrial_output", "employment"])

    def test_causal_graph_ancestry(self):
        self.gm.causal_graph.record_causality("event_2", "event_1")
        self.gm.causal_graph.record_causality("event_3", "event_2")

        causes = self.gm.causal_graph.get_causes("event_3")
        self.assertIn("event_2", causes)

        full_chain = self.gm.causal_graph.get_full_causal_chain("event_3")
        self.assertIn("event_1", full_chain)
        self.assertIn("event_2", full_chain)

    def test_information_graph_epistemic_isolation(self):
        # Actor believes reservoir is at 80% when reality might be 40%
        rec = ObservationRecord(
            observer_id="agent_minister",
            target_entity_id="reservoir_1",
            target_component="hydrology",
            target_attribute="water_level",
            believed_value=80.0,
            is_accurate=False
        )
        self.gm.information_graph.record_belief(rec)

        belief = self.gm.information_graph.get_belief(
            "agent_minister", "reservoir_1", "hydrology", "water_level"
        )
        self.assertIsNotNone(belief)
        self.assertEqual(belief.believed_value, 80.0)
        self.assertFalse(belief.is_accurate)


if __name__ == "__main__":
    unittest.main()

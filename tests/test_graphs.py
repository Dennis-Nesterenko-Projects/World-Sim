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





if __name__ == "__main__":
    unittest.main()

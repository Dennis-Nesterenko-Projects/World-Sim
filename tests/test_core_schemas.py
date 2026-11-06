import unittest
from world_sim.core.types import TypedValue, ValueType, Provenance, ProvenanceSource, scalar_val
from world_sim.core.envelope import EntityEnvelope, Component, EntityManager
from world_sim.core.relationships import Relationship, Directionality, RelationshipStatus


class TestCoreSchemas(unittest.TestCase):
    def test_typed_value_clamping(self):
        tv = TypedValue(value=120.0, unit="MW", min_val=0.0, max_val=100.0)
        tv.clamp()
        self.assertEqual(tv.value, 100.0)

        tv_low = TypedValue(value=-10.0, unit="MW", min_val=0.0, max_val=100.0)
        tv_low.clamp()
        self.assertEqual(tv_low.value, 0.0)

    def test_entity_and_components(self):
        em = EntityManager()
        country = EntityEnvelope(
            entity_id="country_a",
            entity_type="country",
            name="Country A",
            importance=0.9
        )

        economy = Component(
            component_type="economy",
            attributes={
                "gdp": scalar_val(500.0, unit="billion_usd", min_val=0.0),
                "energy_price": scalar_val(65.0, unit="usd_mwh", min_val=0.0)
            }
        )
        country.attach_component(economy)
        em.register_entity(country)

        retrieved = em.get_entity("country_a")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.name, "Country A")
        self.assertTrue(retrieved.has_component("economy"))
        self.assertEqual(retrieved.get_component("economy").get("energy_price"), 65.0)

    def test_relationships(self):
        rel = Relationship(
            relationship_id="rel_trade_ab",
            relationship_type="trade_agreement",
            source="country_a",
            target="country_b",
            directionality=Directionality.BIDIRECTIONAL,
            strength=0.85,
            dimensions={"economic_exposure": 0.8, "trust": 0.7}
        )
        self.assertTrue(rel.is_active())
        self.assertEqual(rel.get_dimension("economic_exposure"), 0.8)


if __name__ == "__main__":
    unittest.main()

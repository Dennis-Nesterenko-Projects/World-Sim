import unittest
from world_sim.simulation import LegacyDemoOrchestrator
from world_sim.core.envelope import EntityEnvelope, Component
from world_sim.core.types import scalar_val
from world_sim.core.relationships import Relationship, Directionality
from world_sim.core.events import SimulationEvent, StateMutation
from world_sim.engine.dirty_queue import DirtyItem
from world_sim.agents.contracts import RequestContract, ResponseContract


class TestEndToEndCascade(unittest.TestCase):
    def test_canonical_drought_cascade(self):
        world = LegacyDemoOrchestrator()

        # 1. Initialize entities
        # Reservoir
        res_ent = EntityEnvelope(entity_id="reservoir_g", entity_type="facility", name="Reservoir G")
        res_ent.attach_component(Component(
            component_type="hydrology",
            attributes={"water_level": scalar_val(100.0, unit="mcm", min_val=0.0, max_val=100.0)}
        ))
        world.add_entity(res_ent)

        # Hydroelectric Dam
        dam_ent = EntityEnvelope(entity_id="hydro_g", entity_type="facility", name="Hydro Dam G")
        dam_ent.attach_component(Component(
            component_type="energy",
            attributes={"generation_mw": scalar_val(500.0, unit="mw", min_val=0.0, max_val=500.0)}
        ))
        world.add_entity(dam_ent)

        # Power Grid
        grid_ent = EntityEnvelope(entity_id="grid_g", entity_type="infrastructure", name="Grid G")
        grid_ent.attach_component(Component(
            component_type="energy",
            attributes={"electricity_price": scalar_val(50.0, unit="usd_mwh", min_val=10.0, max_val=500.0)}
        ))
        world.add_entity(grid_ent)

        # Industrial Factory
        factory_ent = EntityEnvelope(entity_id="factory_g", entity_type="facility", name="Steel Works G")
        factory_ent.attach_component(Component(
            component_type="industry",
            attributes={
                "production_rate": scalar_val(100.0, unit="percent", min_val=0.0, max_val=100.0),
                "employment": scalar_val(5000.0, unit="workers", min_val=0.0)
            }
        ))
        world.add_entity(factory_ent)

        # Population
        pop_ent = EntityEnvelope(entity_id="population_g", entity_type="population_group", name="Workers of G")
        pop_ent.attach_component(Component(
            component_type="society",
            attributes={
                "household_income": scalar_val(4000.0, unit="usd", min_val=0.0),
                "political_grievance": scalar_val(0.1, unit="index", min_val=0.0, max_val=1.0)
            }
        ))
        world.add_entity(pop_ent)

        # Government
        gov_ent = EntityEnvelope(entity_id="government_g", entity_type="government", name="Regional Council G")
        gov_ent.attach_component(Component(
            component_type="governance",
            attributes={"emergency_reserves": scalar_val(100.0, unit="million_usd", min_val=0.0)}
        ))
        world.add_entity(gov_ent)

        # Connect entities in EntityGraph
        world.add_relationship(Relationship(
            relationship_id="rel_res_dam",
            relationship_type="water_supply",
            source="reservoir_g",
            target="hydro_g",
            directionality=Directionality.DIRECTED
        ))
        world.add_relationship(Relationship(
            relationship_id="rel_dam_grid",
            relationship_type="transmission",
            source="hydro_g",
            target="grid_g",
            directionality=Directionality.DIRECTED
        ))
        world.add_relationship(Relationship(
            relationship_id="rel_grid_factory",
            relationship_type="power_consumer",
            source="grid_g",
            target="factory_g",
            directionality=Directionality.DIRECTED
        ))
        world.add_relationship(Relationship(
            relationship_id="rel_factory_pop",
            relationship_type="employer",
            source="factory_g",
            target="population_g",
            directionality=Directionality.DIRECTED
        ))
        world.add_relationship(Relationship(
            relationship_id="rel_gov_pop",
            relationship_type="jurisdiction",
            source="government_g",
            target="population_g",
            directionality=Directionality.DIRECTED
        ))

        # 2. Register deterministic system models
        def cascade_recalculation_model(em, state_store, gm, dirty_item, current_time):
            mutations = []

            if dirty_item.entity_id == "reservoir_g":
                res = em.get_entity("reservoir_g")
                w_lvl = res.get_component("hydrology").get("water_level")
                # Hydro generation scales with reservoir level
                new_gen = (w_lvl / 100.0) * 500.0
                mutations.append(StateMutation(
                    entity_id="hydro_g",
                    component_type="energy",
                    attribute="generation_mw",
                    target_value=new_gen
                ))

            elif dirty_item.entity_id == "hydro_g":
                dam = em.get_entity("hydro_g")
                gen = dam.get_component("energy").get("generation_mw")
                deficit = max(0.0, 500.0 - gen)
                # Price rises with deficit
                new_price = 50.0 + (deficit * 0.4)
                mutations.append(StateMutation(
                    entity_id="grid_g",
                    component_type="energy",
                    attribute="electricity_price",
                    target_value=new_price
                ))

            elif dirty_item.entity_id == "grid_g":
                grid = em.get_entity("grid_g")
                price = grid.get_component("energy").get("electricity_price")
                excess = max(0.0, price - 50.0)
                new_prod = max(20.0, 100.0 - (excess * 0.5))
                new_emp = new_prod * 50.0
                mutations.append(StateMutation(
                    entity_id="factory_g",
                    component_type="industry",
                    attribute="production_rate",
                    target_value=new_prod
                ))
                mutations.append(StateMutation(
                    entity_id="factory_g",
                    component_type="industry",
                    attribute="employment",
                    target_value=new_emp
                ))

            elif dirty_item.entity_id == "factory_g":
                factory = em.get_entity("factory_g")
                emp = factory.get_component("industry").get("employment")
                lost_jobs = max(0.0, 5000.0 - emp)
                new_income = max(1000.0, 4000.0 - (lost_jobs * 0.4))
                new_grievance = min(1.0, 0.1 + (lost_jobs / 5000.0) * 0.7)
                mutations.append(StateMutation(
                    entity_id="population_g",
                    component_type="society",
                    attribute="household_income",
                    target_value=new_income
                ))
                mutations.append(StateMutation(
                    entity_id="population_g",
                    component_type="society",
                    attribute="political_grievance",
                    target_value=new_grievance
                ))

            return mutations

        world.register_deterministic_system(cascade_recalculation_model)

        # 3. Register Agent Activator & Policy for Government
        def government_agent_evaluator(source_event_id, sim_time):
            pop = world.entity_manager.get_entity("population_g")
            grievance = pop.get_component("society").get("political_grievance")
            if grievance >= 0.4:
                return RequestContract(
                    request_id="gov_req_1",
                    simulation_time=sim_time,
                    actor_id="government_g",
                    task_type="crisis_response",
                    available_actions=["emergency_energy_subsidy", "suppress_protest", "do_nothing"],
                    constraints=["emergency_reserves_available"]
                )
            return None

        world.register_agent_evaluator("population_g", government_agent_evaluator)

        # Agent handler
        def government_decision_handler(request: RequestContract) -> ResponseContract:
            return ResponseContract(
                request_id=request.request_id,
                actor_id=request.actor_id,
                selected_action="emergency_energy_subsidy",
                rationale_summary="Subsidizing power grid to protect industrial employment and reduce public grievances.",
                expected_effects=[
                    StateMutation(
                        entity_id="grid_g",
                        component_type="energy",
                        attribute="electricity_price",
                        delta=-30.0  # subsidize price by $30/MWh
                    ),
                    StateMutation(
                        entity_id="government_g",
                        component_type="governance",
                        attribute="emergency_reserves",
                        delta=-20.0  # spend $20M reserves
                    )
                ]
            )

        world.agent_gateway.register_handler("government_g", government_decision_handler)

        # 4. Trigger Root Event: Severe Drought in Region G
        drought_event = SimulationEvent(
            event_id="evt_drought_001",
            time=1.0,
            event_type="severe_drought",
            name="Severe Drought in Region G",
            description="Precipitation drops by 70%, draining regional reservoirs.",
            source="hazard",
            affected_entities=["reservoir_g"],
            immediate_effects=[
                StateMutation(
                    entity_id="reservoir_g",
                    component_type="hydrology",
                    attribute="water_level",
                    delta=-60.0  # water drops from 100 to 40
                )
            ],
            significance=0.9
        )
        world.schedule_event(drought_event)

        # 5. Run simulation step
        committed = world.step()

        # 6. Verify end-to-end propagation outcomes
        # Reservoir level dropped
        res_water = world.entity_manager.get_entity("reservoir_g").get_component("hydrology").get("water_level")
        self.assertEqual(res_water, 40.0)

        # Hydro generation fell proportionally (40% of 500 = 200)
        dam_gen = world.entity_manager.get_entity("hydro_g").get_component("energy").get("generation_mw")
        self.assertEqual(dam_gen, 200.0)

        # Government reserves were spent on subsidy
        gov_reserves = world.entity_manager.get_entity("government_g").get_component("governance").get("emergency_reserves")
        self.assertEqual(gov_reserves, 80.0)  # 100 - 20

        # Causal graph records that an agent decision occurred caused by the drought
        agent_events = [e for e in committed if e.source == "agent"]
        self.assertTrue(len(agent_events) >= 1)
        subsidy_evt = agent_events[0]
        self.assertEqual(subsidy_evt.actor_id, "government_g")
        self.assertIn("evt_drought_001", subsidy_evt.causal_parents)


if __name__ == "__main__":
    unittest.main()

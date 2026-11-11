import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
from world_sim.paths import EVIDENCE_ROOT, REPO_ROOT, RUNS_ROOT, VAULTS_ROOT

import os
import shutil
from world_sim.simulation import LegacyDemoOrchestrator
from world_sim.core.envelope import EntityEnvelope, Component
from world_sim.core.types import scalar_val
from world_sim.core.relationships import Relationship, Directionality
from world_sim.core.events import SimulationEvent, StateMutation
from world_sim.agents.contracts import RequestContract, ResponseContract

def run():
    vault_path = EVIDENCE_ROOT / "vaults" / "WorldSim_Vault"
    os.makedirs(vault_path, exist_ok=True)

    world = LegacyDemoOrchestrator(vault_path=vault_path)

    # 1. Initialize entities
    res_ent = EntityEnvelope(entity_id="reservoir_g", entity_type="facility", name="Reservoir G")
    res_ent.attach_component(Component(
        component_type="hydrology",
        attributes={"water_level": scalar_val(100.0, unit="mcm", min_val=0.0, max_val=100.0)}
    ))
    world.add_entity(res_ent)

    dam_ent = EntityEnvelope(entity_id="hydro_g", entity_type="facility", name="Hydro Dam G")
    dam_ent.attach_component(Component(
        component_type="energy",
        attributes={"generation_mw": scalar_val(500.0, unit="mw", min_val=0.0, max_val=500.0)}
    ))
    world.add_entity(dam_ent)

    grid_ent = EntityEnvelope(entity_id="grid_g", entity_type="infrastructure", name="Grid G")
    grid_ent.attach_component(Component(
        component_type="energy",
        attributes={"electricity_price": scalar_val(50.0, unit="usd_mwh", min_val=10.0, max_val=500.0)}
    ))
    world.add_entity(grid_ent)

    factory_ent = EntityEnvelope(entity_id="factory_g", entity_type="facility", name="Steel Works G")
    factory_ent.attach_component(Component(
        component_type="industry",
        attributes={
            "production_rate": scalar_val(100.0, unit="percent", min_val=0.0, max_val=100.0),
            "employment": scalar_val(5000.0, unit="workers", min_val=0.0)
        }
    ))
    world.add_entity(factory_ent)

    pop_ent = EntityEnvelope(entity_id="population_g", entity_type="population_group", name="Workers of G")
    pop_ent.attach_component(Component(
        component_type="society",
        attributes={
            "household_income": scalar_val(4000.0, unit="usd", min_val=0.0),
            "political_grievance": scalar_val(0.1, unit="index", min_val=0.0, max_val=1.0)
        }
    ))
    world.add_entity(pop_ent)

    gov_ent = EntityEnvelope(entity_id="government_g", entity_type="government", name="Regional Council G")
    gov_ent.attach_component(Component(
        component_type="governance",
        attributes={"emergency_reserves": scalar_val(100.0, unit="million_usd", min_val=0.0)}
    ))
    world.add_entity(gov_ent)
    
    # Adding an extra entity for demonstration!
    farm_ent = EntityEnvelope(entity_id="farm_g", entity_type="facility", name="Agricultural Farm G")
    farm_ent.attach_component(Component(
        component_type="agriculture",
        attributes={
            "crop_yield": scalar_val(100.0, unit="tons", min_val=0.0, max_val=100.0),
            "water_needed": scalar_val(20.0, unit="mcm", min_val=0.0)
        }
    ))
    world.add_entity(farm_ent)

    # Connect entities in EntityGraph
    world.add_relationship(Relationship(
        relationship_id="rel_res_dam", relationship_type="water_supply", source="reservoir_g", target="hydro_g", directionality=Directionality.DIRECTED
    ))
    world.add_relationship(Relationship(
        relationship_id="rel_dam_grid", relationship_type="transmission", source="hydro_g", target="grid_g", directionality=Directionality.DIRECTED
    ))
    world.add_relationship(Relationship(
        relationship_id="rel_grid_factory", relationship_type="power_consumer", source="grid_g", target="factory_g", directionality=Directionality.DIRECTED
    ))
    world.add_relationship(Relationship(
        relationship_id="rel_factory_pop", relationship_type="employer", source="factory_g", target="population_g", directionality=Directionality.DIRECTED
    ))
    world.add_relationship(Relationship(
        relationship_id="rel_gov_pop", relationship_type="jurisdiction", source="government_g", target="population_g", directionality=Directionality.DIRECTED
    ))
    world.add_relationship(Relationship(
        relationship_id="rel_res_farm", relationship_type="water_supply", source="reservoir_g", target="farm_g", directionality=Directionality.DIRECTED
    ))

    # 2. Register deterministic system models
    def cascade_recalculation_model(em, state_store, gm, dirty_item, current_time):
        mutations = []

        if dirty_item.entity_id == "reservoir_g":
            res = em.get_entity("reservoir_g")
            w_lvl = res.get_component("hydrology").get("water_level")
            new_gen = (w_lvl / 100.0) * 500.0
            mutations.append(StateMutation(
                entity_id="hydro_g", component_type="energy", attribute="generation_mw", target_value=new_gen
            ))
            
            # Additional cascade to farm
            new_yield = min(100.0, w_lvl * 1.5)
            mutations.append(StateMutation(
                entity_id="farm_g", component_type="agriculture", attribute="crop_yield", target_value=new_yield
            ))

        elif dirty_item.entity_id == "hydro_g":
            dam = em.get_entity("hydro_g")
            gen = dam.get_component("energy").get("generation_mw")
            deficit = max(0.0, 500.0 - gen)
            new_price = 50.0 + (deficit * 0.4)
            mutations.append(StateMutation(
                entity_id="grid_g", component_type="energy", attribute="electricity_price", target_value=new_price
            ))

        elif dirty_item.entity_id == "grid_g":
            grid = em.get_entity("grid_g")
            price = grid.get_component("energy").get("electricity_price")
            excess = max(0.0, price - 50.0)
            new_prod = max(20.0, 100.0 - (excess * 0.5))
            new_emp = new_prod * 50.0
            mutations.append(StateMutation(
                entity_id="factory_g", component_type="industry", attribute="production_rate", target_value=new_prod
            ))
            mutations.append(StateMutation(
                entity_id="factory_g", component_type="industry", attribute="employment", target_value=new_emp
            ))

        elif dirty_item.entity_id == "factory_g":
            factory = em.get_entity("factory_g")
            emp = factory.get_component("industry").get("employment")
            lost_jobs = max(0.0, 5000.0 - emp)
            new_income = max(1000.0, 4000.0 - (lost_jobs * 0.4))
            new_grievance = min(1.0, 0.1 + (lost_jobs / 5000.0) * 0.7)
            mutations.append(StateMutation(
                entity_id="population_g", component_type="society", attribute="household_income", target_value=new_income
            ))
            mutations.append(StateMutation(
                entity_id="population_g", component_type="society", attribute="political_grievance", target_value=new_grievance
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

    def government_decision_handler(request: RequestContract) -> ResponseContract:
        return ResponseContract(
            request_id=request.request_id,
            actor_id=request.actor_id,
            selected_action="emergency_energy_subsidy",
            rationale_summary="Subsidizing power grid to protect industrial employment and reduce public grievances.",
            expected_effects=[
                StateMutation(
                    entity_id="grid_g", component_type="energy", attribute="electricity_price", delta=-30.0
                ),
                StateMutation(
                    entity_id="government_g", component_type="governance", attribute="emergency_reserves", delta=-20.0
                )
            ]
        )

    world.agent_gateway.register_handler("government_g", government_decision_handler)

    # 4. Trigger Root Event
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
                entity_id="reservoir_g", component_type="hydrology", attribute="water_level", delta=-60.0
            )
        ],
        significance=0.9
    )
    world.schedule_event(drought_event)

    # 5. Run simulation step
    committed = world.step()
    print(f"Day 1 Simulation completed. {len(committed)} events committed.")

    # 6. Add a new event for Day 2 to force state changes!
    rain_event = SimulationEvent(
        event_id="evt_rain_002",
        time=2.0,
        event_type="heavy_rainfall",
        name="Heavy Rainfall Recovery",
        description="Unexpected heavy rains restore some reservoir levels.",
        source="hazard",
        affected_entities=["reservoir_g"],
        immediate_effects=[
            StateMutation(
                entity_id="reservoir_g", component_type="hydrology", attribute="water_level", delta=40.0
            )
        ],
        significance=0.6
    )
    world.schedule_event(rain_event)
    
    # Run Day 2
    committed_day_2 = world.step()
    print(f"Day 2 Simulation completed. {len(committed_day_2)} events committed.")
    
    print("Files in vault/Events:")
    print(os.listdir(f"{vault_path}/Events"))

if __name__ == "__main__":
    run()

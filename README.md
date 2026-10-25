# Vespera MVP

Vespera is a small causal simulation core with typed state, relationship and
causal graphs, deterministic propagation, agent decisions, and an Obsidian
exporter.

## Run the existing cascade demo

```powershell
python run_demo.py
```

## Run the stochastic Obsidian demo

```powershell
python run_stochastic_demo.py
```

This creates four reproducible weather-stress events in `Vespera_Vault` using
world seed `20260909`. Open the event notes in Obsidian and inspect the
**Stochastic Audit Trail** section for the world/event seeds, probability,
eligibility condition, distribution, sampled magnitude, and model version.
The script does not delete the vault or its welcome note.

## Add a stochastic hazard

```python
from vespera.engine.stochastic import StochasticEventTemplate

world = VesperaWorld(world_seed=1234)
world.register_stochastic_event(StochasticEventTemplate(
    template_id="drought",
    event_type="drought",
    affected_entities=["reservoir_g"],
    probability=lambda entities, time: 0.2,
    condition=lambda entities, time: True,
    effect_factory=lambda draw: [StateMutation(...)],
))
```

Each template is evaluated once per simulation tick. A stable hash of the
world seed, template id, and simulation time creates an independent event
stream, so the same world seed produces the same history.

## Checkpoints and recovery

When a world has a `vault_path` (or explicit `checkpoint_path`), it can persist
the settled canonical state and later restore it into a newly created world
with the same seed:

```python
world.create_checkpoint("day_0004_settled")

recovered = VesperaWorld(vault_path="Vespera_Vault", world_seed=20260909)
recovered.restore_checkpoint("day_0004_settled")
```

Checkpoint JSON is stored under `.vespera/checkpoints/`; an inspectable note is
created in `Checkpoints/` in the Obsidian vault. Runtime models and agent
callbacks are deliberately registered by the host after restore, keeping the
persisted world state separate from executable configuration.

## Test

```powershell
python -m pytest -q
```

## MVP roadmap

The next bounded MVP milestone is a spatial weather-field layer:

1. **Climate cells** - simple regional cells holding temperature, humidity, and precipitation state.
2. **Spatial adjacency** - neighboring cells exchange weather influence through a graph.
3. **Distance falloff** - a weather shock weakens with distance instead of mutating every nearby entity directly.
4. **Containment propagation** - cell effects aggregate into cities, regions, and countries through explicit containment links.
5. **Extreme user forces** - a user-forced temperature shock remains auditable while downstream health, agriculture, water, and infrastructure models enforce their own bounds.
6. **Obsidian visibility** - source events, affected cells, causal effects, and regional summaries are linked in the vault.

This is intentionally not a full atmospheric or planetary climate model. It is the smallest reusable spatial framework that lets one localized weather event produce explainable consequences in nearby places.

### Spatial weather example

```python
from vespera import ClimateCell

world.add_climate_cell(ClimateCell(
    cell_id="city_a_cell", name="City A Climate Cell", x=0, y=0,
    region_id="region_a", country_id="country_a", host_entity_ids=["city_a"],
))
world.add_climate_cell(ClimateCell(cell_id="neighbor_cell", name="Neighbor Cell", x=5, y=0))
world.connect_climate_cells("city_a_cell", "neighbor_cell")
world.force_temperature_shock(
    event_id="user_heatwave_001",
    source_cell_id="city_a_cell",
    delta_c=1_000_000_000,
    radius=10,
)
```

The shock is recorded as a forced event, falls off by geometric distance, and affects only registered climate cells and their explicitly registered host entities.

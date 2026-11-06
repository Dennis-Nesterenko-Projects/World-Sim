from pathlib import Path
from tempfile import TemporaryDirectory

from world_sim.world_factory import WorldFactory


def test_factory_builds_one_canonical_nested_registry():
    world = WorldFactory().build_demo_world()
    ids = list(WorldFactory.hierarchy_ids())
    assert len(ids) == len(set(ids))
    assert {entity.entity_id for entity in world.entity_manager.list_entities()} == set(ids)
    assert world.entity_manager.get_required(WorldFactory.ids.region).parent_entity == WorldFactory.ids.continent
    assert world.entity_manager.get_required(WorldFactory.ids.farm).parent_entity == WorldFactory.ids.city
    assert world.entity_manager.get_required(WorldFactory.ids.reservoir).parent_entity == WorldFactory.ids.city


def test_world_index_has_only_root_continent_and_overviews_link_direct_children():
    with TemporaryDirectory() as vault:
        world = WorldFactory(vault_path=vault).build_demo_world()
        world.sync_to_obsidian()
        root = Path(vault)
        index = (root / "World Index.md").read_text(encoding="utf-8")
        assert "|Continent A]]" in index
        assert "|Region A]]" not in index
        continent = (root / "Entities" / "Continent A" / "Continent A Overview.md").read_text(encoding="utf-8")
        assert "[[Entities/Continent A/Region A/Region A Overview|Region A]]" in continent

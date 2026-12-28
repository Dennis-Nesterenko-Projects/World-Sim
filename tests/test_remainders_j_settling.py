"""Lane J settling (register 6329): GP13 filed-held beside
measured absence + war 38/92 unreachable-labelled filed.
Never GP13 live/closed; detection stays absent."""
import ast
import pickle
import re
import types
from pathlib import Path

from world_sim.cash_debit import CashDebitReader
from world_sim.communication import DelayedSignal
from world_sim.families import Family
from world_sim.governments import Government, OfficeHolder
from world_sim.household_cash import HouseholdCashLedger
from world_sim.neutral_gen import SECOND_COUNTRY_NAME, TOWN_GRAIN, TOWN_IRON
from world_sim.war import WarLayer, declare_war, validate_lane_j_trace

TOL = 1e-6


def test_j1_trace_held_absent_fresh_layer():
    trace = WarLayer().lane_j_trace()
    assert trace["proved"] is True
    assert trace["gp13_status"] == "held"
    assert trace["detection"] == "absent"
    assert trace["radicals"] == 0
    assert trace["engagements"] == 0
    assert trace["leak_signals"] == 0
    assert trace["information_graph_attached"] is False
    assert trace["declaration_costs"] == 0
    assert trace["household_contributions"] == 0
    assert validate_lane_j_trace(trace) is True


def test_j2_off_parent_form():
    layer = WarLayer()
    layer._lane_j_off = True
    trace = layer.lane_j_trace()
    assert trace["proved"] is False
    assert trace["off"] is True
    assert validate_lane_j_trace(trace) is False


def test_j3_leak_identity_free_and_naming_tamper():
    layer = WarLayer()
    layer.leak_signals.append(DelayedSignal(
        day_sent=1, day_delivered=1, from_town=TOWN_IRON,
        to_town=TOWN_IRON, kind="radical_act:insurgent", value=0.5,
        sender_actor=TOWN_IRON, content_id="leak:1:x:insurgent",
        provenance="WarLayer:x:1"))
    assert layer.lane_j_trace()["proved"] is True
    assert layer.lane_j_trace()["leak_identity_free"] is True
    bad = DelayedSignal(
        day_sent=1, day_delivered=1, from_town=TOWN_IRON,
        to_town=TOWN_IRON, kind="radical_act:insurgent", value=0.5)
    bad.entity_id = "group_x"
    layer.leak_signals.append(bad)
    assert layer.lane_j_trace()["proved"] is False


def test_j4_invented_detection_rejected():
    layer = WarLayer()
    layer.detection_records = [{"group": "group_x", "day": 1}]
    assert layer.lane_j_trace()["proved"] is False
    trace = WarLayer().lane_j_trace()
    trace["detection"] = "live"
    assert validate_lane_j_trace(trace) is False
    trace2 = WarLayer().lane_j_trace()
    trace2["gp13_status"] = "closed"
    assert validate_lane_j_trace(trace2) is False


def test_j5_fingerprint_tamper_rejected():
    trace = WarLayer().lane_j_trace()
    trace["radicals"] = 7
    assert validate_lane_j_trace(trace) is False
    trace2 = WarLayer().lane_j_trace()
    trace2["fingerprint"] = "0" * 32
    assert validate_lane_j_trace(trace2) is False


def test_j6_label_set_equals_fixpoint_unreachable():
    src = Path("world_sim/war.py").read_text()
    tree = ast.parse(src)
    defs, calls = {}, {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            for sub in ast.walk(node):
                if isinstance(sub, ast.FunctionDef):
                    defs[sub.name] = sub
    for name, node in defs.items():
        found = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call):
                func = sub.func
                if isinstance(func, ast.Name):
                    found.add(func.id)
                elif isinstance(func, ast.Attribute):
                    found.add(func.attr)
        calls[name] = found & set(defs)
    roots = {"step", "__init__"}
    for path in Path("world_sim").rglob("*.py"):
        if path.name == "war.py":
            continue
        text = path.read_text()
        for name in defs:
            if name in ("__init__", "step", "totals", "validate"):
                continue
            if re.search(r"\b" + re.escape(name) + r"\s*\(", text):
                roots.add(name)
    seen, stack = set(), list(roots)
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(calls.get(cur, ()))
    unreachable = set(defs) - seen
    labels = set(re.findall(r"TEST-ONLY (\w+)", src))
    assert len(defs) >= 92
    assert unreachable == labels
    assert len(labels) == 38


def test_j7_bond_identity_compulsory_no_consent():
    layer = WarLayer()
    gov = Government(
        entity_id="country_x", name="X", level="country",
        towns=(TOWN_GRAIN, TOWN_IRON),
        holder=OfficeHolder(entity_id="h1", name="H", office="head",
                            influence=0.5, approval=0.5),
        treasury=100000.0, start_treasury=100000.0)
    fam = Family(entity_id="fam_a", name="fam_a", town=TOWN_GRAIN,
                 founder_person_id="fam_a_founder",
                 founder_name="fam_a", tier="medium", origin="pop",
                 cash=10000.0)
    ledger = HouseholdCashLedger()
    ledger.attach_housing(types.SimpleNamespace(
        families={"fam_a": fam}))
    result = declare_war(layer, SECOND_COUNTRY_NAME, "w1", 10.0,
                         "limited", 3, gov, ledger, [TOWN_GRAIN])
    assert abs(result["raised"] - 600.0) <= TOL
    rows = [r for r in ledger.debit_rows
            if r.get("kind") == "bonds_bought"]
    assert len(rows) == 1
    assert rows[0]["payer"] == "family:fam_a"
    assert rows[0]["identity_gap"] <= TOL
    reader = CashDebitReader(ledger, None, None, None)
    reader.step(3)
    assert reader.maxima["family_to_treasury_bond_vs_live"] <= TOL
    trace = layer.lane_j_trace()
    assert trace["proved"] is True
    assert trace["declaration_costs"] == 1
    assert trace["household_contributions"] == 1


def test_j8_determinism_and_pickle_ride():
    layer = WarLayer()
    first = layer.lane_j_trace()
    assert layer.lane_j_trace() == first
    layer2 = pickle.loads(pickle.dumps(layer))
    assert layer2._lane_j_off is False
    assert layer2.lane_j_trace() == first
    layer._lane_j_off = True
    layer3 = pickle.loads(pickle.dumps(layer))
    assert layer3.lane_j_trace()["off"] is True

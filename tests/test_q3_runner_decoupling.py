"""Q3 runner-decoupling contract tests (brief 2.5).

Pins the discovery + register contract, not the outputs: the
360-day control runs prove the outputs (brief 2.4). No world is
stepped here; stub contexts carry only what each module reads.
"""

from types import SimpleNamespace

import pytest

from pathlib import Path
import importlib.util

_RUNNER = Path(__file__).resolve().parent.parent / "runners" / "run_dist_contracts.py"


def _load_runner():
    import sys
    spec = importlib.util.spec_from_file_location(
        "run_dist_contracts_q3_test", _RUNNER)
    module = importlib.util.module_from_spec(spec)
    sys.modules["run_dist_contracts_q3_test"] = module
    spec.loader.exec_module(module)
    return module


RDC = _load_runner()


def _ctx(**over):
    base = dict(
        days=360, label="A", out=Path("/nonexistent-q3-test-out"),
        args=SimpleNamespace(pre_fix_control=False,
                             tc1_pre_fix_control=False),
        tol_trace=1e-6, tol_repro=1e-9, totals={}, f5totals={},
        base_totals={}, daily=[], passed=True, market_passed=True,
        market_gaps=[], gaps=[], world=None, f5=None, fert=None,
        market=None, comp_world=None, gov=None, cw=None,
        baseline={"ops": 0, "capital": 0.0, "demographics": 0.0,
                  "produced": 0.0, "household": 0.0, "institutional": 0.0,
                  "dist_buys": 0.0, "dist_sales": 0.0, "hungry": 0.0,
                  "unmet": 0.0, "closures": 0.0, "farms": 0.0,
                  "validation_passed": True},
        tampered=None, tampered_tax=None, mkt=None,
    )
    base.update(over)
    return SimpleNamespace(**base)


def _modules():
    return dict(RDC._discover_lane_modules())


def test_discovery_finds_five_modules_sorted():
    names = [name for name, _ in RDC._discover_lane_modules()]
    assert names == ["canonical.py", "contract_trigger.py",
                     "spot_settlement.py", "tax_payment.py",
                     "tool_chain.py"]
    for _, module in RDC._discover_lane_modules():
        assert callable(module.register)


def test_register_contract_all_modules(tmp_path):
    modules = _modules()
    f5 = SimpleNamespace(
        fertility=SimpleNamespace(
            cw=SimpleNamespace(operations=[], capital=0.0)))
    cases = {
        "canonical.py": _ctx(f5=f5),
        "contract_trigger.py": _ctx(),
        "spot_settlement.py": _ctx(out=tmp_path),
        "tax_payment.py": _ctx(out=tmp_path),
        "tool_chain.py": _ctx(
            out=tmp_path,
            cw=SimpleNamespace(towns={})),
    }
    for name, ctx in cases.items():
        out = modules[name].register(ctx)
        assert set(out) == {"figures", "report", "csvs"}, name
        assert isinstance(out["figures"], dict), name
        assert isinstance(out["report"], dict), name
        assert isinstance(out["csvs"], list), name
    assert (tmp_path / "SpotSettlements.csv").exists()
    assert (tmp_path / "SpotMargin.csv").exists()
    assert (tmp_path / "TaxPayments.csv").exists()
    assert (tmp_path / "ToolsChain.csv").exists()


def test_figures_key_ownership(tmp_path):
    modules = _modules()
    f5 = SimpleNamespace(
        fertility=SimpleNamespace(
            cw=SimpleNamespace(operations=[], capital=0.0)))
    got = {}
    for name, module in modules.items():
        ctx = _ctx(f5=f5, out=tmp_path, cw=SimpleNamespace(towns={}))
        got[name] = set(module.register(ctx)["figures"])
    assert got["canonical.py"] == {
        "days", "ops", "capital", "demographics", "produced",
        "household", "institutional", "dist_buys", "dist_sales",
        "hungry", "unmet", "closures", "farms", "validation_passed"}
    assert got["contract_trigger.py"] == set()
    assert got["spot_settlement.py"] == {
        "market_validation_passed", "market_validation_gaps"}
    assert got["tax_payment.py"] == {
        "gov_tax_validation_passed", "gov_tax_validation_gaps"}
    assert got["tool_chain.py"] == {
        "tools_worn_total", "tools_bought_via_market_total",
        "tools_pool_drawn_total", "tools_producer_cash_total"}


def test_duplicate_figures_key_raises_naming_key_and_modules():
    outputs = [
        ("canonical.py", {"figures": {"ops": 1}, "report": {}, "csvs": []}),
        ("spot_settlement.py", {"figures": {"ops": 2}, "report": {},
                                "csvs": []}),
    ]
    with pytest.raises(ValueError) as excinfo:
        RDC._merge_lane_outputs(outputs)
    assert "'ops'" in str(excinfo.value)
    assert "canonical.py" in str(excinfo.value)
    assert "spot_settlement.py" in str(excinfo.value)


def test_duplicate_report_section_raises_naming_key_and_modules():
    outputs = [
        ("canonical.py", {"figures": {}, "report": {"baseline": {}}, "csvs": []}),
        ("tax_payment.py", {"figures": {}, "report": {"baseline": {}},
                            "csvs": []}),
    ]
    with pytest.raises(ValueError) as excinfo:
        RDC._merge_lane_outputs(outputs)
    assert "'baseline'" in str(excinfo.value)
    assert "canonical.py" in str(excinfo.value)
    assert "tax_payment.py" in str(excinfo.value)


def test_assemble_rejects_unknown_figures_key():
    figures = {key: 0 for key in RDC._FIGURES_KEY_ORDER}
    figures["invented_key"] = 1
    with pytest.raises(ValueError):
        RDC._assemble_figures(figures)

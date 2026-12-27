"""Lane D sheriff reader (register 6314): policy moves day37 both
seeds, courts detection chain proved, petty $ assessed=paid+unpaid
paid0 untracked offender, R21 census-only. Trace-only, no dial."""
import types
from world_sim.neutral_gen import TOWN_IRON
from world_sim.courts import Court, JusticeWorld, detection_probability
from world_sim.market import Distributor


def _world(off=False):
    w = JusticeWorld(seed=20261024)
    w.day = 10
    w._lane_d_off = off
    court = Court(entity_id="court_test_d", town=TOWN_IRON,
                  jurisdiction="town",
                  name=f"Town Court — {TOWN_IRON} — Disputes",
                  status="operating", charter_day=1, formed_day=1,
                  staff=6.0)
    w.courts.append(court)
    return w, court


def test_detection_counterfactual_identity():
    # Non-iron eff0, iron eff9, base1.0 and austerity base0.5.
    assert detection_probability(0.0, 0.8) == 0.1667
    assert detection_probability(0.0, 1.0) == 0.2
    assert detection_probability(0.0, 1.2) == 0.2308
    assert round(detection_probability(0.0, 1.2)
                 - detection_probability(0.0, 0.8), 4) == 0.0641
    assert detection_probability(9.0, 0.8) == 0.3939
    assert detection_probability(9.0, 1.2) == 0.4286
    assert round(detection_probability(9.0, 1.2)
                 - detection_probability(9.0, 0.8), 4) == 0.0347
    # Base 0.5 rows: factor 0.4 vs 0.6, delta recomputed.
    assert detection_probability(0.0, 0.4) == 0.0909
    assert detection_probability(0.0, 0.6) == 0.1304
    # Cap/clamp vacuous siblings: max patrol 15 prob below 0.60 clamp.
    assert detection_probability(9.0, 1.2) < 0.60
    # White-collar sheriff independence sibling.
    from world_sim.courts import audit_detection_probability
    assert audit_detection_probability(0.6) == 0.26


def test_factor_identity_refresh_and_base_reset_filed():
    w, _ = _world()
    gov = w.gov
    counties = gov.registry.counties_in_order()
    cid = counties[0]
    county = gov.governments[cid]
    for policy, base in ((0.8, 1.0), (1.0, 1.0), (1.2, 1.0),
                         (0.8, 0.5), (1.2, 0.5)):
        county.policies["sheriff_policy"] = policy
        gov.sheriff_base[cid] = base
        gov._refresh_factors()
        assert gov.sheriff_factor[cid] == min(1.2, base * policy)
    # Cap-equal never truncation: base set {0.5,1.0} max product 1.2.
    assert min(1.2, 1.0 * 1.2) == 1.2


def test_attempt_trace_forced_and_off_leakage(monkeypatch):
    for off in (False, True):
        w, _ = _world(off=off)
        gov = w.gov
        counties = gov.registry.counties_in_order()
        for cid in counties:
            gov.governments[cid].policies["sheriff_policy"] = 1.2
            gov.sheriff_base[cid] = 1.0
        gov._refresh_factors()
        monkeypatch.setattr(w.cw, "town_grievance", lambda town: 0.9)
        draws = iter([0.0, 100.0, 0.0] * 20)
        w.rng = types.SimpleNamespace(
            random=lambda: 0.0, uniform=lambda a, b: 100.0)
        w._generate_crimes()
        tr = w.lane_d_trace()
        if off:
            assert w.lane_d_rows == [] and tr["attempts"] == 0
        else:
            assert tr["attempts"] >= 1 and tr["proved"]
            assert tr["policy_ne1_rows"] == tr["attempts"]
            assert tr["factor_ne1_rows"] == tr["attempts"]
            assert tr["delta_min"] > 0
            assert tr["caught"] + tr["uncaught"] == tr["attempts"]


def test_petty_decision_dollar_identity_paid_zero():
    w, court = _world()
    d = w._file_dispute("petty_crime", TOWN_IRON, f"Store — {TOWN_IRON}",
                        f"Offender — {TOWN_IRON}", "Retail", "Retail",
                        100.0, "petty loss", 0.9)
    d.is_crime = True
    d.crime_amount = 100.0
    w._decide_case(court, d)
    assert d.outcome == "punished_petty"
    tr = w.lane_d_trace()
    assert tr["proved"] and tr["decisions"] == 1
    assert tr["fine_assessed"] == 150.0 and tr["fine_paid"] == 0.0
    assert tr["fine_unpaid"] == 150.0
    assert tr["rest_assessed"] == 100.0 and tr["rest_paid"] == 0.0
    assert tr["rest_unpaid"] == 100.0
    assert abs(tr["fee_assessed"] - tr["fee_paid"]
               - tr["fee_unpaid"]) <= 1e-6
    row = [r for r in w.lane_d_rows if r["link"] == "petty_decision"][0]
    assert row["payer"] == f"Offender — {TOWN_IRON}"
    assert row["rest_payee"] == f"Store — {TOWN_IRON}"
    assert row["fine_payee"]


def test_tampers_red_and_validate_gap():
    w, court = _world()
    d = w._file_dispute("petty_crime", TOWN_IRON, f"Store — {TOWN_IRON}",
                        f"Offender — {TOWN_IRON}", "Retail", "Retail",
                        100.0, "petty loss", 0.9)
    d.is_crime = True
    d.crime_amount = 100.0
    w._decide_case(court, d)
    assert w.lane_d_trace()["proved"]
    # Fine mint / petty paid without payer.
    w.lane_d_rows[-1]["fine_paid"] += 1.0
    assert not w.lane_d_trace()["proved"]
    _, _, gaps = w.validate()
    assert any("lane_d" in g for g in gaps)
    w.lane_d_rows[-1]["fine_paid"] -= 1.0
    # Uncapped factor / detection without patrol attempt tamper.
    w._lane_d_record({"day": 10, "link": "attempt", "town": TOWN_IRON,
                      "county": "", "policy": 1.2, "base": 1.0,
                      "factor": 1.44, "eff": 0.0,
                      "prob": detection_probability(0.0, 1.44),
                      "prob_lo": detection_probability(0.0, 0.8),
                      "prob_hi": detection_probability(0.0, 1.2),
                      "delta": detection_probability(0.0, 1.2)
                      - detection_probability(0.0, 0.8),
                      "amount": 100.0, "caught": True})
    assert not w.lane_d_trace()["proved"]


def test_r21_census_only_and_market_wording():
    d = Distributor(dist_id="d_test", company_id="c_test", name="x",
                    town=TOWN_IRON, good="tools", formed_day=0)
    assert d.status in ("operating", "closed")
    assert not hasattr(d, "mothball")
    assert d.closed_day is None and d.close_reason == ""
    import world_sim.market as market_mod
    src = open(market_mod.__file__).read()
    assert "NO MARKET-LAYER READER" in src
    assert "sheriff_policy has NO READER" not in src
    # AU sheriff-live tamper: police county activity is a divergence.
    from world_sim.gt_australia import AU_PROFILE
    from world_sim.ground_truth_pilot import CountyActivity, CountyAudit
    assert not AU_PROFILE.county_function_live("police")
    audit = CountyAudit(AU_PROFILE)
    audit.record(CountyActivity(day=1, town=TOWN_IRON,
                                 function="police", value=10.0))
    assert len(audit.divergences()) == 1

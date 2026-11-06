"""Voting v1 records-phase tests: records only, no behaviour.

Scope: design voting-design-decisions-2026-10-28.md sections 0-16
plus voting-tribunal-constants-2026-10-29.md section 16. No test here
counts a vote, certifies a result, seats a holder, or moves a policy:
counting, certification, candidacy, campaign finance, vote effects on
policy, and removal procedures are OUT of this phase. Twin-run
identity is checked on records, not on outcomes.
"""

import pytest

from world_sim.governments import GovernmentsWorld
from world_sim.voting import (
    REGIME_HOLDING_DEFAULT,
    REGIME_KINDS,
    AgeCohortFranchise,
    AppointerRecord,
    Ballot,
    BallotMeasure,
    BallotTally,
    CohortCount,
    CouncilMember,
    CouncilRecord,
    CouncilSession,
    CouncilVoteRecord,
    ConstituencyNode,
    ElectionEvent,
    HeadTenure,
    MotionQueueEntry,
    PollingAccessRecord,
    RegencyRecord,
    RegimeHistoryEntry,
    RegimeRecord,
    ResidencyRecord,
    TermRecord,
    VoterRoll,
    VoterRollSnapshot,
    VotingRecords,
    aggregate_roll,
    attached_records,
    canonical_hash,
    council_seats,
    early_election_days,
    election_id_for,
    franchise_eligible,
    franchise_population_total,
    next_polling_year,
    polling_year_matches,
    scheduled_election_days,
    validate_constituency_tree,
)


@pytest.fixture
def world():
    return GovernmentsWorld(seed=20261024)


def test_regime_taxonomy_and_holding_default(world):
    assert REGIME_KINDS == (
        "democratic", "council_elected", "hereditary", "appointed",
        "force_held",
    )
    assert REGIME_HOLDING_DEFAULT == "appointed"
    assert world.governments
    for gov in world.governments.values():
        assert gov.regime_kind == "appointed"
        assert gov.selection_method == "appointed"
        assert gov.appointer_id is None
        assert gov.parent_gov_id is None


def test_voting_attached_empty(world):
    assert isinstance(world.voting, VotingRecords)
    assert world.voting.regimes == {}
    assert world.voting.ballots == {}
    assert world.voting.terms == {}
    assert attached_records(world) is world.voting
    assert attached_records(object()) is None


def test_regime_record_append_only():
    record = RegimeRecord(
        entity_id="gov-1", regime_kind="appointed", regime_set_day=0,
        regime_set_by="legacy_hold",
        regime_history=[RegimeHistoryEntry(
            kind="appointed", from_day=0, to_day=None,
            cause="formation silent", authorizing_record_id="form-1")],
    )
    record.append_history(RegimeHistoryEntry(
        kind="democratic", from_day=1440, to_day=None,
        cause="first certified election", authorizing_record_id="el-1"))
    assert record.regime_history[-1].kind == "democratic"
    assert record.regime_history[0].to_day is None
    with pytest.raises(ValueError):
        record.append_history(RegimeHistoryEntry(
            kind="democratic", from_day=100, to_day=None,
            cause="backwards", authorizing_record_id="x"))
    with pytest.raises(ValueError):
        RegimeRecord(entity_id="g", regime_kind="monarchy",
                     regime_set_day=0, regime_set_by="formation")
    with pytest.raises(ValueError):
        RegimeRecord(entity_id="g", regime_kind="appointed",
                     regime_set_day=0, regime_set_by="decree")
    with pytest.raises(ValueError):
        RegimeHistoryEntry(kind="appointed", from_day=10, to_day=5,
                           cause="bad", authorizing_record_id="x")


def test_roll_snapshot_hash_canonical():
    cohorts_a = [CohortCount("c1", 100), CohortCount("c2", 50)]
    cohorts_b = [CohortCount("c2", 50), CohortCount("c1", 100)]
    assert VoterRollSnapshot.compute_hash(cohorts_a) == \
        VoterRollSnapshot.compute_hash(cohorts_b)
    assert VoterRollSnapshot.compute_hash(cohorts_a) != \
        VoterRollSnapshot.compute_hash([CohortCount("c1", 101),
                                        CohortCount("c2", 50)])
    snap = VoterRollSnapshot(
        election_id="gov-1:180", snapshot_day=150, eligible_count=150,
        eligible_by_cohort=cohorts_a,
        roll_hash=VoterRollSnapshot.compute_hash(cohorts_a))
    assert snap.roll_hash == canonical_hash([["c1", 100], ["c2", 50]])
    with pytest.raises(ValueError):
        VoterRollSnapshot(election_id="e", snapshot_day=150,
                          eligible_count=151, eligible_by_cohort=cohorts_a)
    with pytest.raises(ValueError):
        VoterRoll(roll_id="r", gov_id="g", settlement_id="s",
                  constituency_id="c", eligible_count=10,
                  eligible_by_cohort=[CohortCount("c1", 9)])


def test_calendar_offsets():
    days = scheduled_election_days(0)
    assert days["filing_open_day"] == 90
    assert days["filing_close_day"] == 179
    assert days["roll_snapshot_day"] == 150
    assert days["polling_day"] == 180
    assert days["certification_day"] == 194
    assert days["term_start_day"] == 195
    assert days["polling_day"] - days["roll_snapshot_day"] == 30
    days4 = scheduled_election_days(4)
    assert days4["polling_day"] - days["polling_day"] == 1440


def test_calendar_stagger():
    assert polling_year_matches(0, "country")
    assert not polling_year_matches(1, "country")
    assert polling_year_matches(2, "state")
    assert polling_year_matches(1, "county")
    assert polling_year_matches(3, "town", cohort=3)
    assert not polling_year_matches(3, "town", cohort=0)
    assert next_polling_year(1, "country") == 4
    assert next_polling_year(0, "town", cohort=2) == 2
    with pytest.raises(ValueError):
        polling_year_matches(0, "planet")


def test_early_election_schedule():
    days = early_election_days(1000)
    assert days["filing_open_day"] == 1000
    assert days["filing_close_day"] == 1059
    assert days["roll_snapshot_day"] == 1060
    assert days["polling_day"] == 1090
    assert days["certification_day"] == 1104
    assert days["term_start_day"] == 1105


def test_council_seat_bands():
    assert council_seats("town", 1999) == 5
    assert council_seats("town", 2000) == 7
    assert council_seats("town", 9999) == 7
    assert council_seats("town", 10000) == 9
    assert council_seats("town", 199999) == 13
    assert council_seats("town", 999999) == 17
    assert council_seats("town", 1000000) == 21
    assert council_seats("county", 99999) == 15
    assert council_seats("county", 100000) == 25
    assert council_seats("county", 1999999) == 35
    assert council_seats("county", 9999999) == 51
    assert council_seats("county", 10000000) == 75
    assert council_seats("state", 0) == 101
    assert council_seats("country", 0) == 301
    assert council_seats("organisation", 49) == 5
    assert council_seats("organisation", 50) == 7
    assert council_seats("organisation", 500) == 9
    with pytest.raises(ValueError):
        council_seats("town", -1)
    with pytest.raises(ValueError):
        council_seats("planet", 100)


def test_ballot_measure_hash_deterministic():
    assert BallotMeasure.hash_question("q") == canonical_hash("q")
    assert BallotMeasure.hash_question("q") == BallotMeasure.hash_question("q")
    assert BallotMeasure.hash_question("q") != BallotMeasure.hash_question("r")
    with pytest.raises(ValueError):
        BallotMeasure(measure_id="m", gov_id="g", scope="lottery",
                      question_text_hash="x")


def test_ballot_tally_validation_and_no_winner():
    tally = BallotTally(ballot_id="b1", eligible=100, cast=80,
                       per_option={"yes": 50, "no": 20}, blank=6, spoiled=4)
    assert tally.valid == 70
    assert tally.abstentions == 20
    assert not hasattr(tally, "winner")
    assert "voter_id" not in tally.per_option
    with pytest.raises(ValueError):
        BallotTally(ballot_id="b", eligible=100, cast=81,
                    per_option={"yes": 50, "no": 20}, blank=6, spoiled=4)
    with pytest.raises(ValueError):
        BallotTally(ballot_id="b", eligible=10, cast=11,
                    per_option={"yes": 11})
    with pytest.raises(ValueError):
        BallotTally(ballot_id="b", eligible=10, cast=5,
                    per_option={"yes": -1, "no": 6})
    ballot = Ballot(ballot_id="b1", gov_id="g", election_id="g:180",
                    measure_id="m", day_open=180, day_close=180)
    assert ballot.status == "scheduled"
    with pytest.raises(ValueError):
        Ballot(ballot_id="b", gov_id="g", election_id="g:180",
               measure_id="m", day_open=10, day_close=9)


def test_council_record_validation():
    members = [CouncilMember("m1", "l1", 0, 1),
               CouncilMember("m2", "l1", 1, 2)]
    council = CouncilRecord(council_id="c1", gov_id="g", level="town",
                            seats=5, members=members, speaker_id="m1")
    assert council.speaker_id == "m1"
    with pytest.raises(ValueError):
        CouncilRecord(council_id="c", gov_id="g", level="town", seats=1,
                      members=members)
    with pytest.raises(ValueError):
        CouncilRecord(council_id="c", gov_id="g", level="town", seats=5,
                      members=[CouncilMember("m1", "l1", 0),
                               CouncilMember("m1", "l2", 0)])
    with pytest.raises(ValueError):
        CouncilRecord(council_id="c", gov_id="g", level="planet", seats=5)
    session = CouncilSession(session_id="s1", council_id="c1",
                             session_day=200, motion_ids=["mo1"])
    assert session.motion_ids == ["mo1"]


def test_motion_defer_lapse():
    motion = MotionQueueEntry(motion_id="mo1", council_id="c1",
                              motion_type="ordinary", filed_day=100,
                              session_day=103)
    motion.defer()
    assert motion.status == "deferred"
    motion.defer()
    assert motion.status == "deferred"
    motion.defer()
    assert motion.status == "lapsed"
    with pytest.raises(ValueError):
        motion.defer()
    with pytest.raises(ValueError):
        MotionQueueEntry(motion_id="mo", council_id="c",
                         motion_type="ordinary", filed_day=100,
                         session_day=102)
    with pytest.raises(ValueError):
        MotionQueueEntry(motion_id="mo", council_id="c",
                         motion_type="veto", filed_day=100,
                         session_day=110)


def test_council_vote_quorum_derived():
    vote = CouncilVoteRecord(
        gov_id="g", council_id="c1", session_day=200, motion_id="mo1",
        motion_type="ordinary", yes=3, no=2, abstain=1, absent=1,
        filled_seats=7, outcome="pass")
    assert vote.quorum_met is True
    assert vote.outcome == "pass"
    no_quorum = CouncilVoteRecord(
        gov_id="g", council_id="c1", session_day=200, motion_id="mo2",
        motion_type="ordinary", yes=2, no=1, abstain=0, absent=4,
        filled_seats=7, outcome="deferred")
    assert no_quorum.quorum_met is False
    with pytest.raises(ValueError):
        CouncilVoteRecord(
            gov_id="g", council_id="c1", session_day=200, motion_id="mo",
            motion_type="ordinary", yes=1, no=0, abstain=0, absent=0,
            filled_seats=7, outcome="carried")


def test_election_event_id_rule():
    event = ElectionEvent(
        election_id="gov-1:180", gov_id="gov-1", level="town",
        regime_kind_at_polling="democratic", polling_day=180,
        term_start_day=195, seats_contested=5, status="scheduled")
    assert election_id_for("gov-1", 180) == "gov-1:180"
    assert event.seats_contested == 5
    with pytest.raises(ValueError):
        ElectionEvent(
            election_id="wrong", gov_id="gov-1", level="town",
            regime_kind_at_polling="democratic", polling_day=180,
            term_start_day=195, seats_contested=5)
    with pytest.raises(ValueError):
        ElectionEvent(
            election_id="gov-1:180", gov_id="gov-1", level="town",
            regime_kind_at_polling="democratic", polling_day=180,
            term_start_day=195, seats_contested=5, status="certified")


def test_polling_access_record():
    place = PollingAccessRecord(
        place_id="p1", constituency_id="c1", settlement_id="s1",
        station_exists=True, distance_km=2.5)
    assert place.station_exists is True
    with pytest.raises(ValueError):
        PollingAccessRecord(place_id="p", constituency_id="c",
                            settlement_id="s", station_exists=True,
                            distance_km=-1.0)


def test_term_record_length_and_holdover():
    term = TermRecord(gov_id="g", council_id="c1", term_number=0,
                      term_start_day=195, term_end_day=1635,
                      head_id="h1", how_seated="legacy", status="holdover")
    assert term.term_end_day - term.term_start_day == 1440
    with pytest.raises(ValueError):
        TermRecord(gov_id="g", council_id="c1", term_number=0,
                   term_start_day=195, term_end_day=1636)
    with pytest.raises(ValueError):
        TermRecord(gov_id="g", council_id="c1", term_number=0,
                   term_start_day=195, term_end_day=1635,
                   how_seated="lottery")


def test_head_tenure_counts():
    short = HeadTenure(head_id="h", gov_id="g", consecutive_terms=1,
                       days_as_head_in_term=720)
    assert short.counts_toward_limit is False
    long = HeadTenure(head_id="h", gov_id="g", consecutive_terms=1,
                      days_as_head_in_term=721)
    assert long.counts_toward_limit is True
    with pytest.raises(ValueError):
        HeadTenure(head_id="h", gov_id="g", consecutive_terms=-1)


def test_franchise_predicate_boundaries():
    assert franchise_eligible(18, 90) is True
    assert franchise_eligible(17, 900) is False
    assert franchise_eligible(18, 89) is False
    assert franchise_eligible(30, 90, custodial=True) is False
    assert franchise_eligible(30, 90, incapacity=True) is False


def test_residency_and_franchise_link():
    record = ResidencyRecord(
        subject_id="cohort-1", subject_kind="cohort", polity_id="p",
        settlement_id="s", continuous_residence_days=91,
        residence_start_day=0)
    assert franchise_eligible(30, record.continuous_residence_days) is True
    with pytest.raises(ValueError):
        ResidencyRecord(subject_id="x", subject_kind="faction",
                        polity_id="p", settlement_id="s",
                        continuous_residence_days=10,
                        residence_start_day=0)
    links = [
        AgeCohortFranchise("child", 0, 17, 100),
        AgeCohortFranchise("straddle", 16, 20, 50),
        AgeCohortFranchise("adult", 18, 64, 200),
    ]
    assert links[0].franchise_population == 0
    assert links[1].franchise_population == 0
    assert links[2].franchise_population == 200
    assert franchise_population_total(links) == 200


def test_constituency_aggregation():
    nodes = {
        "country": ConstituencyNode(
            node_id="country", level="country",
            child_ids=["state"], eligible_count=10),
        "state": ConstituencyNode(
            node_id="state", level="state", parent_id="country",
            child_ids=["town"], eligible_count=20),
        "town": ConstituencyNode(
            node_id="town", level="town", parent_id="state",
            eligible_count=30),
    }
    validate_constituency_tree(nodes)
    assert aggregate_roll(nodes, "country") == 60
    assert aggregate_roll(nodes, "town") == 30
    broken = dict(nodes)
    broken["town"] = ConstituencyNode(
        node_id="town", level="town", parent_id="state",
        child_ids=["ghost"], eligible_count=30)
    with pytest.raises(ValueError):
        validate_constituency_tree(broken)
    cyclic = {
        "a": ConstituencyNode(node_id="a", level="town", child_ids=["b"],
                              eligible_count=1),
        "b": ConstituencyNode(node_id="b", level="town", parent_id="a",
                              child_ids=["a"], eligible_count=1),
    }
    with pytest.raises(ValueError):
        aggregate_roll(cyclic, "a")


def test_regency_and_appointer_records(world):
    regency = RegencyRecord(gov_id="g", regent_id="r1",
                            heir_presumptive_id="h1", start_day=100)
    world.voting.add_regency(regency)
    assert regency.reason == "incapacity"
    with pytest.raises(ValueError):
        RegencyRecord(gov_id="g", regent_id="r", heir_presumptive_id="h",
                      start_day=100, end_day=50)
    appointer = AppointerRecord(entity_id="g", appointer_id="parent-gov",
                                parent_id="parent-gov", appointment_day=10,
                                charter_term_fixed=True)
    world.voting.add_appointer(appointer)
    assert world.voting.appointers["g"].charter_term_fixed is True


def test_voting_records_duplicate_refused(world):
    record = RegimeRecord(entity_id="g", regime_kind="appointed",
                          regime_set_day=0, regime_set_by="legacy_hold")
    world.voting.add_regime(record)
    with pytest.raises(ValueError):
        world.voting.add_regime(record)
    roll = VoterRoll(roll_id="r1", gov_id="g", settlement_id="s",
                     constituency_id="c", eligible_count=0)
    world.voting.add_roll(roll)
    with pytest.raises(ValueError):
        world.voting.add_roll(roll)


def test_twin_run_record_identity():
    def build():
        records = VotingRecords()
        records.add_regime(RegimeRecord(
            entity_id="g", regime_kind="appointed", regime_set_day=0,
            regime_set_by="legacy_hold"))
        records.add_roll_snapshot(VoterRollSnapshot(
            election_id="g:180", snapshot_day=150, eligible_count=150,
            eligible_by_cohort=[CohortCount("c1", 100),
                                CohortCount("c2", 50)],
            roll_hash=VoterRollSnapshot.compute_hash(
                [CohortCount("c1", 100), CohortCount("c2", 50)])))
        return records
    first, second = build(), build()
    assert first.roll_snapshots["g:180"].roll_hash == \
        second.roll_snapshots["g:180"].roll_hash
    assert first.regimes["g"].regime_kind == second.regimes["g"].regime_kind


def test_records_do_not_move_policy(world):
    before = {gid: dict(gov.policies)
              for gid, gov in world.governments.items()}
    world.voting.add_regime(RegimeRecord(
        entity_id="g", regime_kind="democratic", regime_set_day=0,
        regime_set_by="formation"))
    world.voting.add_ballot(Ballot(
        ballot_id="b1", gov_id="g", election_id="g:180", measure_id="m",
        day_open=180, day_close=180))
    world.voting.add_tally(BallotTally(
        ballot_id="b1", eligible=100, cast=80,
        per_option={"yes": 50, "no": 20}, blank=6, spoiled=4))
    assert world.policy_changes == []
    after = {gid: dict(gov.policies)
             for gid, gov in world.governments.items()}
    assert after == before


def test_step_leaves_voting_records_empty(world):
    world.step()
    world.step()
    records = world.voting
    assert records.ballots == {}
    assert records.tallies == {}
    assert records.elections == {}
    assert records.terms == {}
    assert records.council_votes == {}

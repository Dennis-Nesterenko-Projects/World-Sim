"""Adjudicated verdict record (roadmap Step 0, F6 stub, glue only).

One entry per decided dispute, persisted past the archive window.
Each entry carries dispute entity_id, town, kind, outcome,
decided_day. The record lives in this module, owned by F6.

Feeding: JusticeWorld calls VerdictRecord.append at the decision
sites (hearing outcome, dismissal on delay) and withdraw on
appeal. The record holds frozen copies of the decision fields,
not references to live Dispute objects, so a decided dispute
leaving the live list in _archive_disputes leaves its record
entry untouched: zero loss past the archive window.

Frozen append interface: append(entry) and withdraw(entity_id)
are the ONLY mutations. append inserts a new entry or replaces
the entry for the same entity_id (a re-decision after appeal
supersedes the earlier verdict; exactly one entry per dispute).
withdraw removes the entry when a decided dispute is appealed
(it is no longer decided). No other method writes. The reader
never writes. No new dispute kinds, no verdict re-decision, no
governance, no threshold change lives here: kinds and outcomes
are the closed sets the live courts code already writes.

The reader (VerdictReader) computes daily stepped totals BY
OUTCOME AND TOWN from the record, never from a default, and
reconciles three integer-exact identities against a live
JusticeWorld: record total equals decided_total; record counts
by outcome/town equal live-decided plus archived counts; the
record subset past the archive window equals the courts archive
counts. Verdict counts are integers, exact (tolerance 0). The
reader touches no money figure.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# Closed sets from the live courts code (courts.py): the six
# dispute kinds and the nine outcomes the decision sites write.
# Appending anything outside these sets fails closed.
DISPUTE_KINDS = (
    "permit",
    "contract",
    "loan",
    "labour",
    "petty_crime",
    "white_collar",
)
VERDICT_OUTCOMES = (
    "dismissed_on_delay",
    "punished_white_collar",
    "punished_petty",
    "acquitted",
    "permit_reversed",
    "permit_upheld",
    "award",
    "settle",
    "dismiss",
)


@dataclass(frozen=True)
class VerdictEntry:
    """One decided dispute, frozen at decision time."""

    entity_id: str
    town: str
    kind: str
    outcome: str
    decided_day: int

    def __post_init__(self) -> None:
        if not self.entity_id:
            raise ValueError("verdict entry needs an entity_id")
        if not self.town:
            raise ValueError("verdict entry needs a town")
        if self.kind not in DISPUTE_KINDS:
            raise ValueError(f"unknown dispute kind: {self.kind!r}")
        if self.outcome not in VERDICT_OUTCOMES:
            raise ValueError(f"unknown verdict outcome: {self.outcome!r}")
        if int(self.decided_day) < 1:
            raise ValueError("verdict decided_day must be >= 1")

    def to_dict(self) -> Dict[str, object]:
        return {
            "entity_id": self.entity_id,
            "town": self.town,
            "kind": self.kind,
            "outcome": self.outcome,
            "decided_day": int(self.decided_day),
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, object]) -> "VerdictEntry":
        return cls(
            entity_id=str(raw["entity_id"]),
            town=str(raw["town"]),
            kind=str(raw["kind"]),
            outcome=str(raw["outcome"]),
            decided_day=int(raw["decided_day"]),  # type: ignore[arg-type]
        )


class VerdictRecord:
    """One entry per decided dispute, keyed by dispute entity_id."""

    def __init__(self, entries: Optional[List[VerdictEntry]] = None):
        self._entries: Dict[str, VerdictEntry] = {}
        for entry in entries or []:
            self._entries[entry.entity_id] = entry

    # -- frozen append interface (the only mutations) -------------

    def append(self, entry: VerdictEntry) -> bool:
        """Record a verdict; replace the entry for a re-decided dispute.

        Returns True when the entity_id was new, False when an
        earlier verdict for the same dispute was superseded.
        Exactly one entry per dispute is kept at all times.
        """
        is_new = entry.entity_id not in self._entries
        self._entries[entry.entity_id] = entry
        return is_new

    def withdraw(self, entity_id: str) -> bool:
        """Remove the entry when a decided dispute is appealed.

        Returns True when an entry was removed, False when there
        was none (the dispute was never recorded as decided).
        """
        if entity_id in self._entries:
            del self._entries[entity_id]
            return True
        return False

    # -- reads -------------------------------------------------------

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, entity_id: str) -> bool:
        return entity_id in self._entries

    def get(self, entity_id: str) -> Optional[VerdictEntry]:
        return self._entries.get(entity_id)

    @property
    def entries(self) -> List[VerdictEntry]:
        """All entries, sorted by entity_id (deterministic order)."""
        return [self._entries[k] for k in sorted(self._entries)]

    def count_by_outcome(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for entry in self._entries.values():
            out[entry.outcome] = out.get(entry.outcome, 0) + 1
        return out

    def count_by_town(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for entry in self._entries.values():
            out[entry.town] = out.get(entry.town, 0) + 1
        return out

    def count_by_kind(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for entry in self._entries.values():
            out[entry.kind] = out.get(entry.kind, 0) + 1
        return out

    def count_by_outcome_town(self) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {}
        for entry in self._entries.values():
            out.setdefault(entry.outcome, {})[entry.town] = (
                out.setdefault(entry.outcome, {}).get(entry.town, 0) + 1
            )
        return out

    def archived_subset(
        self, day: int, archive_window_days: int
    ) -> List[VerdictEntry]:
        """Entries past the archive window on a given day.

        Same boundary as JusticeWorld._archive_disputes:
        day - decided_day >= archive_window_days.
        """
        return [
            e
            for e in self.entries
            if day - e.decided_day >= archive_window_days
        ]

    def fingerprint(self) -> str:
        """sha256 of the canonical entry list (A/B determinism)."""
        canon = json.dumps(
            [e.to_dict() for e in self.entries], sort_keys=True
        )
        return hashlib.sha256(canon.encode("utf-8")).hexdigest()

    # -- state -------------------------------------------------------

    def to_state(self) -> List[Dict[str, object]]:
        return [e.to_dict() for e in self.entries]

    @classmethod
    def from_state(
        cls, raw: List[Dict[str, object]]
    ) -> "VerdictRecord":
        return cls([VerdictEntry.from_dict(d) for d in raw])

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, VerdictRecord):
            return NotImplemented
        return self._entries == other._entries


@dataclass(frozen=True)
class VerdictDayRecord:
    """One stepped day of the verdict reader, from the record."""

    day: int
    total: int
    decided_today: int
    by_outcome: Dict[str, int] = field(default_factory=dict)
    by_town: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return {
            "day": self.day,
            "total": self.total,
            "decided_today": self.decided_today,
            "by_outcome": dict(self.by_outcome),
            "by_town": dict(self.by_town),
        }


def _counts_equal(
    left: Dict[str, int], right: Dict[str, int]
) -> int:
    """Largest absolute integer diff between two count dicts."""
    worst = 0
    for key in set(left) | set(right):
        worst = max(worst, abs(int(left.get(key, 0)) - int(right.get(key, 0))))
    return worst


class VerdictReader:
    """Daily stepped verdict totals computed FROM the record.

    Step once per day, after the courts world steps. totals()
    raises ValueError before the first step: there is no live
    value to read yet, and a default would be a lie.
    """

    def __init__(
        self,
        record: VerdictRecord,
        courts: object = None,
        archive_window_days: Optional[int] = None,
    ):
        self.record = record
        self.courts = courts
        self.archive_window_days = archive_window_days
        self.rows: List[VerdictDayRecord] = []

    def step(self, day: int) -> VerdictDayRecord:
        by_outcome = self.record.count_by_outcome()
        by_town = self.record.count_by_town()
        decided_today = sum(
            1 for e in self.record.entries if e.decided_day == day
        )
        row = VerdictDayRecord(
            day=int(day),
            total=len(self.record),
            decided_today=decided_today,
            by_outcome=dict(by_outcome),
            by_town=dict(by_town),
        )
        self.rows.append(row)
        return row

    def reconcile(self, day: int) -> Dict[str, object]:
        """Three integer-exact identities against the courts world.

        (1) record total equals courts decided_total.
        (2) record counts by outcome/town equal live-decided plus
            archived counts.
        (3) the record subset past the archive window equals the
            courts archive counts by outcome/town.
        All diffs are integers; every identity demands 0.
        Returns the diffs and verdicts; needs courts attached.
        """
        if self.courts is None:
            raise ValueError("verdict reader has no courts world to reconcile against")
        courts = self.courts
        live_decided = courts.decided_cases()  # type: ignore[attr-defined]
        live_by_outcome: Dict[str, int] = {}
        live_by_town: Dict[str, int] = {}
        for dispute in live_decided:
            if dispute.outcome:
                live_by_outcome[dispute.outcome] = (
                    live_by_outcome.get(dispute.outcome, 0) + 1
                )
            live_by_town[dispute.town] = live_by_town.get(dispute.town, 0) + 1
        archived_by_outcome = {
            str(k): int(v)
            for k, v in dict(
                courts._archived_by_outcome  # type: ignore[attr-defined]
            ).items()
        }
        archived_by_town = {
            str(k): int(v)
            for k, v in dict(
                courts._archived_by_town  # type: ignore[attr-defined]
            ).items()
        }
        want_outcome: Dict[str, int] = {}
        for key in set(live_by_outcome) | set(archived_by_outcome):
            want_outcome[key] = live_by_outcome.get(key, 0) + archived_by_outcome.get(key, 0)
        want_town: Dict[str, int] = {}
        for key in set(live_by_town) | set(archived_by_town):
            want_town[key] = live_by_town.get(key, 0) + archived_by_town.get(key, 0)
        out: Dict[str, object] = {
            "day": int(day),
            "record_total": len(self.record),
            "decided_total": int(courts.decided_total),  # type: ignore[attr-defined]
            "total_diff": abs(
                len(self.record) - int(courts.decided_total)  # type: ignore[attr-defined]
            ),
            "outcome_diff": _counts_equal(
                self.record.count_by_outcome(), want_outcome
            ),
            "town_diff": _counts_equal(
                self.record.count_by_town(), want_town
            ),
        }
        if self.archive_window_days is not None:
            subset = self.record.archived_subset(day, self.archive_window_days)
            sub_outcome: Dict[str, int] = {}
            sub_town: Dict[str, int] = {}
            for entry in subset:
                sub_outcome[entry.outcome] = sub_outcome.get(entry.outcome, 0) + 1
                sub_town[entry.town] = sub_town.get(entry.town, 0) + 1
            out["archived_subset_total"] = len(subset)
            out["archived_total"] = int(courts._archived_disputes)  # type: ignore[attr-defined]
            out["archive_total_diff"] = abs(
                len(subset) - int(courts._archived_disputes)  # type: ignore[attr-defined]
            )
            out["archive_outcome_diff"] = _counts_equal(
                sub_outcome, archived_by_outcome
            )
            out["archive_town_diff"] = _counts_equal(
                sub_town, archived_by_town
            )
            out["archive_identity"] = bool(
                out["archive_total_diff"] == 0
                and out["archive_outcome_diff"] == 0
                and out["archive_town_diff"] == 0
            )
        out["identity"] = bool(
            out["total_diff"] == 0
            and out["outcome_diff"] == 0
            and out["town_diff"] == 0
            and out.get("archive_identity", True) is True
        )
        return out

    def totals(self) -> Dict[str, object]:
        """Latest stepped totals; raises before the first step."""
        if not self.rows:
            raise ValueError("verdict reader has no stepped day yet; no live value")
        row = self.rows[-1]
        out: Dict[str, object] = {
            "days_read": len(self.rows),
            "day": row.day,
            "verdicts_total": row.total,
            "decided_today": row.decided_today,
            "by_outcome": dict(row.by_outcome),
            "by_town": dict(row.by_town),
            "verdict_days_nonzero": sum(
                1 for r in self.rows if r.decided_today > 0
            ),
            "verdict_days_changed": sum(
                1
                for i, r in enumerate(self.rows)
                if r.decided_today > 0
                or (i > 0 and r.total != self.rows[i - 1].total)
            ),
            "money_touched": "none",
            "record_fingerprint": self.record.fingerprint(),
        }
        if self.courts is not None:
            out["reconciliation"] = self.reconcile(row.day)
        return out

    def validate(self) -> tuple:
        """Reader verdict: rows self-consistent, identities exact."""
        checks: List[str] = []
        gaps: List[str] = []
        for row in self.rows:
            if sum(row.by_outcome.values()) != row.total:
                gaps.append(
                    f"day {row.day}: by-outcome sums "
                    f"{sum(row.by_outcome.values())} != total {row.total}"
                )
            if sum(row.by_town.values()) != row.total:
                gaps.append(
                    f"day {row.day}: by-town sums "
                    f"{sum(row.by_town.values())} != total {row.total}"
                )
        if self.rows and not gaps:
            checks.append(
                f"verdict reader: {len(self.rows)} stepped days, "
                f"by-outcome and by-town sums equal the total each day"
            )
        if self.courts is not None and self.rows:
            rec = self.reconcile(self.rows[-1].day)
            if rec["identity"] is True:
                checks.append(
                    f"verdict reader: record reconciles to courts exactly "
                    f"(total {rec['record_total']} == decided_total "
                    f"{rec['decided_total']}, outcome/town diffs 0, "
                    f"archive subset diffs 0)"
                )
            else:
                gaps.append(f"verdict reader: reconciliation failed: {rec}")
        return (not gaps), checks, gaps

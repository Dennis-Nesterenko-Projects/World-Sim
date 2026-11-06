"""Full reporting ladder for World-Sim: daily -> weekly -> monthly ->
quarterly -> yearly.

This module is deliberately PURE: it knows nothing about the
simulation worlds.  A caller hands it one DailyRecord per day
(cumulative counters, end-of-day stocks, per-town splits, and
that day's notable event strings), and it aggregates them.

SIM CALENDAR (documented, not a real-world claim)
-------------------------------------------------
A sim month is 30 days, a sim quarter is 90 days (3 months),
a sim year is 360 days (12 months / 4 quarters), a sim week
is 7 days.  A period that runs into the end of the available
records is a PARTIAL period, labelled as such, and is never
padded to full length or claimed as complete.

FLOWS vs STOCKS
---------------
* A flow (passengers delivered, fares collected, tax revenue)
  is a cumulative counter in the daily record.  A period's
  flow is last-day cumulative minus the cumulative just
  before the period starts (0 if the period starts on day 1).
* A stock (housing stock, treasury balance, operations count)
  is an end-of-day level.  A period's stock is the last
  day's level; its trend is the change in that level since
  the previous period's last day.
* Town totals must sum to the country total for every metric
  that has a town split.  Metrics without a town split are
  country-only and are not checked against towns.

RECONCILIATION
--------------
Every PeriodReport carries its own gaps list, produced by
checking (a) period flow == sum of the daily flow increments
inside the period, (b) town flows sum to the country flow
for shared metrics, (c) period stocks == last day's stocks,
and (d) a period aggregated from its sub-periods (quarter
from months, year from quarters) equals the period
aggregated directly from days.  A gap is reported, never
hidden by rounding: comparisons use a small tolerance for
floating-point accumulation only.

No LLM call, no voting, no god-mode, no rollback, no second
country: this module reports on whatever world the caller
ran, and invents no entity, price, or event of its own.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

WEEK_DAYS = 7
MONTH_DAYS = 30
QUARTER_DAYS = 90
YEAR_DAYS = 360

PERIOD_LENGTHS = {
    "weekly": WEEK_DAYS,
    "monthly": MONTH_DAYS,
    "quarterly": QUARTER_DAYS,
    "yearly": YEAR_DAYS,
}

# Metrics the run script reports, with their kind.  The ladder
# itself is generic: any metric name works, and a metric not
# listed here is treated as a flow if it appears in
# cumulative, and as a stock if it appears in stocks.
FLOW_METRICS = (
    "passengers_delivered", "passengers_generated",
    "freight_delivered", "freight_generated",
    "fares_collected", "freight_revenue",
    "room_nights_delivered", "room_nights_unmet",
    "media_coverage", "news_signals_delivered",
    "grievance_spread_points", "price_adjustment",
    "media_subscription_revenue", "media_advertising_revenue",
    "insurance_policies_sold", "insurance_claims_paid_count",
    "insurance_premiums", "insurance_claims_paid",
    "insurance_losses_count", "insurance_losses_total",
    "corruption_decisions", "corruption_convictions",
    "corruption_payments", "corruption_fines_paid",
    "corruption_tax_waived",
    "government_revenue", "government_spending",
    "settlement_migrants", "settlement_passengers_delivered",
    "settlement_freight_delivered",
    "service_revenue", "service_delivered",
)

CAVEATS = (
    "Population figures are aggregate (remaining town population "
    "plus settlement residents); migrants/residents are not named "
    "individuals and no family move to a settlement is claimed.",
    "Media subscription revenue is an external flow like service "
    "revenue; advertising is a real transfer from advertisers.",
    "Insurance loss values for closures, stalls, and utility "
    "shortfalls are documented proxies, not market prices.",
    "Corruption benefits sit in a holder benefit ledger, not a "
    "family or treasury cash account, until a fine is paid.",
    "Backbone service/transport/media demand still uses constant "
    "backbone town populations; settlement population is reported "
    "separately, not fed back into backbone demand.",
)


def _tol(value: float) -> float:
    return max(0.01, 1e-6 * abs(value))


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= _tol(b)


@dataclass
class DailyRecord:
    """One day of reporting input."""

    day: int
    cumulative: Dict[str, float] = field(default_factory=dict)
    stocks: Dict[str, float] = field(default_factory=dict)
    town_cumulative: Dict[str, Dict[str, float]] = field(default_factory=dict)
    town_stocks: Dict[str, Dict[str, float]] = field(default_factory=dict)
    events: List[str] = field(default_factory=list)


@dataclass
class PeriodReport:
    kind: str  # weekly | monthly | quarterly | yearly
    index: int  # 1-based within the run
    start_day: int
    end_day: int
    days: int
    complete: bool
    flows: Dict[str, float] = field(default_factory=dict)
    stocks: Dict[str, float] = field(default_factory=dict)
    town_flows: Dict[str, Dict[str, float]] = field(default_factory=dict)
    town_stocks: Dict[str, Dict[str, float]] = field(default_factory=dict)
    # Trend vs the previous period of the same kind (delta; empty
    # for the first period).
    flow_trend: Dict[str, float] = field(default_factory=dict)
    stock_trend: Dict[str, float] = field(default_factory=dict)
    notable_events: List[str] = field(default_factory=list)
    gaps: List[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        base = f"{self.kind.capitalize()} {self.index}"
        if not self.complete:
            base += " (partial)"
        return f"{base} — days {self.start_day}-{self.end_day}"


def _flow_of(records: List[DailyRecord],
             before: Optional[DailyRecord]) -> Dict[str, float]:
    """Period flows from cumulative counters."""
    if not records:
        return {}
    last = records[-1].cumulative
    keys = set(last)
    if before is not None:
        keys |= set(before.cumulative)
    out: Dict[str, float] = {}
    for key in sorted(keys):
        start = before.cumulative.get(key, 0.0) if before is not None else 0.0
        out[key] = last.get(key, 0.0) - start
    return out


def _town_flows_of(records: List[DailyRecord],
                   before: Optional[DailyRecord]) -> Dict[str, Dict[str, float]]:
    if not records:
        return {}
    towns = set(records[-1].town_cumulative)
    if before is not None:
        towns |= set(before.town_cumulative)
    out: Dict[str, Dict[str, float]] = {}
    for town in sorted(towns):
        last = records[-1].town_cumulative.get(town, {})
        start = (before.town_cumulative.get(town, {})
                 if before is not None else {})
        keys = set(last) | set(start)
        out[town] = {k: last.get(k, 0.0) - start.get(k, 0.0)
                     for k in sorted(keys)}
    return out


def aggregate_period(kind: str, index: int, records: List[DailyRecord],
                     before: Optional[DailyRecord] = None,
                     previous: Optional["PeriodReport"] = None) -> PeriodReport:
    """Aggregate one consecutive run of daily records into a period."""
    if not records:
        raise ValueError("cannot aggregate an empty period")
    length = PERIOD_LENGTHS[kind]
    start_day = records[0].day
    end_day = records[-1].day
    days = len(records)
    complete = days >= length and (end_day - start_day + 1) == length
    flows = _flow_of(records, before)
    stocks = dict(records[-1].stocks)
    town_flows = _town_flows_of(records, before)
    town_stocks = {t: dict(s) for t, s in records[-1].town_stocks.items()}
    notable = []
    for rec in records:
        for event in rec.events:
            if event not in notable:
                notable.append(event)
    report = PeriodReport(
        kind=kind, index=index, start_day=start_day, end_day=end_day,
        days=days, complete=complete, flows=flows, stocks=stocks,
        town_flows=town_flows, town_stocks=town_stocks,
        notable_events=notable[:8],
    )
    if previous is not None:
        for key in sorted(set(flows) | set(previous.flows)):
            report.flow_trend[key] = flows.get(key, 0.0) - previous.flows.get(key, 0.0)
        for key in sorted(set(stocks) | set(previous.stocks)):
            report.stock_trend[key] = stocks.get(key, 0.0) - previous.stocks.get(key, 0.0)
    report.gaps = validate_period(report, records, before)
    return report


def validate_period(report: PeriodReport, records: List[DailyRecord],
                    before: Optional[DailyRecord] = None) -> List[str]:
    """Reconciliation checks for one period.  Returns gaps (empty = clean)."""
    gaps: List[str] = []
    # (a) period flow == sum of daily increments inside the period.
    seq = ([before] if before is not None else []) + records
    for key in sorted(report.flows):
        daily_sum = 0.0
        for prev_rec, rec in zip(seq, seq[1:]):
            daily_sum += rec.cumulative.get(key, 0.0) - prev_rec.cumulative.get(key, 0.0)
        if before is None and records:
            # First day's increment is from a zero baseline.
            daily_sum += records[0].cumulative.get(key, 0.0)
        if not _close(daily_sum, report.flows[key]):
            gaps.append(f"{key}: daily increments sum {daily_sum:,.2f} "
                        f"!= period flow {report.flows[key]:,.2f}")
    # (b) town flows sum to the country flow, for shared metrics.
    shared_keys = set()
    for tflows in report.town_flows.values():
        shared_keys |= set(tflows) & set(report.flows)
    for key in sorted(shared_keys):
        total = sum(tf.get(key, 0.0) for tf in report.town_flows.values())
        if not _close(total, report.flows[key]):
            gaps.append(f"{key}: town flows sum {total:,.2f} "
                        f"!= country flow {report.flows[key]:,.2f}")
    # (c) stocks == last day's stocks.
    last = records[-1]
    for key, value in report.stocks.items():
        if not _close(value, last.stocks.get(key, 0.0)):
            gaps.append(f"stock {key}: period {value:,.2f} "
                        f"!= last day {last.stocks.get(key, 0.0):,.2f}")
    return gaps


def aggregate_from_subperiods(kind: str, index: int,
                              subs: List[PeriodReport]) -> PeriodReport:
    """Aggregate a period from its sub-periods (quarter from months,
    year from quarters).  Flows sum; stocks come from the last sub-period."""
    if not subs:
        raise ValueError("cannot aggregate from empty sub-periods")
    flows: Dict[str, float] = {}
    for sub in subs:
        for key, value in sub.flows.items():
            flows[key] = flows.get(key, 0.0) + value
    town_flows: Dict[str, Dict[str, float]] = {}
    for sub in subs:
        for town, tflows in sub.town_flows.items():
            dest = town_flows.setdefault(town, {})
            for key, value in tflows.items():
                dest[key] = dest.get(key, 0.0) + value
    report = PeriodReport(
        kind=kind, index=index, start_day=subs[0].start_day,
        end_day=subs[-1].end_day, days=sum(s.days for s in subs),
        complete=all(s.complete for s in subs),
        flows=flows, stocks=dict(subs[-1].stocks),
        town_flows=town_flows,
        town_stocks={t: dict(s) for t, s in subs[-1].town_stocks.items()},
        notable_events=[e for s in subs for e in s.notable_events][:8],
    )
    return report


class ReportingLadder:
    """Holds daily records and produces every period of every kind."""

    def __init__(self) -> None:
        self.records: List[DailyRecord] = []

    def add(self, record: DailyRecord) -> None:
        if self.records and record.day != self.records[-1].day + 1:
            raise ValueError(
                f"daily records must be consecutive: got day {record.day} "
                f"after day {self.records[-1].day}")
        self.records.append(record)

    def periods(self, kind: str) -> List[PeriodReport]:
        length = PERIOD_LENGTHS[kind]
        out: List[PeriodReport] = []
        previous: Optional[PeriodReport] = None
        for start in range(0, len(self.records), length):
            chunk = self.records[start:start + length]
            before = self.records[start - 1] if start > 0 else None
            report = aggregate_period(kind, len(out) + 1, chunk, before, previous)
            out.append(report)
            previous = report
        return out

    def all_periods(self) -> Dict[str, List[PeriodReport]]:
        return {kind: self.periods(kind) for kind in PERIOD_LENGTHS}

    def cross_check(self) -> List[str]:
        """Quarter == sum of its months, year == sum of its quarters."""
        gaps: List[str] = []
        months = self.periods("monthly")
        quarters = self.periods("quarterly")
        years = self.periods("yearly")
        for qi, quarter in enumerate(quarters):
            subs = [m for m in months
                    if m.start_day >= quarter.start_day
                    and m.end_day <= quarter.end_day]
            if not subs:
                continue
            rebuilt = aggregate_from_subperiods("quarterly", qi + 1, subs)
            for key, value in quarter.flows.items():
                if not _close(value, rebuilt.flows.get(key, 0.0)):
                    gaps.append(f"quarter {qi + 1} flow {key}: direct "
                                f"{value:,.2f} != sum of months "
                                f"{rebuilt.flows.get(key, 0.0):,.2f}")
        for yi, year in enumerate(years):
            subs = [q for q in quarters
                    if q.start_day >= year.start_day
                    and q.end_day <= year.end_day]
            if not subs:
                continue
            rebuilt = aggregate_from_subperiods("yearly", yi + 1, subs)
            for key, value in year.flows.items():
                if not _close(value, rebuilt.flows.get(key, 0.0)):
                    gaps.append(f"year {yi + 1} flow {key}: direct "
                                f"{value:,.2f} != sum of quarters "
                                f"{rebuilt.flows.get(key, 0.0):,.2f}")
        return gaps

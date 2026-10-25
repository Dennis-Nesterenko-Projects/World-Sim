"""Calendar-aware weekly and monthly reporting over immutable event history."""
from __future__ import annotations

import calendar
from collections import Counter
from typing import Iterable


def month_ranges(year: int = 1) -> list[tuple[int, int, int]]:
    """Return (month, first_sim_day, exclusive_end_sim_day) for a 365-day year."""
    cursor = 0
    ranges = []
    for month in range(1, 13):
        days = calendar.monthrange(2025 if year % 4 else 2024, month)[1]
        if year % 4:
            days = 28 if month == 2 else days
        ranges.append((month, cursor, cursor + days))
        cursor += days
    return ranges


def summarize_period(events: Iterable, transitions: Iterable, start: int, end: int) -> dict:
    events = [event for event in events if start <= event.time < end]
    reportable_events = [event for event in events if event.significance >= 0.05]
    transitions = [record for record in transitions if start <= record.simulation_time < end]
    evaporation_loss = sum(
        max(0.0, float(record.old_value) - float(record.new_value))
        for record in transitions
        if record.attribute in {"water_level", "storage"}
        and record.reason and "evaporation" in record.reason
    )
    precipitation_gain = sum(
        max(0.0, float(record.new_value) - float(record.old_value))
        for record in transitions
        if record.attribute in {"water_level", "storage"}
        and record.reason and "precipitation" in record.reason
    )
    return {
        "events": reportable_events,
        "transitions": transitions,
        "event_types": Counter(event.event_type for event in reportable_events),
        "evaporation_loss": evaporation_loss,
        "precipitation_gain": precipitation_gain,
    }

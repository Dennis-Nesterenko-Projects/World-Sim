from __future__ import annotations
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class TimeResolution(str, Enum):
    HOURLY = "hourly"        # 1/24 day
    DAILY = "daily"          # 1.0 day
    MONTHLY = "monthly"      # 30.0 days
    ANNUAL = "annual"        # 365.0 days
    DECADAL = "decadal"      # 3650.0 days


class SimulationClock(BaseModel):
    """
    Multi-timescale simulation clock with adaptive time resolution.
    Default time unit is days (1.0 = 1 simulation day).
    """
    current_time: float = 0.0
    resolution: TimeResolution = TimeResolution.DAILY
    step_size: float = 1.0  # in days
    total_steps: int = 0

    def set_resolution(self, res: TimeResolution) -> None:
        self.resolution = res
        if res == TimeResolution.HOURLY:
            self.step_size = 1.0 / 24.0
        elif res == TimeResolution.DAILY:
            self.step_size = 1.0
        elif res == TimeResolution.MONTHLY:
            self.step_size = 30.0
        elif res == TimeResolution.ANNUAL:
            self.step_size = 365.0
        elif res == TimeResolution.DECADAL:
            self.step_size = 3650.0

    def advance(self, delta_time: Optional[float] = None) -> float:
        advance_by = delta_time if delta_time is not None else self.step_size
        self.current_time += advance_by
        self.total_steps += 1
        return self.current_time

    def advance_to(self, target_time: float) -> float:
        if target_time < self.current_time:
            raise ValueError(f"Cannot advance clock backwards from {self.current_time} to {target_time}.")
        self.current_time = target_time
        self.total_steps += 1
        return self.current_time

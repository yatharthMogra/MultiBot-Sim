"""Core simulation entities for MultiBot-Sim."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import random


class RobotStatus(str, Enum):
    IDLE = "IDLE"
    BUSY = "BUSY"
    DOWN = "DOWN"


class ResourceState(str, Enum):
    UP = "UP"
    DOWN = "DOWN"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETE = "COMPLETE"


@dataclass(slots=True)
class Task:
    id: str
    required_resource: str
    base_duration: float
    priority: int
    arrival_time: float
    batch_id: str = "batch-0"
    sequence_index: int = 0
    status: TaskStatus = TaskStatus.PENDING
    assigned_robot: str | None = None
    assigned_resource: str | None = None
    start_time: float | None = None
    finish_time: float | None = None
    sampled_duration: float | None = None
    starvation_flagged: bool = False

    def sample_duration(self, rng: random.Random, sigma: float = 0.3) -> float:
        """Sample stochastic processing duration using lognormal noise."""
        sigma = max(0.01, sigma)
        multiplier = rng.lognormvariate(0.0, sigma)
        duration = max(0.01, self.base_duration * multiplier)
        self.sampled_duration = duration
        return duration


@dataclass(slots=True)
class Robot:
    id: str
    status: RobotStatus = RobotStatus.IDLE
    current_task: str | None = None


@dataclass(slots=True)
class Resource:
    id: str
    capacity: int = 1
    failure_rate: float = 0.0
    mean_repair_time: float = 0.0
    state: ResourceState = ResourceState.UP
    busy_count: int = 0
    assigned_robots: set[str] = field(default_factory=set)

    def has_capacity(self) -> bool:
        return self.state == ResourceState.UP and self.busy_count < self.capacity


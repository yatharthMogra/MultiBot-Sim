"""Discrete-event simulation engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import heapq
import random
from typing import Any, Protocol

from multibot.entities import Task
from multibot.state_manager import StateManager


class EventType(str, Enum):
    TASK_ARRIVAL = "TASK_ARRIVAL"
    TASK_START = "TASK_START"
    TASK_FINISH = "TASK_FINISH"
    RESOURCE_FAILURE = "RESOURCE_FAILURE"
    RESOURCE_RECOVERY = "RESOURCE_RECOVERY"


@dataclass(order=True, slots=True)
class Event:
    time: float
    sequence: int
    event_type: EventType = field(compare=False)
    payload: dict[str, Any] = field(compare=False, default_factory=dict)


class SchedulerProtocol(Protocol):
    def propose_assignments(
        self,
        now: float,
        state_manager: StateManager,
        rng: random.Random,
    ) -> list[dict[str, Any]]:
        """Return task assignments as dicts."""


class SimulationEngine:
    """Runs the event loop and applies side effects in time order."""

    def __init__(
        self,
        state_manager: StateManager,
        scheduler: SchedulerProtocol,
        random_seed: int = 42,
        duration_sigma: float = 0.3,
    ) -> None:
        self.state_manager = state_manager
        self.scheduler = scheduler
        self.clock = 0.0
        self._event_queue: list[Event] = []
        self._sequence = 0
        self.rng = random.Random(random_seed)
        self.duration_sigma = duration_sigma

    def schedule_event(
        self,
        time: float,
        event_type: EventType,
        payload: dict[str, Any] | None = None,
    ) -> None:
        payload = payload or {}
        self._sequence += 1
        heapq.heappush(
            self._event_queue,
            Event(time=time, sequence=self._sequence, event_type=event_type, payload=payload),
        )

    def run(self, until_time: float | None = None) -> None:
        while self._event_queue:
            event = heapq.heappop(self._event_queue)
            if until_time is not None and event.time > until_time:
                heapq.heappush(self._event_queue, event)
                break
            self.clock = event.time
            self._handle_event(event)
        final_time = until_time if until_time is not None else self.clock
        self.state_manager.finalize_resource_accounting(final_time)

    def _handle_event(self, event: Event) -> None:
        handlers = {
            EventType.TASK_ARRIVAL: self._on_task_arrival,
            EventType.TASK_START: self._on_task_start,
            EventType.TASK_FINISH: self._on_task_finish,
            EventType.RESOURCE_FAILURE: self._on_resource_failure,
            EventType.RESOURCE_RECOVERY: self._on_resource_recovery,
        }
        handlers[event.event_type](event.payload)

    def _on_task_arrival(self, payload: dict[str, Any]) -> None:
        self.state_manager.mark_task_arrival(payload["task_id"], self.clock)
        self._schedule_ready_work()

    def _on_task_start(self, payload: dict[str, Any]) -> None:
        task_id = payload["task_id"]
        robot_id = payload["robot_id"]
        resource_id = payload["resource_id"]
        duration = float(payload["duration"])
        self.state_manager.start_task(task_id, robot_id, resource_id, self.clock, duration)
        self.schedule_event(
            time=self.clock + duration,
            event_type=EventType.TASK_FINISH,
            payload={"task_id": task_id},
        )

    def _on_task_finish(self, payload: dict[str, Any]) -> None:
        self.state_manager.finish_task(payload["task_id"], self.clock)
        self._schedule_ready_work()

    def _on_resource_failure(self, payload: dict[str, Any]) -> None:
        self.state_manager.mark_resource_failure(payload["resource_id"], self.clock)
        self._schedule_ready_work()

    def _on_resource_recovery(self, payload: dict[str, Any]) -> None:
        self.state_manager.mark_resource_recovery(payload["resource_id"], self.clock)
        self._schedule_ready_work()

    def _schedule_ready_work(self) -> None:
        self.state_manager.detect_starvation(self.clock)
        assignments = self.scheduler.propose_assignments(self.clock, self.state_manager, self.rng)
        for assignment in assignments:
            task = self.state_manager.tasks[assignment["task_id"]]
            duration = assignment.get("duration")
            if duration is None:
                duration = self._sample_duration(task)
            self.schedule_event(
                time=self.clock,
                event_type=EventType.TASK_START,
                payload={
                    "task_id": assignment["task_id"],
                    "robot_id": assignment["robot_id"],
                    "resource_id": assignment["resource_id"],
                    "duration": duration,
                },
            )

    def _sample_duration(self, task: Task) -> float:
        return task.sample_duration(self.rng, sigma=self.duration_sigma)

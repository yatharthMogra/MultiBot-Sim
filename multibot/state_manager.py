"""Global simulation state and metrics tracking."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

from multibot.entities import Resource, ResourceState, Robot, RobotStatus, Task, TaskStatus


@dataclass(slots=True)
class SimulationMetrics:
    completed_tasks: int = 0
    task_wait_times: list[float] = field(default_factory=list)
    task_processing_times: list[float] = field(default_factory=list)
    completion_times: list[float] = field(default_factory=list)
    starvation_events: list[dict[str, Any]] = field(default_factory=list)
    resource_busy_time: dict[str, float] = field(default_factory=dict)
    utilization_samples: list[dict[str, Any]] = field(default_factory=list)
    failure_logs: list[dict[str, Any]] = field(default_factory=list)
    recovery_logs: list[dict[str, Any]] = field(default_factory=list)
    event_log: list[dict[str, Any]] = field(default_factory=list)


class StateManager:
    """Owns simulation entities and metric side effects."""

    def __init__(self, starvation_threshold: float = 20.0) -> None:
        self.robots: dict[str, Robot] = {}
        self.resources: dict[str, Resource] = {}
        self.tasks: dict[str, Task] = {}
        self.ready_task_ids: deque[str] = deque()
        self.active_task_ids: set[str] = set()
        self.metrics = SimulationMetrics()
        self.starvation_threshold = starvation_threshold
        self._last_utilization_update = 0.0

    def add_robot(self, robot: Robot) -> None:
        self.robots[robot.id] = robot

    def add_resource(self, resource: Resource) -> None:
        self.resources[resource.id] = resource
        self.metrics.resource_busy_time.setdefault(resource.id, 0.0)

    def register_task(self, task: Task) -> None:
        self.tasks[task.id] = task

    def mark_task_arrival(self, task_id: str, now: float) -> None:
        task = self.tasks[task_id]
        task.arrival_time = now
        task.status = TaskStatus.PENDING
        self.ready_task_ids.append(task_id)
        self.log_event(now, "TASK_ARRIVAL", {"task_id": task_id})

    def remove_ready_task(self, task_id: str) -> None:
        self.ready_task_ids = deque(tid for tid in self.ready_task_ids if tid != task_id)

    def get_ready_tasks(self) -> list[Task]:
        return [self.tasks[tid] for tid in self.ready_task_ids]

    def get_available_robot_ids(self) -> list[str]:
        return [rid for rid, robot in self.robots.items() if robot.status == RobotStatus.IDLE]

    def get_available_resource_ids(self, resource_type: str) -> list[str]:
        resource = self.resources.get(resource_type)
        if resource and resource.has_capacity():
            return [resource.id]
        return []

    def start_task(
        self,
        task_id: str,
        robot_id: str,
        resource_id: str,
        now: float,
        duration: float,
    ) -> None:
        self._accumulate_resource_busy_time(now)
        task = self.tasks[task_id]
        robot = self.robots[robot_id]
        resource = self.resources[resource_id]
        task.status = TaskStatus.RUNNING
        task.assigned_robot = robot_id
        task.assigned_resource = resource_id
        task.start_time = now
        task.sampled_duration = duration
        robot.status = RobotStatus.BUSY
        robot.current_task = task_id
        resource.busy_count += 1
        resource.assigned_robots.add(robot_id)
        self.active_task_ids.add(task_id)
        self.remove_ready_task(task_id)
        self.metrics.task_wait_times.append(max(0.0, now - task.arrival_time))
        self.log_event(now, "TASK_START", {"task_id": task_id, "robot_id": robot_id, "resource_id": resource_id})
        self._snapshot_utilization(now)

    def finish_task(self, task_id: str, now: float) -> None:
        self._accumulate_resource_busy_time(now)
        task = self.tasks[task_id]
        if task.assigned_robot is None or task.assigned_resource is None or task.start_time is None:
            raise ValueError(f"Task {task_id} missing assignment details.")
        robot = self.robots[task.assigned_robot]
        resource = self.resources[task.assigned_resource]
        task.status = TaskStatus.COMPLETE
        task.finish_time = now
        self.metrics.completed_tasks += 1
        self.metrics.completion_times.append(now)
        self.metrics.task_processing_times.append(max(0.0, now - task.start_time))
        robot.status = RobotStatus.IDLE
        robot.current_task = None
        resource.busy_count = max(0, resource.busy_count - 1)
        resource.assigned_robots.discard(robot.id)
        self.active_task_ids.discard(task_id)
        self.log_event(now, "TASK_FINISH", {"task_id": task_id})
        self._snapshot_utilization(now)

    def mark_resource_failure(self, resource_id: str, now: float) -> None:
        self._accumulate_resource_busy_time(now)
        resource = self.resources[resource_id]
        resource.state = ResourceState.DOWN
        self.metrics.failure_logs.append({"time": now, "resource_id": resource_id})
        self.log_event(now, "RESOURCE_FAILURE", {"resource_id": resource_id})
        self._snapshot_utilization(now)

    def mark_resource_recovery(self, resource_id: str, now: float) -> None:
        self._accumulate_resource_busy_time(now)
        resource = self.resources[resource_id]
        resource.state = ResourceState.UP
        self.metrics.recovery_logs.append({"time": now, "resource_id": resource_id})
        self.log_event(now, "RESOURCE_RECOVERY", {"resource_id": resource_id})
        self._snapshot_utilization(now)

    def detect_starvation(self, now: float) -> None:
        for task_id in list(self.ready_task_ids):
            task = self.tasks[task_id]
            wait_time = max(0.0, now - task.arrival_time)
            if wait_time > self.starvation_threshold and not task.starvation_flagged:
                task.starvation_flagged = True
                self.metrics.starvation_events.append({"task_id": task.id, "time": now, "wait_time": wait_time})

    def log_event(self, now: float, event_type: str, payload: dict[str, Any]) -> None:
        self.metrics.event_log.append({"time": now, "event_type": event_type, "payload": payload})

    def finalize_resource_accounting(self, until_time: float) -> None:
        self._accumulate_resource_busy_time(until_time)
        self._snapshot_utilization(until_time)

    def _accumulate_resource_busy_time(self, now: float) -> None:
        delta = max(0.0, now - self._last_utilization_update)
        if delta <= 0.0:
            return
        for resource_id, resource in self.resources.items():
            if resource.busy_count > 0:
                self.metrics.resource_busy_time[resource_id] += delta * resource.busy_count
        self._last_utilization_update = now

    def _snapshot_utilization(self, now: float) -> None:
        snapshot = {
            "time": now,
            "resources": {
                rid: {
                    "busy_count": res.busy_count,
                    "capacity": res.capacity,
                    "state": res.state.value,
                }
                for rid, res in self.resources.items()
            },
        }
        self.metrics.utilization_samples.append(snapshot)

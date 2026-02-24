"""Scheduling policy implementations and assignment coordinator."""

from __future__ import annotations

from abc import ABC, abstractmethod
import random
from typing import Iterable

from multibot.entities import ResourceState, Task
from multibot.state_manager import StateManager


class SchedulerPolicy(ABC):
    @abstractmethod
    def sort_tasks(self, tasks: Iterable[Task]) -> list[Task]:
        """Return a new ordered task list for selection."""


class FIFOPolicy(SchedulerPolicy):
    def sort_tasks(self, tasks: Iterable[Task]) -> list[Task]:
        return sorted(tasks, key=lambda task: (task.arrival_time, task.id))


class PriorityPolicy(SchedulerPolicy):
    def sort_tasks(self, tasks: Iterable[Task]) -> list[Task]:
        return sorted(tasks, key=lambda task: (-task.priority, task.arrival_time, task.id))


class SPTPolicy(SchedulerPolicy):
    def sort_tasks(self, tasks: Iterable[Task]) -> list[Task]:
        return sorted(tasks, key=lambda task: (task.base_duration, task.arrival_time, task.id))


class Scheduler:
    """Matches ready tasks to available robots/resources based on policy."""

    def __init__(self, policy_name: str) -> None:
        policy_name = policy_name.lower()
        policy_map = {
            "fifo": FIFOPolicy(),
            "priority": PriorityPolicy(),
            "spt": SPTPolicy(),
        }
        if policy_name not in policy_map:
            raise ValueError(f"Unsupported policy: {policy_name}")
        self.policy_name = policy_name
        self.policy = policy_map[policy_name]

    def propose_assignments(
        self,
        now: float,
        state_manager: StateManager,
        rng: random.Random,
    ) -> list[dict[str, float | str]]:
        del now, rng
        ready_tasks = self.policy.sort_tasks(state_manager.get_ready_tasks())
        available_robots = sorted(state_manager.get_available_robot_ids())
        if not ready_tasks or not available_robots:
            return []

        planned_busy_by_resource = {rid: 0 for rid in state_manager.resources}
        for resource_id, resource in state_manager.resources.items():
            planned_busy_by_resource[resource_id] = resource.busy_count

        assignments: list[dict[str, float | str]] = []
        remaining_tasks = list(ready_tasks)
        for robot_id in available_robots:
            selected_index = self._find_assignable_task(remaining_tasks, state_manager, planned_busy_by_resource)
            if selected_index is None:
                break
            task = remaining_tasks.pop(selected_index)
            resource = state_manager.resources[task.required_resource]
            planned_busy_by_resource[resource.id] += 1
            assignments.append(
                {
                    "task_id": task.id,
                    "robot_id": robot_id,
                    "resource_id": resource.id,
                }
            )
        return assignments

    def _find_assignable_task(
        self,
        tasks: list[Task],
        state_manager: StateManager,
        planned_busy_by_resource: dict[str, int],
    ) -> int | None:
        for index, task in enumerate(tasks):
            resource = state_manager.resources.get(task.required_resource)
            if resource is None:
                continue
            if resource.state != ResourceState.UP:
                continue
            planned_busy = planned_busy_by_resource[resource.id]
            if planned_busy < resource.capacity:
                return index
        return None

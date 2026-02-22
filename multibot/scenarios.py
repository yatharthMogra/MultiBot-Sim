"""Predefined experiment scenarios."""

from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Any

from multibot.engine import EventType, SimulationEngine
from multibot.entities import Resource, Robot, Task
from multibot.state_manager import StateManager


@dataclass(slots=True)
class ScenarioBuildResult:
    total_tasks: int
    batch_ids: list[str]


def build_competing_batches_scenario(
    config: dict[str, Any],
    state_manager: StateManager,
    engine: SimulationEngine,
    rng: random.Random,
) -> ScenarioBuildResult:
    """Build the demo scenario with competing manufacturing batches."""
    _add_robots(config, state_manager)
    _add_resources(config, state_manager)
    result = _add_tasks(config, state_manager, engine, rng)
    _schedule_failures(config, state_manager, engine, rng)
    return result


def _add_robots(config: dict[str, Any], state_manager: StateManager) -> None:
    robot_count = int(config.get("robots", 8))
    for index in range(1, robot_count + 1):
        state_manager.add_robot(Robot(id=f"R{index}"))


def _add_resources(config: dict[str, Any], state_manager: StateManager) -> None:
    for item in config.get("resources", []):
        resource = Resource(
            id=str(item["id"]),
            capacity=int(item.get("capacity", 1)),
            failure_rate=float(item.get("failure_rate", 0.0)),
            mean_repair_time=float(item.get("mean_repair_time", 0.0)),
        )
        state_manager.add_resource(resource)


def _add_tasks(
    config: dict[str, Any],
    state_manager: StateManager,
    engine: SimulationEngine,
    rng: random.Random,
) -> ScenarioBuildResult:
    generation_cfg = config.get("task_generation", {})
    batch_count = int(generation_cfg.get("batch_count", 3))
    tasks_per_batch = int(generation_cfg.get("tasks_per_batch", 30))
    interarrival_mean = float(generation_cfg.get("interarrival_mean", 1.8))
    duration_mean = float(generation_cfg.get("duration_mean", 3.0))
    batch_priorities = list(generation_cfg.get("batch_priorities", [3, 2, 1]))
    sequence = ("A", "B", "C")

    total_tasks = 0
    batch_ids: list[str] = []
    for batch_idx in range(batch_count):
        batch_id = f"batch-{batch_idx + 1}"
        batch_ids.append(batch_id)
        priority = int(batch_priorities[batch_idx % len(batch_priorities)])
        clock = rng.uniform(0.0, 1.0) + (batch_idx * 2.5)
        for item_idx in range(tasks_per_batch):
            clock += rng.expovariate(1.0 / max(0.01, interarrival_mean))
            process_scale = rng.uniform(0.8, 1.2)
            for step_idx, station in enumerate(sequence):
                step_arrival = clock + (step_idx * rng.uniform(0.6, 1.8))
                task = Task(
                    id=f"{batch_id}-item-{item_idx + 1}-step-{step_idx + 1}",
                    required_resource=station,
                    base_duration=max(0.1, duration_mean * process_scale * (1.0 + step_idx * 0.1)),
                    priority=priority,
                    arrival_time=step_arrival,
                    batch_id=batch_id,
                    sequence_index=step_idx,
                )
                state_manager.register_task(task)
                engine.schedule_event(
                    time=step_arrival,
                    event_type=EventType.TASK_ARRIVAL,
                    payload={"task_id": task.id},
                )
                total_tasks += 1
    return ScenarioBuildResult(total_tasks=total_tasks, batch_ids=batch_ids)


def _schedule_failures(
    config: dict[str, Any],
    state_manager: StateManager,
    engine: SimulationEngine,
    rng: random.Random,
) -> None:
    sim_duration = float(config.get("simulation", {}).get("duration", 240.0))
    for resource in state_manager.resources.values():
        if resource.failure_rate <= 0.0:
            continue
        t = 0.0
        while t < sim_duration:
            t += rng.expovariate(max(1e-6, resource.failure_rate))
            if t >= sim_duration:
                break
            repair_time = rng.expovariate(1.0 / max(0.1, resource.mean_repair_time))
            recover_t = min(sim_duration, t + repair_time)
            engine.schedule_event(
                time=t,
                event_type=EventType.RESOURCE_FAILURE,
                payload={"resource_id": resource.id},
            )
            engine.schedule_event(
                time=recover_t,
                event_type=EventType.RESOURCE_RECOVERY,
                payload={"resource_id": resource.id},
            )
            t = recover_t

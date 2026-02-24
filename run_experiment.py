#!/usr/bin/env python3
"""CLI entrypoint for MultiBot-Sim experiments."""

from __future__ import annotations

import argparse
import json
import random
import pathlib
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import yaml

from multibot.engine import SimulationEngine
from multibot.scenarios import build_competing_batches_scenario
from multibot.scheduler import Scheduler
from multibot.state_manager import StateManager


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run MultiBot-Sim experiments.")
    parser.add_argument(
        "--policy",
        choices=("fifo", "priority", "spt"),
        default=None,
        help="Scheduling policy for this run.",
    )
    parser.add_argument(
        "--config",
        default="configs/default.yaml",
        help="Path to YAML config.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Override simulation random seed.",
    )
    return parser.parse_args()


def load_config(path: str) -> dict[str, Any]:
    config_path = pathlib.Path(path)
    with config_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def ensure_output_dirs(root: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    logs_dir = root / "logs"
    outputs_dir = root / "outputs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    outputs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir, outputs_dir


def summarize_metrics(state: StateManager, sim_duration: float) -> dict[str, float]:
    waits = state.metrics.task_wait_times
    throughput = (state.metrics.completed_tasks / sim_duration) * 60.0 if sim_duration > 0 else 0.0
    avg_wait = float(np.mean(waits)) if waits else 0.0
    p95_wait = float(np.percentile(waits, 95)) if waits else 0.0
    summary = {
        "completed_tasks": float(state.metrics.completed_tasks),
        "throughput_tasks_per_hour": throughput,
        "avg_wait": avg_wait,
        "p95_wait": p95_wait,
        "starvation_events": float(len(state.metrics.starvation_events)),
    }
    for resource_id, busy_time in state.metrics.resource_busy_time.items():
        capacity = max(1, state.resources[resource_id].capacity)
        denom = max(1e-6, sim_duration * capacity)
        summary[f"util_{resource_id}"] = busy_time / denom
    return summary


def write_event_log(path: pathlib.Path, state: StateManager) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for entry in state.metrics.event_log:
            handle.write(json.dumps(entry) + "\n")


def plot_throughput(path: pathlib.Path, completion_times: list[float], sim_duration: float, policy: str) -> None:
    plt.figure(figsize=(8, 4))
    times = sorted(completion_times)
    if times:
        completed = np.arange(1, len(times) + 1)
        plt.step(times, completed, where="post", label=policy.upper())
        plt.legend()
    plt.xlim(0, sim_duration)
    plt.xlabel("Sim time")
    plt.ylabel("Completed tasks")
    plt.title("Throughput vs time")
    plt.grid(alpha=0.2)
    plt.tight_layout()
    plt.savefig(path)
    plt.close()


def plot_utilization_heatmap(path: pathlib.Path, state: StateManager, policy: str) -> None:
    samples = state.metrics.utilization_samples
    resource_ids = sorted(state.resources)
    if not samples or not resource_ids:
        return
    matrix = np.zeros((len(resource_ids), len(samples)))
    for col, sample in enumerate(samples):
        for row, rid in enumerate(resource_ids):
            snapshot = sample["resources"][rid]
            matrix[row, col] = snapshot["busy_count"] / max(1, snapshot["capacity"])
    plt.figure(figsize=(9, 3))
    plt.imshow(matrix, aspect="auto", interpolation="nearest")
    plt.yticks(np.arange(len(resource_ids)), resource_ids)
    ticks = np.linspace(0, len(samples) - 1, min(6, len(samples)), dtype=int)
    labels = [f"{samples[pos]['time']:.1f}" for pos in ticks]
    plt.xticks(ticks, labels)
    plt.xlabel("Sim time")
    plt.title(f"Resource utilization heatmap ({policy.upper()})")
    plt.colorbar(label="Busy fraction")
    plt.tight_layout()
    plt.savefig(path)
    plt.close()


def plot_wait_distribution(path: pathlib.Path, state: StateManager, policy: str) -> None:
    waits_by_batch: dict[str, list[float]] = {}
    for task in state.tasks.values():
        if task.start_time is None:
            continue
        waits_by_batch.setdefault(task.batch_id, []).append(max(0.0, task.start_time - task.arrival_time))
    if not waits_by_batch:
        return
    labels = sorted(waits_by_batch)
    series = [waits_by_batch[label] for label in labels]
    plt.figure(figsize=(8, 4))
    plt.boxplot(series, tick_labels=labels, showfliers=False)
    plt.ylabel("Wait time")
    plt.title(f"Wait-time distribution by batch ({policy.upper()})")
    plt.tight_layout()
    plt.savefig(path)
    plt.close()


def print_summary(policy: str, summary: dict[str, float], total_tasks: int) -> None:
    print("\n=== MultiBot-Sim Summary ===")
    print(f"Policy: {policy}")
    print(f"Total tasks generated: {total_tasks}")
    print(f"Completed tasks: {int(summary['completed_tasks'])}")
    print(f"Throughput (tasks/hour): {summary['throughput_tasks_per_hour']:.2f}")
    print(f"Average wait time: {summary['avg_wait']:.2f}")
    print(f"P95 wait time: {summary['p95_wait']:.2f}")
    print(f"Starvation events: {int(summary['starvation_events'])}")
    util_keys = sorted(key for key in summary if key.startswith("util_"))
    for key in util_keys:
        print(f"{key.replace('util_', 'Utilization ')}: {summary[key] * 100:.1f}%")


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    chosen_policy = (args.policy or config.get("simulation", {}).get("policy", "fifo")).lower()
    random_seed = int(args.seed if args.seed is not None else config.get("random_seed", 42))
    sim_cfg = config.get("simulation", {})
    sim_duration = float(sim_cfg.get("duration", 240.0))
    starvation_threshold = float(sim_cfg.get("starvation_threshold", 20.0))
    duration_sigma = float(config.get("task_generation", {}).get("duration_sigma", 0.3))

    root = pathlib.Path(__file__).resolve().parent
    logs_dir, outputs_dir = ensure_output_dirs(root)
    rng = random.Random(random_seed)
    state = StateManager(starvation_threshold=starvation_threshold)
    scheduler = Scheduler(policy_name=chosen_policy)
    engine = SimulationEngine(
        state_manager=state,
        scheduler=scheduler,
        random_seed=random_seed,
        duration_sigma=duration_sigma,
    )

    scenario = build_competing_batches_scenario(config=config, state_manager=state, engine=engine, rng=rng)
    engine.run(until_time=sim_duration)

    summary = summarize_metrics(state, sim_duration)
    print_summary(chosen_policy, summary, scenario.total_tasks)

    write_event_log(logs_dir / f"{chosen_policy}_events.jsonl", state)
    with (outputs_dir / f"{chosen_policy}_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    plot_throughput(outputs_dir / f"{chosen_policy}_throughput.png", state.metrics.completion_times, sim_duration, chosen_policy)
    plot_utilization_heatmap(outputs_dir / f"{chosen_policy}_utilization_heatmap.png", state, chosen_policy)
    plot_wait_distribution(outputs_dir / f"{chosen_policy}_wait_distribution.png", state, chosen_policy)

    print(f"\nEvent log written to: {logs_dir / f'{chosen_policy}_events.jsonl'}")
    print(f"Metrics summary written to: {outputs_dir / f'{chosen_policy}_summary.json'}")
    print(f"Plots written under: {outputs_dir}")


if __name__ == "__main__":
    main()

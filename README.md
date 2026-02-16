# MultiBot-Sim - Discrete-Event Multi-Robot Scheduler

## 1. Overview
MultiBot-Sim is a Python-based discrete-event simulation framework for multi-robot scheduling over shared, capacity-limited resources. It lets you prototype and benchmark scheduling logic, resource-management strategies, and failure-handling behavior before deploying code to physical robots.

The simulator models:
- Fleets of virtual robots executing tasks that require shared stations.
- Stochastic task durations and configurable arrival patterns.
- Pluggable scheduling policies (FIFO, priority, SPT).
- Resource failures, recoveries, and their impact on throughput.

## 2. Why this exists
In real robotic manufacturing cells, mistakes in scheduling or resource management can be expensive. MultiBot-Sim provides a fast, safe sandbox to:
- Validate scheduling assumptions.
- Compare policies under realistic noise and failure modes.
- Explore starvation, load balancing, and recovery strategies.

## 3. Features
- Discrete-event simulation engine with a priority-queue event loop.
- Configurable fleets of robots, resources, and task arrival processes.
- Pluggable scheduling policies: FIFO, Priority-based, SPT.
- Central state manager tracking queues, resources, failures, and metrics.
- Matplotlib outputs for throughput, utilization, and wait-time distribution.

## 4. Quick start
```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
python run_experiment.py --policy fifo
```

## 5. Project structure
```text
multibot-sim/
  run_experiment.py
  multibot/
    __init__.py
    engine.py
    entities.py
    scheduler.py
    state_manager.py
    scenarios.py
  configs/
    default.yaml
  outputs/
  logs/
  requirements.txt
  README.md
```

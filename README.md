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

It is inspired by production-style multi-robot clusters running concurrent manufacturing batches with limited shared equipment.

## 3. Features
- Discrete-event simulation engine with a priority-queue event loop.
- Configurable fleets of robots, resources, and task arrival processes.
- Pluggable scheduling policies:
  - FIFO
  - Priority-based
  - Shortest processing time first (SPT)
- Central state manager tracking:
  - Robot/task queues and status
  - Resource reservations, failures, and recoveries
  - Metrics: throughput, wait times, utilization, and starvation events
- Simple dashboards:
  - Matplotlib plots for utilization and throughput
  - Structured logs for per-task timelines

## 4. Quick start
```bash
git clone https://github.com/yatharthMogra/multibot-sim.git
cd multibot-sim
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

Run the default demo experiment:

```bash
python run_experiment.py --policy fifo
python run_experiment.py --policy priority
python run_experiment.py --policy spt
```

Each run simulates competing batches over shared stations and writes:
- Event logs to `logs/`
- Metrics and plots to `outputs/`

## 5. Example output (demo)
- **Throughput plot**: Completed tasks over simulation time. SPT often improves average throughput but can increase starvation risk for long tasks.
- **Utilization heatmap**: Busy fraction of each station over time, useful for spotting bottlenecks and idle capacity.
- **Wait-time distribution**: Batch-level wait spread that highlights policy fairness trade-offs.

## 6. Project structure
```text
multibot-sim/
  run_experiment.py        # CLI entrypoint
  multibot/
    __init__.py
    engine.py              # event loop, simulation clock
    entities.py            # Robot, Resource, Task
    scheduler.py           # scheduling policies
    state_manager.py       # global state + metrics
    scenarios.py           # predefined experiment setups
  configs/
    default.yaml           # robots, resources, durations, failures
  outputs/
  logs/
  tests/
    test_scheduler_policies.py
  requirements.txt
  README.md
```

## 7. Configuration
Simulation parameters are defined in `configs/default.yaml`:
- Number of robots and resources
- Task arrival and duration distributions
- Failure and repair behavior
- Scheduling policy and starvation threshold

Example snippet:

```yaml
robots: 8
resources:
  - id: A
    capacity: 1
  - id: B
    capacity: 1
  - id: C
    capacity: 1
simulation:
  policy: fifo
  duration: 240.0
task_generation:
  interarrival_mean: 1.8
  duration_mean: 3.0
failure:
  enabled: true
```

## 8. Extending the simulator
- Add new policies by extending `SchedulerPolicy` in `multibot/scheduler.py`.
- Add new scenario generators in `multibot/scenarios.py`.
- Integrate with external systems by exporting schedules/metrics and replaying historical traces as task arrivals.

## 9. License
MIT or Apache-2.0.

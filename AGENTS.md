# AGENTS.md

## Cursor Cloud specific instructions

This is a standalone Python CLI simulation tool (MultiBot-Sim) with no external services or databases.

### Quick reference

- **Activate venv**: `source .venv/bin/activate`
- **Run simulation**: `python run_experiment.py --policy <fifo|priority|spt>` (outputs go to `logs/` and `outputs/`)
- **Run tests**: `python -m unittest discover tests/ -v`
- **Lint**: `python -m pyflakes multibot/ run_experiment.py tests/`
- **Config**: `configs/default.yaml` controls robots, resources, durations, failures, and policy

### Non-obvious notes

- The project uses `from __future__ import annotations` and Python 3.10+ union type syntax (`X | Y`). Python 3.10+ is required.
- Matplotlib outputs PNG plots to `outputs/`. The backend is `Agg` (non-interactive) by default in headless environments, so no display server is needed.
- The `logs/` and `outputs/` directories are auto-created by `run_experiment.py`.
- There is no `setup.py` or `pyproject.toml`; dependencies are solely managed via `requirements.txt`.
- `python3.12-venv` system package may need to be installed if missing (needed to create the virtualenv).

#!/usr/bin/env python3
"""CLI entrypoint for MultiBot-Sim experiments."""

from __future__ import annotations

import argparse
import pathlib
from typing import Any

import yaml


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
    return parser.parse_args()


def load_config(path: str) -> dict[str, Any]:
    config_path = pathlib.Path(path)
    with config_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    chosen_policy = args.policy or config.get("simulation", {}).get("policy", "fifo")
    print("MultiBot-Sim scaffold is ready.")
    print(f"Config: {args.config}")
    print(f"Policy: {chosen_policy}")
    print("Next step: core simulator engine implementation.")


if __name__ == "__main__":
    main()

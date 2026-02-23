"""Lightweight tests for scheduler policy ordering."""

from __future__ import annotations

import unittest

from multibot.entities import Task
from multibot.scheduler import FIFOPolicy, PriorityPolicy, SPTPolicy


def make_task(task_id: str, arrival: float, priority: int, duration: float) -> Task:
    return Task(
        id=task_id,
        required_resource="A",
        base_duration=duration,
        priority=priority,
        arrival_time=arrival,
        batch_id="batch-test",
    )


class SchedulerPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tasks = [
            make_task("t1", arrival=2.0, priority=1, duration=8.0),
            make_task("t2", arrival=1.0, priority=3, duration=6.0),
            make_task("t3", arrival=3.0, priority=2, duration=2.0),
        ]

    def test_fifo_orders_by_arrival(self) -> None:
        ordered = FIFOPolicy().sort_tasks(self.tasks)
        self.assertEqual([task.id for task in ordered], ["t2", "t1", "t3"])

    def test_priority_orders_highest_first(self) -> None:
        ordered = PriorityPolicy().sort_tasks(self.tasks)
        self.assertEqual([task.id for task in ordered], ["t2", "t3", "t1"])

    def test_spt_orders_by_shortest_duration(self) -> None:
        ordered = SPTPolicy().sort_tasks(self.tasks)
        self.assertEqual([task.id for task in ordered], ["t3", "t2", "t1"])


if __name__ == "__main__":
    unittest.main()

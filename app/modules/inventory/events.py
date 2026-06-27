"""Domain events published by the inventory module."""

from dataclasses import dataclass

from app.shared.events import Event


@dataclass
class TaskCreated(Event):
    task_id: int
    task_type: str
    order_id: int | None = None


@dataclass
class TaskCompleted(Event):
    task_id: int
    task_type: str
    worker_id: int

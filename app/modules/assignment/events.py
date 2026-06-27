"""Domain events published by the assignment module.

Other modules can react to these (e.g. inventory may care when a picking job
completes). When assignment becomes its own service, these become broker messages.
"""

from dataclasses import dataclass

from app.shared.events import Event


@dataclass
class JobCreated(Event):
    job_id: int
    job_type: str
    warehouse_id: int


@dataclass
class JobAssigned(Event):
    job_id: int
    job_type: str
    worker_id: int


@dataclass
class JobCompleted(Event):
    job_id: int
    job_type: str
    worker_id: int

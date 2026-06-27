"""Public business logic for the assignment module — the auto-assignment engine.

Two responsibilities:
    1. create_job(...)   — turn a trigger (event or manual request) into a job in
       the single work queue.
    2. try_auto_assign(...) — find a free, eligible worker and assign the job.

Eligibility = RBAC permission for the job_type (see JOB_TYPE_PERMISSION) +
warehouse access, resolved via user_auth.service. Availability = a worker whose
worker_availability row is AVAILABLE (and not already on a job). When no worker is
free, the job stays PENDING in the queue and is picked up when someone frees up.
"""

# Define service functions/classes here as features are built, e.g.:
#
# def create_job(db, job_type, source_type, source_id, warehouse_id, priority=0): ...
# def try_auto_assign(db, job_id) -> bool: ...
# def complete_job(db, job_id, worker_id) -> None: ...   # then pull next pending job

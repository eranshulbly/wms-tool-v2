"""Public business logic for the assignment module — the auto-assignment engine.

Responsibilities:
    1. create_job(...)      — turn a trigger (event or manual request) into a job
       in the single work queue.
    2. try_auto_assign(...) — find a free, eligible worker and assign the job.
    3. choose_job_type(...) — when a free worker is eligible for multiple job
       types, pick which type to give them, honouring the warehouse's
       AllocationPolicy (ratios / time-of-day).

Eligibility = RBAC permission for the job_type (see JOB_TYPE_PERMISSION) +
warehouse access, resolved via user_auth.service. Availability = a worker whose
worker_availability row is AVAILABLE. When no worker is free, the job stays
PENDING in the queue and is picked up when someone frees up.

Allocation policy (ratios / time-of-day):
    target_share(job_type) = weight / sum(active weights for now)
    actual_share(job_type) = recent assigned count for type / total recent (from `jobs`)
    choose the eligible type with pending jobs and the largest (target - actual)
    deficit. Over many assignments this converges to the configured mix, and
    time-windowed weights shift the mix by time of day automatically.
"""

# Define service functions/classes here as features are built, e.g.:
#
# def create_job(db, job_type, source_type, source_id, warehouse_id, priority=0): ...
# def try_auto_assign(db, job_id) -> bool: ...
# def complete_job(db, job_id, worker_id) -> None: ...        # then pull next pending job
#
# --- allocation policy helpers ---
# def active_policies(db, warehouse_id, at): ...              # rows whose window covers `at`
# def recent_allocation(db, warehouse_id, since): ...         # {job_type: count} from jobs
# def choose_job_type(eligible_types, policies, recent): ...  # deficit vs target share

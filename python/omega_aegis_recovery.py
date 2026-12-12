"""Read-only recovery inventory and confirmed transactional retry."""
import hashlib
import re
from omega_cpu_policy import check_admission
from omega_persistent_tasks import QueueChanged
from omega_backup import verify_database

def inventory(tasks):
    # Verify persisted reports, queued plans and scientific database schemas
    # before suggesting any resumption. This is a local checksum audit.
    audit=verify_database(tasks.store.path)
    preview=tasks.preview()
    return dict(schema=1,storage='verified',pending=preview['tasks'],
                retained_reports=audit['reports'],finished_tasks=audit['finished_tasks'],
                automatic_execution=False,requires_confirmation=True,
                resume_semantics='restart_uncommitted_task_from_beginning')

def resume(tasks,tuner,*,task_id,plan_sha256,confirm,events=None):
    if type(task_id) is not int or task_id<=0 or confirm is not True:
        raise ValueError('explicit recovery confirmation required')
    if not isinstance(plan_sha256,str) or not re.fullmatch('[0-9a-f]{64}',plan_sha256):
        raise ValueError('invalid plan fingerprint')
    state=inventory(tasks)
    if not state['pending']:raise QueueChanged('queue empty')
    first=state['pending'][0]
    if first['id']!=task_id or first['plan_sha256']!=plan_sha256:
        raise QueueChanged('queue changed')
    def guard(*args):check_admission(tuner.snapshot())
    guard()
    # run_next rechecks the ID and digest under BEGIN IMMEDIATE and commits
    # the report and queue completion together. Never silently retry.
    return tasks.run_next(tasks.store,events=events,expected_id=task_id,
        expected_digest=plan_sha256,admission_guard=guard,final_guard=guard)

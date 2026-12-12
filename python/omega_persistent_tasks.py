"""SQLite-backed, explicitly executed scientific task queue."""
import hashlib
import json
import time
import math
from omega_cpu_policy import AdmissionPaused,check_admission
from omega_resources import estimate_validated
from contextlib import closing
from omega_workbench import canonical, validate_plan, run_plan
from omega_resources import MAX_CREDITS, PlanBudgetError, enforce_budget, validate_budget


class QueueChanged(ValueError):
    pass


class PersistentTasks:
    def __init__(self, store, *, budget=MAX_CREDITS):
        self.store = store
        self.budget = validate_budget(budget)
        with closing(store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS atlas_tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, state TEXT NOT NULL, operations INTEGER NOT NULL, plan TEXT, digest TEXT, errors INTEGER, report_sha TEXT)')
            if 'priority' not in {r[1] for r in db.execute('PRAGMA table_info(atlas_tasks)')}:
                db.execute('ALTER TABLE atlas_tasks ADD COLUMN priority INTEGER NOT NULL DEFAULT 0 CHECK(priority BETWEEN 0 AND 2)')

    @staticmethod
    def _summary(row):
        i, state, operations, errors, sha, priority = row
        result = dict(id=i, state=state, operations=operations, priority=priority)
        if errors is not None: result['errors'] = errors
        if sha is not None: result['sha256'] = sha
        return result

    def enqueue(self, plan):
        plan = validate_plan(plan)
        enforce_budget(plan, self.budget)
        raw = canonical(plan)
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute("SELECT COUNT(*) FROM atlas_tasks WHERE state='queued'").fetchone()[0] >= 8:
                raise ValueError('queue full')
            cur = db.execute('INSERT INTO atlas_tasks(state,operations,plan,digest) VALUES (?,?,?,?)', ('queued',len(plan),raw,hashlib.sha256(raw.encode()).hexdigest()))
            return dict(id=cur.lastrowid,state='queued',operations=len(plan),priority=0)

    def snapshot(self):
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN')
            pending = db.execute("SELECT id,state,operations,errors,report_sha,priority FROM atlas_tasks WHERE state='queued' ORDER BY priority DESC,id").fetchall()
            history = db.execute("SELECT id,state,operations,errors,report_sha,priority FROM atlas_tasks WHERE state!='queued' ORDER BY id DESC LIMIT 32").fetchall()
            return dict(pending=list(map(self._summary,pending)),history=list(map(self._summary,reversed(history))))

    def _finish(self, db, i, state, errors=None, sha=None):
        db.execute('UPDATE atlas_tasks SET state=?,plan=NULL,digest=NULL,errors=?,report_sha=? WHERE id=?', (state,errors,sha,i))
        row = db.execute('SELECT id,state,operations,errors,report_sha,priority FROM atlas_tasks WHERE id=?',(i,)).fetchone()
        db.execute("DELETE FROM atlas_tasks WHERE state!='queued' AND id NOT IN (SELECT id FROM atlas_tasks WHERE state!='queued' ORDER BY id DESC LIMIT 32)")
        return self._summary(row)

    def prioritize(self, task_id, priority):
        if type(task_id) is not int or type(priority) is not int or not 0<=priority<=2:
            raise ValueError('invalid priority request')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute("UPDATE atlas_tasks SET priority=? WHERE id=? AND state='queued'",(priority,task_id)).rowcount:
                raise ValueError('queued task not found')
            row=db.execute('SELECT id,state,operations,errors,report_sha,priority FROM atlas_tasks WHERE id=?',(task_id,)).fetchone()
            return self._summary(row)

    def cancel(self, task_id):
        if type(task_id) is not int:
            raise ValueError('invalid task ID')
        with closing(self.store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute("SELECT 1 FROM atlas_tasks WHERE id=? AND state='queued'",(task_id,)).fetchone():
                raise ValueError('queued task not found')
            return self._finish(db,task_id,'cancelled')

    @staticmethod
    def _decode_task(raw,digest):
        if not isinstance(raw,str) or hashlib.sha256(raw.encode()).hexdigest()!=digest:
            raise ValueError('task checksum mismatch')
        return validate_plan(json.loads(raw))

    def preview(self,*,include_operations=False):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            rows=db.execute("SELECT id,plan,digest,priority FROM atlas_tasks WHERE state='queued' ORDER BY priority DESC,id LIMIT 9").fetchall()
            if len(rows)>8: raise ValueError('queue capacity exceeded')
            items=[]
            for i,raw,digest,priority in rows:
                plan=self._decode_task(raw,digest)
                cost=estimate_validated(plan,self.budget)
                items.append(dict(id=i,priority=priority,operations=len(plan),
                                  credits=cost['credits'],admissible=cost['admissible'],
                                  plan_sha256=digest))
                if include_operations:items[-1]['operation_names']=[b['operation'] for b in plan]
        return dict(tasks=items,total_credits=sum(t['credits'] for t in items),
                    per_plan_credit_limit=self.budget,executed=False)

    def run_batch(self,store,tuner,*,max_tasks=4,max_seconds=60,events=None,clock=time.monotonic):
        """Explicit bounded invocation; only tasks present at entry are eligible."""
        if store is not self.store: raise ValueError('different report store')
        if type(max_tasks) is not int or not 1<=max_tasks<=8:
            raise ValueError('invalid task count')
        if type(max_seconds) not in (int,float) or not math.isfinite(max_seconds) or not 0<max_seconds<=300:
            raise ValueError('invalid time budget')
        started=clock()
        initial=self.preview()['tasks'];results=[];reason='queue_empty'
        def guard(_workers=1):
            if clock()-started>=max_seconds: raise AdmissionPaused('invocation_budget')
            try: check_admission(tuner.snapshot())
            except AdmissionPaused as exc: raise AdmissionPaused('resource_pressure') from exc
        for task in initial[:max_tasks]:
            try:
                guard()
                result=self.run_next(store,events=events,admission_guard=guard,
                                     expected_id=task['id'],expected_digest=task['plan_sha256'],
                                     final_guard=guard)
            except AdmissionPaused as exc:
                reason=str(exc);break
            except PlanBudgetError:
                reason='plan_credit_budget';break
            except QueueChanged:
                reason='queue_changed';break
            results.append(result)
        else:
            if len(initial)>len(results): reason='task_budget'
        remaining=len(self.snapshot()['pending'])
        if reason=='queue_empty' and remaining: reason='queue_changed'
        return dict(processed=len(results),results=results,reason=reason,
                    remaining=remaining,automatic_background=False)

    def run_next(self, store, *, events=None, admission_guard=None, expected_id=None,
                 expected_digest=None,allowed_operations=None,final_guard=None):
        # One transaction covers task selection, report insertion and completion.
        # A crash rolls the transaction back, leaving the task queued for manual retry.
        if store is not self.store:
            raise ValueError('different report store')
        with closing(store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("SELECT id,plan,digest FROM atlas_tasks WHERE state='queued' ORDER BY priority DESC,id LIMIT 1").fetchone()
            if row is None:
                if expected_id is not None: raise QueueChanged('queue changed')
                raise ValueError('queue empty')
            i,raw,digest = row
            if (expected_id is not None and i!=expected_id) or (expected_digest is not None and digest!=expected_digest):
                raise QueueChanged('queue changed')
            try:
                plan=self._decode_task(raw,digest)
                if allowed_operations is not None and any(b['operation'] not in allowed_operations for b in plan):
                    raise QueueChanged('operation no longer allowed')
                value = run_plan(plan, events=events, source="queue", budget=self.budget, admission_guard=admission_guard)
                canonical(value)
            except (PlanBudgetError,AdmissionPaused,QueueChanged):
                raise  # rollback; preserve queued task for a later budget or cancellation
            except (ValueError,TypeError,ArithmeticError,RecursionError):
                return self._finish(db,i,'failed')
            if final_guard is not None:final_guard()
            store.save_in_transaction(db,'plan',value)
            errors = sum(r['status']!='ok' for r in value['report']['results'])
            return self._finish(db,i,'partial' if errors else 'completed',errors,value['sha256'])

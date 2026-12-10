"""SQLite-backed, explicitly executed scientific task queue."""
import hashlib
from contextlib import closing
from omega_workbench import canonical, validate_plan, run_plan, enforce_report_capacity
from omega_resources import MAX_CREDITS, PlanBudgetError, enforce_budget, validate_budget
from omega_task_integrity import validate_task_metadata, validate_queued_plan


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
        enforce_report_capacity(plan)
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

    def run_next(self, store, *, events=None):
        # One transaction covers task selection, report insertion and completion.
        # A crash rolls the transaction back, leaving the task queued for manual retry.
        if store is not self.store:
            raise ValueError('different report store')
        with closing(store.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("SELECT id,plan,digest,operations,priority,errors,report_sha FROM atlas_tasks WHERE state='queued' ORDER BY priority DESC,id LIMIT 1").fetchone()
            if row is None: raise ValueError('queue empty')
            i,raw,digest,operations,priority,errors,report_sha = row
            # Invalid state metadata must not be rewritten or executed silently.
            validate_task_metadata('queued', operations, priority, errors, report_sha)
            try:
                plan = validate_queued_plan(raw, digest, operations)
                value = run_plan(plan, events=events, source="queue", budget=self.budget)
                canonical(value)
            except PlanBudgetError:
                raise  # rollback; preserve queued task for a later budget or cancellation
            except (ValueError,TypeError,ArithmeticError,RecursionError):
                return self._finish(db,i,'failed')
            store.save_in_transaction(db,'plan',value)
            errors = sum(r['status']!='ok' for r in value['report']['results'])
            return self._finish(db,i,'partial' if errors else 'completed',errors,value['sha256'])

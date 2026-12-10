"""Bounded in-memory queue for explicitly executed local scientific plans."""
import sqlite3
from omega_workbench import validate_plan, run_plan


class TaskQueue:
    def __init__(self):
        self._pending = []
        self._history = []
        self._next = 1

    def enqueue(self, plan):
        if len(self._pending) >= 8:
            raise ValueError('queue full')
        plan = validate_plan(plan)
        task = {'id': self._next, 'state': 'queued', 'operations': len(plan)}
        self._next += 1
        self._pending.append((task, plan))
        return task.copy()

    def snapshot(self):
        return {'pending': [t.copy() for t, _ in self._pending],
                'history': [t.copy() for t in self._history]}

    def _finish(self, task):
        self._history.append(task)
        self._history = self._history[-32:]
        return task.copy()

    def cancel(self, task_id):
        if type(task_id) is not int:
            raise ValueError('invalid task ID')
        for i, (task, _) in enumerate(self._pending):
            if task['id'] == task_id:
                self._pending.pop(i)
                return self._finish(dict(task, state='cancelled'))
        raise ValueError('queued task not found')

    def run_next(self, store):
        if not self._pending:
            raise ValueError('queue empty')
        task, plan = self._pending.pop(0)
        try:
            value = store.save('plan', run_plan(plan))
            errors = sum(r['status'] != 'ok' for r in value['report']['results'])
            return self._finish(dict(task, state='partial' if errors else 'completed',
                                     errors=errors, sha256=value['sha256']))
        except (ValueError, TypeError, ArithmeticError, RecursionError, sqlite3.Error, OSError):
            return self._finish(dict(task, state='failed'))

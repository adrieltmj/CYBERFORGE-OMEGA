import sqlite3
import unittest
from contextlib import closing
from omega_task_integrity import validate_task_metadata


class TaskIntegrityTests(unittest.TestCase):
    def test_valid_states(self):
        for state in ('queued', 'failed', 'cancelled'):
            validate_task_metadata(state, 1, 0, None, None)
        validate_task_metadata('completed', 16, 2, 0, 'a'*64)
        validate_task_metadata('partial', 16, 1, 16, 'b'*64)

    def test_invalid_operations(self):
        for count in (0, 17, True, 1.5, '1', None):
            with self.assertRaises(ValueError):
                validate_task_metadata('queued', count, 0, None, None)

    def test_invalid_priority(self):
        for priority in (-1, 3, True, 1.5, None):
            with self.assertRaises(ValueError):
                validate_task_metadata('queued', 1, priority, None, None)

    def test_invalid_completion(self):
        for state, errors in (('completed', 1), ('partial', 0), ('partial', 3),
                              ('partial', -1), ('completed', True), ('completed', None)):
            with self.assertRaises(ValueError):
                validate_task_metadata(state, 2, 0, errors, 'a'*64)

    def test_invalid_fingerprint(self):
        for sha in (None, 'a'*63, 'g'*64, 'A'*64, 'a'*64+'\n'):
            with self.assertRaises(ValueError):
                validate_task_metadata('completed', 1, 0, 0, sha)

    def test_unexpected_metadata(self):
        for state in ('queued', 'failed', 'cancelled'):
            for errors, sha in ((0, None), (None, 'a'*64)):
                with self.assertRaises(ValueError):
                    validate_task_metadata(state, 1, 0, errors, sha)
        with self.assertRaises(ValueError):
            validate_task_metadata('unknown', 1, 0, None, None)

    def test_sqlite_roundtrip_and_corruption(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('CREATE TABLE tasks(state TEXT, operations INTEGER, priority INTEGER, errors INTEGER, report_sha TEXT)')
            db.execute('INSERT INTO tasks VALUES (?,?,?,?,?)', ('completed', 3, 1, 0, 'a'*64))
            validate_task_metadata(*db.execute('SELECT * FROM tasks').fetchone())
            db.execute('UPDATE tasks SET errors=2')
            with self.assertRaises(ValueError):
                validate_task_metadata(*db.execute('SELECT * FROM tasks').fetchone())


if __name__ == '__main__':
    unittest.main()

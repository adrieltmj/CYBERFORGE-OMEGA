import copy
import unittest
from omega_report_check import valid_report_structure


def report():
    return {'version': '0.47.0', 'plan': [
        {'id': 'a', 'operation': 'describe', 'parameters': {'values': [1]}},
        {'id': 'b', 'operation': 'dot', 'parameters': {}}], 'results': [
        {'id': 'a', 'module': 'CORE', 'status': 'ok', 'result': {'mean': 1}},
        {'id': 'b', 'module': 'TITAN', 'status': 'error', 'error': 'invalid parameters'}]}


class ReportStructureTests(unittest.TestCase):
    def test_mixed_status(self):
        r = report()
        original = copy.deepcopy(r)
        self.assertTrue(valid_report_structure(r))
        self.assertEqual(r, original)

    def test_wrong_root(self):
        for r in (None, [], {}, {'version': 'x'}, dict(report(), extra=1)):
            self.assertFalse(valid_report_structure(r))

    def test_wrong_counts(self):
        r = report()
        r['results'].pop()
        self.assertFalse(valid_report_structure(r))
        r['plan'] = r['results'] = []
        self.assertFalse(valid_report_structure(r))

    def test_order_and_duplicate(self):
        r = report()
        r['results'].reverse()
        self.assertFalse(valid_report_structure(r))
        r = report()
        r['plan'][1]['id'] = r['results'][1]['id'] = 'a'
        self.assertFalse(valid_report_structure(r))

    def test_invalid_result(self):
        for change in ({'status': 'pending'}, {'result': []}, {'module': None}, {'error': 'extra'}):
            r = report()
            r['results'][0].update(change)
            self.assertFalse(valid_report_structure(r))
        r = report()
        r['results'][1]['error'] = ''
        self.assertFalse(valid_report_structure(r))

    def test_invalid_plan(self):
        for change in ({'id': []}, {'parameters': []}, {'operation': ''}, {'extra': 1}):
            r = report()
            r['plan'][0].update(change)
            self.assertFalse(valid_report_structure(r))

    def test_legacy_version(self):
        r = report()
        r['version'] = 'older'
        r['plan'][0]['operation'] = 'retired_operation'
        self.assertTrue(valid_report_structure(r))

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from omega_control import create_server
from omega_backup import verify_database
from omega_logos_benchmark import cases,preview,run_benchmark,validate_record,parse_answer,_hash

def args(mode='direct'):
    return dict(provider='ollama',model='local',seed=42,count=4,mode=mode,max_tokens=128)

def run(mode='direct',answers=None):
    a=args(mode);p=preview(**a)
    caller=Mock(side_effect=[dict(answer=x) for x in (answers or [r['expected'] for r in cases(42,4)])])
    return run_benchmark(**a,benchmark_sha256=p['benchmark_sha256'],confirm=True,caller=caller)

class BenchmarkTests(unittest.TestCase):
    def test_reproducible_and_preview_hides_answers(self):
        self.assertEqual(cases(42,4),cases(42,4))
        self.assertNotEqual(cases(42,4),cases(43,4))
        p=preview(**args())
        self.assertFalse(p['model_called'])
        self.assertNotIn('expected',p['questions'][0])
        self.assertEqual(p['requested_output_tokens'],512)
    def test_exact_parser(self):
        self.assertEqual(parse_answer('FINAL: 6/2'),3)
        self.assertEqual(parse_answer('3.0'),3)
        self.assertIsNone(parse_answer('maybe 3 or 4'))
        self.assertIsNone(parse_answer('1/0'))
    def test_scoring_and_tamper(self):
        r=run();self.assertEqual(r['summary']['accuracy'],1)
        validate_record(r)
        fake=copy.deepcopy(r);fake['rows'][0]['answer']='0';fake.pop('sha256');fake['sha256']=_hash(fake)
        with self.assertRaises(ValueError):validate_record(fake)
        self.assertFalse(r['independent_general_intelligence_test'])
    def test_consent_and_partial(self):
        a=args();p=preview(**a);caller=Mock(side_effect=[dict(answer='0'),ValueError('failure')])
        with self.assertRaises(ValueError):run_benchmark(**a,benchmark_sha256=p['benchmark_sha256'],confirm=False,caller=caller)
        caller.assert_not_called()
        r=run_benchmark(**a,benchmark_sha256=p['benchmark_sha256'],confirm=True,caller=caller)
        self.assertEqual(caller.call_count,2)
        self.assertEqual(r['summary']['attempted'],2)
        self.assertFalse(r['summary']['completed'])
        validate_record(r)
    def test_persistence_and_comparable_modes(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with create_server(0,path) as server:
                b=server.logos_bench
                direct=run();review=run('review', ['0']*4)
                b.save(direct);b.save(review)
                self.assertEqual(len(b.history()),2)
                group=b.compare()['groups'][0]
                self.assertEqual(group['direct_mean'],1)
                self.assertEqual(group['review_mean'],0)
                self.assertFalse(b.compare()['routing_changed'])
                verify_database(path)
                b.remove(direct['sha256'],True)
                self.assertEqual(b.compare()['groups'],[])

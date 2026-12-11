"""Regression checks for corrected local scientific studio defects."""
import hashlib
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from omega_control import ReportStore, create_server, RETENTION
from omega_backup import verify_database
from omega_studio_visualization import visualization_catalog
from omega_telemetry import Telemetry
from omega_workbench import run_plan
from omega_industrial_architecture import audit_source


def report(x):
    return run_plan([{'id':'a','operation':'dot','parameters':{'left':[x],'right':[2]}}])


class IndustrialDefectTests(unittest.TestCase):
    def test_retention_corruption_detected(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with create_server(0,path):
                pass
            store=ReportStore(path)
            raw='{}'
            digest=hashlib.sha256(raw.encode()).hexdigest()
            with closing(store.connect()) as db,db:
                db.executemany('INSERT INTO omega_reports(kind,payload,digest) VALUES (?,?,?)',
                               [('mission',raw,digest)]*(RETENTION+1))
            with self.assertRaisesRegex(ValueError,'retention'):
                store.history('mission')
            with self.assertRaisesRegex(ValueError,'retention'):
                verify_database(path)

    def test_nonfinite_and_duplicate_payloads(self):
        for raw in ('{"x":NaN}','{"x":1,"x":2}','{"x":1e999}'):
            with self.subTest(raw=raw),tempfile.TemporaryDirectory() as d:
                path=Path(d)/'db'
                with create_server(0,path):
                    pass
                store=ReportStore(path)
                with closing(store.connect()) as db,db:
                    db.execute('INSERT INTO omega_reports(kind,payload,digest) VALUES (?,?,?)',
                               ('mission',raw,hashlib.sha256(raw.encode()).hexdigest()))
                with self.assertRaises(ValueError):
                    store.history('mission')
                with self.assertRaises(ValueError):
                    verify_database(path)

    def test_latest_duplicate_position(self):
        with tempfile.TemporaryDirectory() as d:
            store=ReportStore(Path(d)/'db')
            a,b=report(1),report(2)
            for value in (a,b,a):
                store.save('plan',value)
            self.assertEqual([r['sha256'] for r in visualization_catalog(store)],
                             [a['sha256'],b['sha256']])

    def test_serialized_clock_pairs(self):
        from time import sleep
        ticks=iter(range(1,17))
        pair=[]
        def wall():
            value=next(ticks)
            pair.append(value)
            sleep(.001)
            return value
        def cpu():
            return pair[-1]
        t=Telemetry(wall,cpu)
        with ThreadPoolExecutor(max_workers=8) as pool:
            values=list(pool.map(lambda _:t.sample('/missing')['process_cpu_percent'],range(16)))
        self.assertEqual(values.count(None),1)
        self.assertEqual(values.count(100.),15)

    def test_nonfinite_clock_preserves_baseline(self):
        wall=iter([1.,float('nan'),3.])
        cpu=iter([1.,2.,3.])
        t=Telemetry(lambda:next(wall),lambda:next(cpu))
        self.assertIsNone(t.sample('/missing')['process_cpu_percent'])
        self.assertIsNone(t.sample('/missing')['process_cpu_percent'])
        self.assertEqual(t.sample('/missing')['process_cpu_percent'],100.)

    def test_documented_routes_match(self):
        result=audit_source(Path(__file__).resolve().parents[1])
        self.assertEqual(result['routes']['missing_documented_routes'],[],result)
        self.assertEqual(result['routes']['undocumented_routes'],[],result)

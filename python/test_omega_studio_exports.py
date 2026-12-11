import json
import hashlib
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from omega_studio_exports import verify_bundle
from omega_workbench import canonical
from test_omega_release import running


def plan(x=1):
    return [{'id':'dot','operation':'dot','parameters':{'left':[x,2],'right':[3,4]}}]


def create(req):
    p={'project':'science','experiment':'test','title':'Initial','plan':plan(),'expected_head':None}
    a=req('/api/projects/save',p)
    b=req('/api/projects/save',dict(p,title='Revised',plan=plan(2),expected_head=a['sha256']))
    r=req('/api/plan',plan(2))
    return a,b,r


def selection(report):
    return {'project':'science','experiment':'test','revision':2,'report_sha256s':[report['sha256']]}


class ExportTests(unittest.TestCase):
    def test_export_and_verify(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            a,b,r=create(req)
            before=req('/api/audit')
            result=req('/api/exports/experiment',selection(r))
            v=result['verification']
            self.assertEqual(v['revision_count'],2)
            self.assertEqual(v['report_count'],1)
            self.assertEqual(v['selected_revision_sha256'],b['sha256'])
            self.assertFalse(v['reproducibility_verified'])
            self.assertEqual(verify_bundle(result['bundle_json']),v)
            self.assertEqual(req('/api/exports/verify',{'text':result['bundle_json']}),v)
            self.assertEqual(req('/api/audit'),before)

    def test_reject_mismatch_and_missing(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            _,_,r=create(req)
            for bad in (dict(selection(r),revision=1),
                        dict(selection(r),report_sha256s=['0'*64]),
                        dict(selection(r),report_sha256s=[r['sha256']]*2)):
                with self.assertRaises(HTTPError):
                    req('/api/exports/experiment',bad)
            result=req('/api/exports/experiment',dict(selection(r),report_sha256s=[]))
            self.assertEqual(result['verification']['report_count'],0)

    def test_tamper_even_with_outer_rehash(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            _,_,r=create(req)
            raw=req('/api/exports/experiment',selection(r))['bundle_json']
            v=json.loads(raw)
            v['bundle']['revisions'][0]['title']='Tampered'
            with self.assertRaises(ValueError):
                verify_bundle(canonical(v))
            v['sha256']=hashlib.sha256(canonical(v['bundle']).encode()).hexdigest()
            with self.assertRaises(ValueError):
                verify_bundle(canonical(v))

    def test_limits(self):
        for raw in ('','x'*48001,'{"bundle":{},"bundle":{},"sha256":"bad"}','{"bundle":NaN}'):
            with self.assertRaises(ValueError):
                verify_bundle(raw)

    def test_page(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            page=req('/exports')
            self.assertIn(b'id="omega-preference-script"',page)
            self.assertIn(b'/api/exports/experiment',page)
            self.assertIn(b'/api/exports/verify',page)
            self.assertIn(b'href="/exports"',req('/studio'))
            self.assertNotIn(b'innerHTML',page)

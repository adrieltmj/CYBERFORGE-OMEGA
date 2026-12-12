import tempfile
import shutil
import unittest
from pathlib import Path
from audit_supply_chain import ROOT,inventory,advisories,FOCUSED

class SupplyTests(unittest.TestCase):
    def test_inventory(self):
        r=inventory()
        self.assertIn({'ecosystem':'crates.io','name':'pyo3','version':'0.29.3'},r['packages'])
        self.assertTrue(any(x['ecosystem']=='Maven' for x in r['packages']))
        self.assertFalse(r['transitive_dependencies_verified'])
        self.assertTrue(r['unresolved_requirements'])
    def test_mutable_focused_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for rel in ('Cargo.toml','crates/omega-experiment/Cargo.toml','bindings/python/Cargo.toml','bindings/python/pyproject.toml','android/build.gradle',FOCUSED):
                dest=root/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/rel,dest)
            p=root/FOCUSED;p.write_text(p.read_text().replace('11d5960a326750d5838078e36cf38b85af677262','v4'))
            with self.assertRaises(ValueError):inventory(root)
    def test_no_findings_not_certification(self):
        p=inventory()['packages']
        r=advisories(p,lambda x:{'results':[{} for _ in x['queries']]})
        self.assertEqual(r['checked_packages'],len(p))
        self.assertFalse(r['complete_dependency_audit'])
    def test_findings(self):
        p=[{'ecosystem':'npm','name':'example','version':'1.0.0'}]
        r=advisories(p,lambda x:{'results':[{'vulns':[{'id':'GHSA-test-fixture'}]}]})
        self.assertEqual(r['status'],'findings')
    def test_incomplete_result(self):
        with self.assertRaises(ValueError):advisories(inventory()['packages'],lambda x:{'results':[]})
    def test_pagination_not_silently_accepted(self):
        p=[{'ecosystem':'npm','name':'example','version':'1.0.0'}]
        with self.assertRaises(ValueError):advisories(p,lambda x:{'results':[{'next_page_token':'next'}]})

import copy
import hashlib
import json
import unittest
from omega_knowledge_search import knowledge_search


def note(id, title='Notes', text='Mesure de température', source='Cahier A'):
    return dict(id=id, title=title, text=text, source=source)


class KnowledgeSearchTests(unittest.TestCase):
    def test_accent_and_all_terms(self):
        docs = [note('a', text='Température et énergie'), note('b', text='Énergie'), note('c', text='Températures énergie')]
        self.assertEqual([x['id'] for x in knowledge_search(docs,'TEMPERATURE energie')['matches']], ['a'])

    def test_rank_limit_and_order(self):
        docs = [note('z', text='chaleur'), note('a', text='chaleur'), note('b', title='Chaleur', text='chaleur')]
        r = knowledge_search(docs,'chaleur',2)
        self.assertEqual([x['id'] for x in r['matches']], ['b','a'])
        self.assertEqual(r['match_count'],3)
        self.assertEqual(r,knowledge_search(list(reversed(docs)),'chaleur',2))

    def test_provenance(self):
        doc = note('a')
        before = copy.deepcopy(doc)
        r = knowledge_search([doc],'temperature')['matches'][0]
        raw = json.dumps(doc,sort_keys=True,separators=(',', ':'),ensure_ascii=False).encode('utf-8')
        self.assertEqual(r['source_sha256'],hashlib.sha256(raw).hexdigest())
        self.assertEqual(r['source'],'Cahier A')
        self.assertEqual(doc,before)
        doc['source']='Cahier B'
        self.assertNotEqual(r['source_sha256'],knowledge_search([doc],'temperature')['matches'][0]['source_sha256'])

    def test_no_match(self):
        r = knowledge_search([note('a')],'absent')
        self.assertEqual(r['matches'],[])
        self.assertFalse(r['source_truth_verified'])

    def test_excerpt(self):
        r = knowledge_search([note('a',text='chaleur '*100)],'chaleur')['matches'][0]
        self.assertEqual(len(r['excerpt_start']),240)
        self.assertEqual(r['score'],5)

    def test_invalid(self):
        for docs,query,limit in (([],'x',1),([note('a')]*2,'x',1),([note('a')],'!!!',1),([note('a')],'x',True),([note('a')],'x',21),([note('a',text='\ud800')],'x',1),([{}],'x',1),([note('a')],' '.join(str(i) for i in range(17)),1)):
            with self.assertRaises(ValueError): knowledge_search(docs,query,limit)

    def test_budget(self):
        with self.assertRaises(ValueError): knowledge_search([note(str(i),text='é'*4096) for i in range(4)],'x')
        with self.assertRaises(ValueError): knowledge_search([note(str(i)) for i in range(33)],'x')

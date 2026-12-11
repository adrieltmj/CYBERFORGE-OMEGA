import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from omega_control import create_server
from omega_backup import verify_database
from omega_neural_dataset import prepare_dataset,validate_dataset,training_spec

def example():
    return dict(title='Synthetic',kind='numeric',source='Local',license='Example',seed=42,
                rows=[dict(features=[x,0],label=int(x>0)) for x in (-5,-4,-3,-2,-1,1,2,3,4,5,-1)])
def settings():
    return dict(widths=[2,4,2],seed=42,shuffle_seed=7,epochs=20,batch_size=2,rate=.03)

class DatasetTests(unittest.TestCase):
    def test_dedup_and_stratified_splits(self):
        r=prepare_dataset(example())
        self.assertEqual(r['duplicates_removed'],1)
        self.assertEqual(r['counts'],dict(train=6,validation=2,test=2))
        seen=set()
        for part in r['partitions'].values():
            self.assertEqual({x['label'] for x in part},{0,1})
            for x in part:
                k=tuple(x['features']);self.assertNotIn(k,seen);seen.add(k)
        self.assertEqual(r,prepare_dataset(example()))
        validate_dataset(r)
    def test_conflicts_and_ragged_rejected(self):
        s=example();s['rows'][-1]['label']=1
        with self.assertRaises(ValueError):prepare_dataset(s)
        s=example();s['rows'][0]['features']=[1]
        with self.assertRaises(ValueError):prepare_dataset(s)
        s=example();s['rows'][0]['features']=[True,0]
        with self.assertRaises(ValueError):prepare_dataset(s)
    def test_text_normalization(self):
        s=example();s.update(kind='text',rows=['Café','Cafe\u0301',' CAFÉ ','Second document','Third document'])
        r=prepare_dataset(s)
        self.assertEqual(r['duplicates_removed'],2)
        self.assertEqual(r['counts'],dict(train=1,validation=1,test=1))
        self.assertFalse(r['local_dense_compatible'])
        with self.assertRaises(ValueError):training_spec(r,settings())
    def test_training_excludes_test(self):
        r=prepare_dataset(example());p=training_spec(r,settings())
        self.assertEqual(p['training']['training_data_sha256'],r['partition_sha256']['train'])
        self.assertEqual(p['training']['validation_data_sha256'],r['partition_sha256']['validation'])
        self.assertFalse(p['test_included_in_training'])
        self.assertNotIn('test',p['training']['specification'])
    def test_storage_and_tampering(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            s=example();r=prepare_dataset(s);key=r['id'];d=server.datasets
            with self.assertRaises(ValueError):d.register(s,key,False)
            with self.assertRaises(ValueError):d.register(s,'a'*64,True)
            self.assertTrue(d.register(s,key,True)['registered'])
            self.assertTrue(d.register(s,key,True)['duplicate'])
            self.assertEqual(d.get(key),r)
            verify_database(Path(tmp)/'db')
            with closing(server.store.connect()) as db,db:
                db.execute('UPDATE omega_neural_dataset SET payload=? WHERE id=?',('{}',key))
            with self.assertRaises(ValueError):verify_database(Path(tmp)/'db')
            d.remove(key,True)
    def test_train_and_bound_test(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            s=example();r=prepare_dataset(s);key=r['id'];d=server.datasets
            d.register(s,key,True);p=training_spec(r,settings())['training']
            tuner=Mock();tuner.snapshot.return_value={'limits':{'workers':1}}
            a=server.neural.run(tuner,p['specification'],p['training_sha256'],True)['report']['artifact']
            with self.assertRaises(ValueError):d.test(server.neural,tuner,key,a['sha256'],False)
            test=d.test(server.neural,tuner,key,a['sha256'],True)
            self.assertEqual(test['metrics']['rows'],2)
            self.assertFalse(test['weight_updates'])
            self.assertEqual(server.neural.get(a['sha256']),a)
            s['seed']=43;s['rows'][0]['features']=[-6,0]
            q=prepare_dataset(s);d.register(s,q['id'],True)
            with self.assertRaises(ValueError):d.test(server.neural,tuner,q['id'],a['sha256'],True)
    def test_small_class_rejected(self):
        s=example();s['rows']=[dict(features=[x,0],label=int(x>0)) for x in (-2,-1,1,2,3)]
        with self.assertRaises(ValueError):prepare_dataset(s)

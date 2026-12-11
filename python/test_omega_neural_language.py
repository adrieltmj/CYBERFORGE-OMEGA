import unittest
from unittest.mock import Mock
from omega_neural_dataset import prepare_dataset
from omega_neural_language import (build_tokenizer,encode,decode,prepare_language,train_language,
                                   generate,test_language,load_bundle)
from omega_cpu_policy import AdmissionPaused

def corpus():
    return prepare_dataset(dict(title='Text',kind='text',source='Synthetic',license='Example',seed=42,
          rows=['abcabcabc','defdefdef','ghighighi','jkljkljkl','mnopmnop','qrstqrst','uvwuvwuvw','xyzxyzxyz','abdabdabd']))
def settings():
    return dict(vocab_limit=32,width=4,heads=2,layers=1,ff=4,context=3,seed=42,epochs=2,rate=.02)

class LanguageTests(unittest.TestCase):
    def test_training_alphabet_only_and_unicode(self):
        r=corpus();t=build_tokenizer(r,32)
        self.assertEqual(set(t['characters']),set(''.join(r['partitions']['train'])))
        e=encode(t,'\u2603',boundaries=True)
        self.assertEqual(e['tokens'],[1,0,2])
        self.assertEqual(decode(t,e['tokens']),'\ufffd')
        self.assertFalse(e['lossless'])
        self.assertEqual(encode(t,'Cafe\u0301'),encode(t,'Caf\u00e9'))
    def test_disjoint_preparation_and_reproducibility(self):
        r=corpus();p=prepare_language(r,settings());s=p['training']['specification']
        self.assertEqual(p,prepare_language(r,settings()))
        self.assertFalse(p['test_included_in_training'])
        self.assertFalse(set(tuple(x['tokens']) for x in s['train']) & set(tuple(x['tokens']) for x in s['validation']))
        self.assertLessEqual(len(s['train']),24)
    def test_training_generation_and_test(self):
        r=corpus();s=settings();p=prepare_language(r,s)
        result=train_language(r,s,p['language_sha256'],True)
        self.assertTrue(result['report']['weights_changed'])
        b=result['bundle'];t,m=load_bundle(b)
        g=generate(b,'abc',4,True)
        self.assertLessEqual(len(g['generated_tokens']),4)
        self.assertFalse(g['weight_updates'])
        self.assertEqual(g,generate(b,'abc',4,True))
        # Some corpora collapse to unknown contexts; no eligible test is
        # explicitly reported rather than substituting validation.
        if p['quality']['test']['selected']:
            out=test_language(r,b,True);self.assertFalse(out['weight_updates'])
        else:
            with self.assertRaises(ValueError):test_language(r,b,True)
        paused=generate(b,'abc',4,True,admit=Mock(side_effect=AdmissionPaused('pressure')))
        self.assertEqual(paused['stop_reason'],'resource_paused')
    def test_consent_and_tampering(self):
        r=corpus();s=settings();p=prepare_language(r,s);gate=Mock()
        with self.assertRaises(ValueError):train_language(r,s,p['language_sha256'],False,admit=gate)
        with self.assertRaises(ValueError):train_language(r,s,'a'*64,True,admit=gate)
        gate.assert_not_called()
        b=train_language(r,s,p['language_sha256'],True)['bundle']
        b['tokenizer']['characters'][0]='\u2603'
        with self.assertRaises(ValueError):generate(b,'abc',2,True)
    def test_corpus_and_vocab_limits(self):
        with self.assertRaises(ValueError):build_tokenizer(corpus(),33)
        s=settings();s['context']=17
        with self.assertRaises(ValueError):prepare_language(corpus(),s)

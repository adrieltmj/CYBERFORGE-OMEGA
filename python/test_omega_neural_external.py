import json
import io
import unittest
from unittest.mock import Mock
from omega_cpu_policy import AdmissionPaused
from omega_neural_external import inventory,preview,run

def metadata():
    return dict(name='example:7b',digest='a'*64,size=4*10**9,
                details=dict(format='gguf',family='example',parameter_size='7.0B',quantization_level='Q4_K_M'))
def state(free=12*1024**3):
    return dict(limits=dict(workers=1),hardware=dict(available_bytes=free))
def response(body):
    return io.BytesIO(json.dumps(body).encode())
def catalog(item=None):
    return response(dict(models=[metadata() if item is None else item]))
def chat():
    return response(dict(model='example:7b',message=dict(role='assistant',content='Example answer'),done=True,done_reason='stop',eval_count=4))
def make_preview(opener,st=None):
    return preview(state() if st is None else st,'example:7b','Question',32,512,True,opener=opener)

class ExternalTests(unittest.TestCase):
    def test_inventory_and_consent(self):
        o=Mock()
        with self.assertRaises(ValueError):inventory(False,opener=o)
        o.open.assert_not_called();o.open.return_value=catalog()
        r=inventory(True,opener=o);self.assertEqual(r['models'][0]['approximate_parameters'],7*10**9)
        self.assertEqual(o.open.call_args.args[0].full_url,'http://127.0.0.1:11434/api/tags')
        self.assertFalse(r['weights_loaded'])
    def test_memory_and_cloud_policy(self):
        o=Mock();o.open.return_value=catalog()
        self.assertFalse(make_preview(o,state(None))['admission']['admitted'])
        o.open.return_value=catalog()
        self.assertFalse(make_preview(o,state(2*1024**3))['admission']['admitted'])
        m=metadata();m['name']='example:cloud';o.open.return_value=catalog(m)
        self.assertFalse(preview(state(),'example:cloud','Q',32,512,True,opener=o)['admission']['admitted'])
    def test_run_fixed_endpoints_and_bounded_request(self):
        o=Mock();o.open.side_effect=[catalog(),catalog(),chat(),catalog()]
        p=make_preview(o);t=Mock();t.snapshot.return_value=state()
        r=run(t,'example:7b','Question',32,512,p['execution_sha256'],True,opener=o)
        self.assertEqual(r['answer'],'Example answer')
        self.assertFalse(r['training_performed'])
        req=o.open.call_args_list[2].args[0];body=json.loads(req.data)
        self.assertEqual(req.full_url,'http://127.0.0.1:11434/api/chat')
        self.assertEqual(body['options'],dict(num_predict=32,num_ctx=512))
        self.assertEqual(body['keep_alive'],0);self.assertNotIn('tools',body)
    def test_digest_change_and_resource_recheck(self):
        o=Mock();o.open.return_value=catalog();p=make_preview(o);t=Mock();t.snapshot.return_value=state()
        item=metadata();item['digest']='b'*64;o.open.return_value=catalog(item)
        with self.assertRaises(ValueError):run(t,'example:7b','Question',32,512,p['execution_sha256'],True,opener=o)
        o.open.return_value=catalog();t.snapshot.return_value=state(100)
        with self.assertRaises(AdmissionPaused):run(t,'example:7b','Question',32,512,p['execution_sha256'],True,opener=o)
    def test_response_identity_changed(self):
        o=Mock();item=metadata();item['digest']='b'*64
        o.open.side_effect=[catalog(),catalog(),chat(),catalog(item)]
        p=make_preview(o);t=Mock();t.snapshot.return_value=state()
        with self.assertRaises(ValueError):run(t,'example:7b','Question',32,512,p['execution_sha256'],True,opener=o)
    def test_malformed_and_invalid_budget(self):
        o=Mock();m=metadata();m['size']=True;o.open.return_value=catalog(m)
        with self.assertRaises(ValueError):inventory(True,opener=o)
        with self.assertRaises(ValueError):preview(state(),'example:7b','Q',257,512,True,opener=o)

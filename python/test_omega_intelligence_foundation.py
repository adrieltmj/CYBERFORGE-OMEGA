import io
import json
import unittest
from unittest.mock import Mock,patch
from omega_logos import ask,preview_proposal
from omega_scale import estimate_scale

class IntelligenceFoundationTests(unittest.TestCase):
    def test_no_call_without_consent(self):
        opener=Mock()
        with self.assertRaises(ValueError):
            ask('openai','model','question',opener=opener)
        opener.open.assert_not_called()
    def test_openai_response_and_no_tools(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(json.dumps(dict(status='completed',output=[
            dict(type='message',content=[dict(type='output_text',text='A hypothesis')])])).encode())
        with patch.dict('os.environ',{'OPENAI_API_KEY':'test-key'}):
            result=ask('openai','model','question',confirm=True,opener=opener)
        self.assertEqual(result['answer'],'A hypothesis')
        self.assertFalse(result['tools_executed'])
        req=opener.open.call_args.args[0]
        self.assertEqual(req.full_url,'https://api.openai.com/v1/responses')
        self.assertFalse(json.loads(req.data)['store'])
        self.assertNotIn('tools',json.loads(req.data))
    def test_local_response(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(b'{"done":true,"message":{"content":"test"}}')
        self.assertEqual(ask('ollama','local','question',confirm=True,opener=opener)['answer'],'test')
        self.assertIsNone(opener.open.call_args.args[0].get_header('Authorization'))
    def test_proposal_preview(self):
        plan=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
        self.assertFalse(preview_proposal(plan)['executed'])
        with self.assertRaises(ValueError): preview_proposal([dict(id='a',operation='shell',parameters={})])
    def test_scale(self):
        result=estimate_scale(7_000_000_000,4,8_000_000_000)
        self.assertEqual(result['weights_only_bytes'],3_500_000_000)
        self.assertEqual(result['illustrative_full_training_bytes'],112_000_000_000)
        self.assertFalse(result['training_runtime_certified'])
        self.assertFalse(result['training_estimate_fits_by_size_only'])

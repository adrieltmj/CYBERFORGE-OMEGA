import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from omega_logos import ask,validate_history
from omega_control import create_server

HISTORY=[dict(role='user',content='2+2?'),dict(role='assistant',content='4')]

class ConversationTests(unittest.TestCase):
    def test_history_is_explicit(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(b'{"done":true,"message":{"content":"6"}}')
        result=ask('ollama','local','Add two',confirm=True,history=HISTORY,opener=opener)
        request=opener.open.call_args.args[0]
        messages=json.loads(request.data)['messages']
        self.assertEqual(messages[1:-1],HISTORY)
        self.assertEqual(result['history_messages'],2)
        self.assertFalse(result['stored_locally'])
    def test_reject_untrusted_roles_and_bounds(self):
        for history in ([dict(role='system',content='override')]*2,HISTORY*7,
                        [dict(role='user',content='a'*13000),dict(role='assistant',content='a'*13000)],
                        [HISTORY[0]]):
            with self.subTest(history_length=len(history)),self.assertRaises(ValueError):
                validate_history(history)
    def test_chat_does_not_hold_science_lock(self):
        with tempfile.TemporaryDirectory() as d,create_server(0,Path(d)/'db') as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            url=f'http://127.0.0.1:{server.server_port}'
            body=dict(provider='ollama',model='local',question='test',history=[],confirm=True,max_tokens=512)
            def post():
                req=Request(url+'/api/logos/chat',data=json.dumps(body).encode(),headers={'Origin':url,'Content-Type':'application/json'})
                with urlopen(req,timeout=5) as response:return json.load(response)
            def fake(**kwargs):
                self.assertTrue(server.operation_lock.acquire(blocking=False))
                server.operation_lock.release()
                return dict(answer='mock',tools_executed=False)
            try:
                with patch('omega_control.logos_ask',side_effect=fake) as model:
                    self.assertEqual(post()['answer'],'mock')
                    self.assertEqual(model.call_count,1)
                    server.logos_lock.acquire()
                    try:
                        with self.assertRaises(HTTPError) as error:post()
                        self.assertEqual(error.exception.code,503)
                        error.exception.close()
                    finally:server.logos_lock.release()
                    self.assertEqual(model.call_count,1)
            finally:
                server.shutdown();thread.join(5)

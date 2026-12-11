import tempfile
import unittest
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError
from omega_http_input import allowed_origin,body_length,decode_request,MAX_DEPTH
from test_omega_release import running


def headers(**values):
    m=Message()
    for key,value in values.items():
        m[key.replace('_','-')]=value
    return m


class HttpInputTests(unittest.TestCase):
    def test_origin_and_unique_headers(self):
        h=headers(Host='127.0.0.1:8765',Origin='http://127.0.0.1:8765',
                  Sec_Fetch_Site='same-origin')
        self.assertTrue(allowed_origin(h,8765,post=True))
        h['Origin']='http://127.0.0.1:8765'
        self.assertFalse(allowed_origin(h,8765,post=True))
        h=headers(Host='127.0.0.1:8765')
        self.assertTrue(allowed_origin(h,8765))
        self.assertFalse(allowed_origin(h,8765,post=True))
        h['Host']='127.0.0.1:8765'
        self.assertFalse(allowed_origin(h,8765))

    def test_body_headers(self):
        self.assertEqual(body_length(headers(Content_Length='2',Content_Type='application/json'),65536),2)
        for length in ('0','+2','2.0','65537','2,2',' 2'):
            with self.subTest(length=length),self.assertRaises(ValueError):
                body_length(headers(Content_Length=length,Content_Type='application/json'),65536)
        for name in ('Content-Type','Content-Encoding','Transfer-Encoding','Expect','Content-Length'):
            h=headers(Content_Length='2',Content_Type='application/json')
            h[name]='identity'
            with self.assertRaises(ValueError):
                body_length(h,65536)

    def test_json_input(self):
        self.assertEqual(decode_request(b'{"a":[1,2.5,null,true]}',65536),
                         {'a':[1,2.5,None,True]})
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":1e999}',
                    b'{"x":"\\ud800"}',b'{"\\ud800":1}',b'\xff',
                    b'['+b'9'*1025+b']',b'['*MAX_DEPTH+b'0'+b']'*MAX_DEPTH):
            with self.subTest(raw=raw[:50]),self.assertRaises((ValueError,RecursionError)):
                decode_request(raw,65536)

    def test_valid_depth_boundary(self):
        raw=b'['*(MAX_DEPTH-1)+b'0'+b']'*(MAX_DEPTH-1)
        self.assertIsInstance(decode_request(raw,65536),list)

    def test_http_rejections_preserve_storage(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            before=req('/api/audit')
            invalid={'operation':'dot','parameters':{'left':[1],'right':[2]}}
            for payload in ([invalid],{'module':'CORE','input':'\\ud800'}):
                with self.assertRaises(HTTPError) as exc:
                    req('/api/calculate',payload)
                self.assertEqual(exc.exception.code,400)
            self.assertEqual(req('/api/audit'),before)
            result=req('/api/plan',[{'id':'a','operation':'dot',
                                    'parameters':{'left':[1],'right':[2]}}])
            self.assertEqual(result['report']['results'][0]['status'],'ok')

    def test_http_headers_and_utf8(self):
        from http.client import HTTPConnection
        from threading import Thread
        from omega_control import create_server
        with tempfile.TemporaryDirectory() as d,create_server(0,Path(d)/'db') as server:
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                for raw in (b'{"x":1e999}',b'{"x":"\\ud800"}',b'{"x":1,"x":2}'):
                    conn=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    try:
                        conn.request('POST','/api/calculate',raw,headers={
                            'Origin':f'http://127.0.0.1:{server.server_port}',
                            'Content-Type':'application/json'})
                        r=conn.getresponse()
                        self.assertEqual(r.status,400)
                        r.read()
                    finally:
                        conn.close()
            finally:
                server.shutdown()
                thread.join(5)

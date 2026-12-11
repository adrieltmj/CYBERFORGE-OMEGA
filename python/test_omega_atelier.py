import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from omega_control import create_server
from threading import Thread

class AtelierTests(unittest.TestCase):
    def test_page_and_navigation(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            t=Thread(target=server.serve_forever,daemon=True);t.start()
            base=f'http://127.0.0.1:{server.server_port}'
            try:
                with urlopen(base+'/atelier',timeout=5) as response:
                    self.assertIn('text/html',response.headers['Content-Type'])
                    body=response.read().decode()
                    self.assertIn('Atelier scientifique',body)
                    self.assertIn('/api/creation/design',body)
                    self.assertIn('/api/jobs/batch',body)
                    self.assertIn('/api/knowledge/verified-search',body)
                for route in ('/','/workbench'):
                    with urlopen(base+route,timeout=5) as response:
                        self.assertIn("routeLink('Atelier scientifique','/atelier')",response.read().decode())
                with self.assertRaises(HTTPError) as ctx:
                    urlopen(Request(base+'/atelier',headers={'Origin':'https://example.org'}),timeout=5)
                self.assertEqual(ctx.exception.code,403)
            finally:
                server.shutdown();t.join(5)

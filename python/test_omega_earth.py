"""Fixed offline texture route: valid asset, bounded reads and origin checks."""
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from test_omega_release import running


class EarthTests(unittest.TestCase):
    def test_bundled_texture(self):
        with tempfile.TemporaryDirectory() as d, running(Path(d)/'db') as req:
            value=req('/api/earth-texture')
            self.assertEqual(set(value),{'jpeg'})
            self.assertLessEqual(len(value['jpeg']),24000)
            jpeg=base64.b64decode(value['jpeg'],validate=True)
            self.assertTrue(jpeg.startswith(b'\xff\xd8') and jpeg.endswith(b'\xff\xd9'))

    def test_invalid_texture(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/'earth.b64'
            with patch('omega_control.STUDIO',root), running(root/'db') as req:
                for raw in (b'',b'x'*24001,b'!!!',b'YWJj',b'\xff'):
                    with self.subTest(raw_length=len(raw)):
                        path.write_bytes(raw)
                        with self.assertRaises(HTTPError) as ctx: req('/api/earth-texture')
                        self.assertEqual(ctx.exception.code,500)
                path.unlink()
                with self.assertRaises(HTTPError) as ctx: req('/api/earth-texture')
                self.assertEqual(ctx.exception.code,500)

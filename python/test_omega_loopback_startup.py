import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_control import create_server


class LoopbackStartupTests(unittest.TestCase):
    def test_numeric_loopback_does_not_resolve_hostname(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch('socket.getfqdn', side_effect=AssertionError('unexpected DNS lookup')):
                with create_server(0,Path(directory)/'studio.sqlite3') as server:
                    self.assertEqual(server.server_name,'127.0.0.1')
                    self.assertEqual(server.server_address,('127.0.0.1',server.server_port))
                    self.assertGreater(server.server_port,0)

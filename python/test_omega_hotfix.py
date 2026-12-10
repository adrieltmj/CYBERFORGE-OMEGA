import errno
import unittest
from http.server import HTTPServer, BaseHTTPRequestHandler
from types import SimpleNamespace
from unittest.mock import patch
from omega_ports import open_port
from omega_hpc import hpc_matmul, _numpy
from omega_hpc_native import native_module
from omega_hpc_tensor import tensor_capabilities


class HotfixTests(unittest.TestCase):
    def test_real_ephemeral_port(self):
        factory = lambda port: HTTPServer(('127.0.0.1', port), BaseHTTPRequestHandler)
        with open_port(0, factory) as first, open_port(0, factory, True) as second:
            self.assertGreater(first.server_port, 0)
            self.assertNotEqual(first.server_port, second.server_port)
            self.assertEqual(first.server_address[0], '127.0.0.1')

    def test_retry_bound(self):
        calls = []
        def occupied(port):
            calls.append(port)
            raise OSError(errno.EADDRINUSE, 'busy')
        with self.assertRaises(OSError): open_port(8765, occupied, True)
        self.assertEqual(calls, list(range(8765, 8775)))
        calls.clear()
        with self.assertRaises(OSError): open_port(65535, occupied, True)
        self.assertEqual(calls, [65535])

    def test_port_validation(self):
        for value in (-1, 65536, True, '0'):
            with self.assertRaises(ValueError): open_port(value, lambda port: None)
        with self.assertRaises(PermissionError):
            open_port(8765, lambda port: (_ for _ in ()).throw(PermissionError(errno.EACCES, 'denied')), True)

    def test_broken_optional_library(self):
        with patch('builtins.__import__', side_effect=OSError('shared library missing')):
            self.assertIsNone(_numpy())
            self.assertIsNone(native_module())

    def test_invalid_backend_output(self):
        for result in ([[1, 2]], [[True]], [[float('nan')]], None):
            with patch('omega_hpc.native_matmul', return_value=result):
                with self.assertRaises(ValueError): hpc_matmul([[1]], [[1]], 'rust-native')

    def test_cuda_driver_failure(self):
        def broken(): raise RuntimeError('driver unavailable')
        fake = SimpleNamespace(cuda=SimpleNamespace(is_available=broken))
        with patch('omega_hpc_tensor._torch', return_value=fake):
            self.assertEqual(tensor_capabilities(), {'torch-cpu': True, 'cuda': False})
            with self.assertRaises(ValueError): hpc_matmul([[1]], [[1]], 'cuda')

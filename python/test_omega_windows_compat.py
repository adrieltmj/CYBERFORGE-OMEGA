import errno
import socket
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import Mock, patch
from omega_ports import LocalHTTPServer, open_port
from omega_telemetry import Telemetry


class WindowsCompatibilityTests(unittest.TestCase):
    def test_repeated_tick_keeps_cpu_baseline(self):
        wall = iter([10., 10., 11.])
        cpu = iter([1., 1.25, 1.5])
        t = Telemetry(lambda: next(wall), lambda: next(cpu))
        self.assertIsNone(t.sample('/missing')['process_cpu_percent'])
        self.assertIsNone(t.sample('/missing')['process_cpu_percent'])
        self.assertEqual(t.sample('/missing')['process_cpu_percent'], 50.)

    def test_real_exclusive_listener(self):
        factory = lambda port: LocalHTTPServer(('127.0.0.1', port), BaseHTTPRequestHandler)
        with factory(0) as first:
            with self.assertRaises(OSError) as ctx:
                with open_port(first.server_port, factory):
                    self.fail('duplicate listening address accepted')
            self.assertEqual(ctx.exception.errno, errno.EADDRINUSE)
            with open_port(0, factory) as second:
                self.assertNotEqual(first.server_port, second.server_port)

    def test_windows_exclusive_option_before_bind(self):
        server = LocalHTTPServer(('127.0.0.1', 0), BaseHTTPRequestHandler, bind_and_activate=False)
        with server, patch('omega_ports.sys.platform', 'win32'), patch.object(socket, 'SO_EXCLUSIVEADDRUSE', 12345, create=True), patch.object(server, 'socket', Mock()) as sock:
            def bound():
                self.assertFalse(server.allow_reuse_address)
                self.assertFalse(server.allow_reuse_port)
                sock.setsockopt.assert_called_once_with(socket.SOL_SOCKET, 12345, 1)
            with patch.object(HTTPServer, 'server_bind', side_effect=bound):
                server.server_bind()

    def test_windows_bind_errors_normalized(self):
        for code in (10013, 10048, 10022):
            error = OSError('bind failed')
            error.winerror = code
            with LocalHTTPServer(('127.0.0.1', 0), BaseHTTPRequestHandler, bind_and_activate=False) as server:
                with patch('omega_ports.sys.platform', 'win32'), patch.object(socket, 'SO_EXCLUSIVEADDRUSE', 12345, create=True), patch.object(server, 'socket', Mock()), patch.object(HTTPServer, 'server_bind', side_effect=error):
                    with self.assertRaises(OSError) as ctx:
                        server.server_bind()
                    if code == 10022:
                        self.assertIs(ctx.exception, error)
                    else:
                        self.assertEqual(ctx.exception.errno, errno.EADDRINUSE)

    def test_permission_error_not_retried(self):
        factory = Mock(side_effect=PermissionError(errno.EACCES, 'denied'))
        with self.assertRaises(PermissionError):
            open_port(8765, factory, True)
        factory.assert_called_once_with(8765)

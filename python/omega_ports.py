"""Bounded server port selection, including an OS-assigned ephemeral port."""
import errno
import socket
import sys
from http.server import HTTPServer


class LocalHTTPServer(HTTPServer):
    """On Windows, reserve the listening address exclusively before binding."""

    def server_bind(self):
        if sys.platform != 'win32':
            return super().server_bind()
        self.allow_reuse_address = False
        self.allow_reuse_port = False
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            return super().server_bind()
        except OSError as exc:
            # Winsock can report either address-in-use or access denied for an
            # exclusively bound address. Do not normalize unrelated failures.
            if getattr(exc, 'winerror', None) in (10013, 10048):
                raise OSError(errno.EADDRINUSE, 'Port indisponible ou réservé sous Windows.') from exc
            raise


def open_port(port, factory, next_port=False):
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError('invalid port')
    if port == 0:
        return factory(0)
    for candidate in range(port, min(65536, port + (10 if next_port else 1))):
        try:
            return factory(candidate)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
    raise OSError(errno.EADDRINUSE, 'Port indisponible : arrêter le serveur existant ou utiliser --port 0.')

"""Bounded server port selection, including an OS-assigned ephemeral port."""
import errno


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
    raise OSError(errno.EADDRINUSE, 'Port occupé : arrêter le serveur existant ou utiliser --port 0.')

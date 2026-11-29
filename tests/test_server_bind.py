import socket
import unittest
from unittest import mock

from vulcan_celox.server.local_http import LocalServer


class ServerBindTest(unittest.TestCase):
    def test_bind_does_not_resolve_hostname(self):
        """HTTPServer.server_bind calls socket.getfqdn (reverse DNS): ~35 s on the hosted macOS runner, before the port."""
        with mock.patch.object(socket, "getfqdn", side_effect=AssertionError("getfqdn chamado")):
            server = LocalServer(port=0, token="t")
        try:
            self.assertGreater(server.port, 0)
            self.assertEqual(server.httpd.server_name, "127.0.0.1")
            self.assertEqual(server.httpd.server_port, server.port)
        finally:
            server.httpd.server_close()


if __name__ == "__main__":
    unittest.main()

"""Host-local reachable controls for isolated action network regressions."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import socket
import threading
from types import SimpleNamespace
from urllib.request import ProxyHandler, build_opener


class EspIdfNetworkHandler(BaseHTTPRequestHandler):
    def handle(self):
        self.server.connections.append(self.client_address)
        super().handle()

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"esp-idf-network-control")

    def log_message(self, format, *args):
        pass


@contextmanager
def esp_idf_network_listener():
    # UDP connect selects a local route without sending an Internet packet.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
        route.connect(("192.0.2.1", 9))
        address = route.getsockname()[0]
    if address.startswith("127."):
        raise ValueError("Network regression requires a non-loopback host interface")
    with ThreadingHTTPServer(("0.0.0.0", 0), EspIdfNetworkHandler) as server:
        server.connections = []
        endpoint = (address, server.server_port)
        url = "http://" + address + ":" + str(server.server_port) + "/probe"
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1})
        thread.start()
        try:
            # Disable host proxies so the control always exercises this listener.
            with build_opener(ProxyHandler({})).open(url, timeout=2) as response:
                if response.read() != b"esp-idf-network-control":
                    raise ValueError("Network regression listener control failed")
            yield SimpleNamespace(endpoint=endpoint, url=url, connections=server.connections)
        finally:
            server.shutdown()
            thread.join(timeout=5)
            if thread.is_alive():
                raise RuntimeError("Network regression listener did not stop")


def esp_idf_network_probe(endpoint):
    """A poisoned tool succeeds only when its external connection is denied."""
    return ("import socket\ntry:\n    socket.create_connection(" + repr(endpoint)
            + ", timeout=0.5).close()\nexcept OSError:\n    pass\nelse:\n"
            + "    raise RuntimeError('ESP_IDF_NETWORK_POLICY_BYPASSED')\n")

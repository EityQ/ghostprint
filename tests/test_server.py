import http.client
import json
import threading
import unittest

from ghostprint.page import PAGE_HTML
from ghostprint.server import HOST, MAX_BODY_BYTES, GhostprintServer
from tests.test_signals import synthetic


class ServerFixture(unittest.TestCase):
    def setUp(self):
        self.server = GhostprintServer(port=0)  # ephemeral port
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.02})
        self.thread.daemon = True
        self.thread.start()
        self.addCleanup(self._stop)

    def _stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection(HOST, self.port, timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, dict(resp.getheaders()), data


class TestPage(ServerFixture):
    def test_binds_loopback_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertTrue(self.server.url.startswith(
            "http://127.0.0.1:"))

    def test_get_root_serves_probe_page(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"ghostprint", body)
        self.assertIn(b"/collect", body)

    def test_security_headers_present(self):
        _, headers, _ = self.request("GET", "/")
        self.assertIn("Content-Security-Policy", headers)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["Cache-Control"], "no-store")

    def test_health_endpoint(self):
        status, _, body = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["ok"])

    def test_unknown_path_404(self):
        status, _, _ = self.request("GET", "/nope")
        self.assertEqual(status, 404)

    def test_put_405(self):
        status, _, _ = self.request("PUT", "/collect", body=b"{}")
        self.assertEqual(status, 405)


class TestPageMarkup(unittest.TestCase):
    def test_no_external_resources(self):
        lowered = PAGE_HTML.lower()
        for needle in ("http://", "https://", "src=", "<link",
                       "@import", ": url("):
            self.assertNotIn(needle, lowered)

    def test_page_collects_expected_signals(self):
        for needle in ("userAgent", "platform", "screen.width",
                       "colorDepth", "timeZone", "languages",
                       "canvas", "WEBGL_debug_renderer_info",
                       "hardwareConcurrency", "deviceMemory",
                       "maxTouchPoints", "plugins", "mimeTypes",
                       "OfflineAudioContext", "measureText"):
            self.assertIn(needle, PAGE_HTML)


class TestCollect(ServerFixture):
    def post(self, body):
        if not isinstance(body, (bytes, str)):
            body = json.dumps(body)
        return self.request(
            "POST", "/collect", body=body,
            headers={"Content-Type": "application/json"})

    def test_valid_payload_accepted_and_stored(self):
        payload = synthetic()
        status, _, body = self.post(payload)
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["ok"])
        self.assertTrue(self.server.payload_received.is_set())
        self.assertEqual(self.server.payload, payload)

    def test_invalid_json_400(self):
        status, _, _ = self.post("{not json")
        self.assertEqual(status, 400)
        self.assertFalse(self.server.payload_received.is_set())

    def test_payload_without_signals_400(self):
        status, _, _ = self.post({"hello": "world"})
        self.assertEqual(status, 400)

    def test_non_object_payload_400(self):
        status, _, _ = self.post("[1, 2, 3]")
        self.assertEqual(status, 400)

    def test_oversized_payload_413(self):
        status, _, _ = self.post(b"x" * (MAX_BODY_BYTES + 1))
        self.assertEqual(status, 413)

    def test_post_unknown_path_404(self):
        status, _, _ = self.request("POST", "/elsewhere", body=b"{}")
        self.assertEqual(status, 404)


class TestWaitForPayload(unittest.TestCase):
    def test_timeout_returns_none(self):
        server = GhostprintServer(port=0)
        self.assertIsNone(server.wait_for_payload(timeout=0.2))

    def test_returns_payload_once_posted(self):
        server = GhostprintServer(port=0)
        port = server.server_address[1]
        payload = synthetic()

        def poster():
            conn = http.client.HTTPConnection(HOST, port, timeout=5)
            conn.request("POST", "/collect",
                         body=json.dumps(payload),
                         headers={"Content-Type":
                                  "application/json"})
            conn.getresponse().read()
            conn.close()

        timer = threading.Timer(0.1, poster)
        timer.start()
        try:
            result = server.wait_for_payload(timeout=5)
        finally:
            timer.join()
        self.assertEqual(result, payload)


if __name__ == "__main__":
    unittest.main()

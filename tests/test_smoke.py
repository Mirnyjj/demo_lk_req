import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tools.smoke import SmokeFailure, check_endpoint, check_security_headers


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status = 503 if self.path == "/unavailable" else 200
        body = (
            b"invalid" if self.path == "/broken" else json.dumps({"ok": True}).encode()
        )
        self.send_response(status)
        if self.path != "/missing-security":
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class SmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_reads_live_successful_json(self):
        self.assertEqual(check_endpoint(self.base, "/healthy"), {"ok": True})

    def test_does_not_treat_failure_as_empty_data(self):
        with self.assertRaises(SmokeFailure):
            check_endpoint(self.base, "/unavailable")

    def test_allows_explicit_expected_error_status(self):
        self.assertEqual(check_endpoint(self.base, "/unavailable", 503), {"ok": True})

    def test_checks_required_security_headers(self):
        check_security_headers(self.base, "/healthy")
        with self.assertRaises(SmokeFailure):
            check_security_headers(self.base, "/missing-security")

    def test_rejects_invalid_success_response(self):
        with self.assertRaises(SmokeFailure):
            check_endpoint(self.base, "/broken")


if __name__ == "__main__":
    unittest.main()

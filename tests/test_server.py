"""Real HTTP integration tests using an ephemeral loopback server."""

import http.client
import json
import threading
import unittest

from commonlens.server import create_server


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(0)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request(self, path, body=None, headers=None, raw=False):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        data = body if raw else (json.dumps(body) if body is not None else None)
        hdrs = {"Content-Type": "application/json", **(headers or {})}
        connection.request("POST" if body is not None else "GET", path, data, hdrs)
        response = connection.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        connection.close()
        return result

    def test_health_and_static_assets(self):
        status, _, body = self.request("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")
        for path in ("/", "/style.css", "/app.js", "/favicon.svg"):
            status, headers, body = self.request(path)
            self.assertEqual(status, 200)
            self.assertIn("Content-Security-Policy", headers)
            self.assertGreater(len(body), 50)

    def test_compare_and_sweep_use_real_engine(self):
        status, _, raw = self.request(
            "/api/compare", {"profile_id": "builder", "k": 6, "topics": ["ai_work"]}
        )
        self.assertEqual(status, 200)
        body = json.loads(raw)
        self.assertEqual(len(body["runs"]), 5)
        self.assertTrue(all(x["topic"] == "ai_work" for x in body["runs"]["commonlens"]["items"]))
        status, _, raw = self.request("/api/sweep", {"k": 6, "topics": ["housing"]})
        self.assertEqual(status, 200)
        self.assertTrue(all(x["unique_topics"] == 1 for x in json.loads(raw)["rows"]))

    def test_import_then_compare_csv_without_changing_server_dataset(self):
        csv = "id,title,body,source,topic,viewpoint,published_at\nx,A useful post,Context,S,T,V,2026-01-01T00:00:00Z\n"
        status, _, raw = self.request("/api/import", {"format": "csv", "text": csv})
        self.assertEqual(status, 200)
        dataset = json.loads(raw)["dataset"]
        status, _, raw = self.request("/api/compare", {"dataset": dataset})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["runs"]["commonlens"]["metrics"]["count"], 1)
        _, _, raw = self.request("/api/bootstrap")
        self.assertEqual(len(json.loads(raw)["dataset"]["items"]), 60)

    def test_input_errors_are_json_and_do_not_crash_server(self):
        for payload in (
            {"k": -1},
            {"options": {"exploration": 20}},
            {"dataset": []},
            {"topics": "not a list"},
            {"policies": ["does-not-exist"]},
        ):
            with self.subTest(payload=payload):
                status, _, body = self.request("/api/compare", payload)
                self.assertEqual(status, 400)
                self.assertIn("error", json.loads(body))
        status, _, _ = self.request("/api/compare", '{"k": NaN}', raw=True)
        self.assertEqual(status, 400)
        status, _, _ = self.request("/api/health")
        self.assertEqual(status, 200)

    def test_asset_paths_are_allowlisted(self):
        for path in ("/../pyproject.toml", "/%2e%2e/LICENSE", "/commonlens/data/demo.json"):
            self.assertEqual(self.request(path)[0], 404)

    def test_cross_origin_and_unexpected_host_are_rejected(self):
        self.assertEqual(self.request("/api/compare", {}, headers={"Origin": "https://example.com"})[0], 403)
        self.assertEqual(self.request("/api/health", headers={"Host": "example.com"})[0], 403)

    def test_request_type_and_size_are_bounded(self):
        self.assertEqual(
            self.request("/api/compare", "{}", headers={"Content-Type": "text/plain"}, raw=True)[0], 415
        )
        # The server rejects an oversized declared body before reading it.
        self.assertEqual(
            self.request("/api/compare", "", headers={"Content-Length": "2000001"}, raw=True)[0], 413
        )


if __name__ == "__main__":
    unittest.main()

"""Real HTTP integration tests using an ephemeral loopback server."""

import http.client
import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from commonlens import __version__
from commonlens.data import load_demo
from commonlens.models import Options, fingerprint, item_text
from commonlens.server import create_server
from commonlens.session import FORMAT, MAX_SESSION_BYTES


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
        for path in ("/", "/style.css", "/app.js", "/inspection.js", "/favicon.svg"):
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

    def test_inspection_import_rechecks_current_custom_text(self):
        data = load_demo().to_dict()
        item = data["items"][0]
        item.update(title="🌴 An objection", body="One request.\n\nDisagreement proves disloyalty.")
        request = {"item_id": item["id"], "dataset": data}
        status, _, raw = self.request("/api/inspect", request)
        self.assertEqual(status, 200)
        report = json.loads(raw)["assessment"]
        report["findings"][0].update(review="accepted", note="Agreed")
        request["assessment"] = report
        status, _, raw = self.request("/api/inspect", request)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["assessment"], report)
        self.assertEqual(self.request("/api/inspect", {**request, "contextual": True})[0], 400)
        item["body"] += " New context."
        self.assertEqual(self.request("/api/inspect", request)[0], 400)
        self.assertEqual(self.request("/api/inspect", {"item_id": "unknown"})[0], 400)

    def test_wire_request_only_after_explicit_enablement_for_cli_and_browser(self):
        requests = []

        class MockProvider(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, self.headers["Authorization"], body))
                output = {"status": "completed", "limitations": ["Only this text."], "findings": []}
                choice = {"finish_reason": "stop", "message": {"content": json.dumps(output)}}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"choices": [choice]}).encode())

        with HTTPServer(("127.0.0.1", 0), MockProvider) as mock:
            thread = threading.Thread(target=mock.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{mock.server_port}/v1/chat/completions"
            config = {
                "COMMONLENS_API_KEY": "unit-test-secret",
                "COMMONLENS_MODEL": "mock",
                "COMMONLENS_ENDPOINT": url,
            }
            try:
                with patch.dict(os.environ, config):
                    item = load_demo().item("energy-01")
                    _, _, raw = self.request("/api/bootstrap")
                    self.assertNotIn(b"unit-test-secret", raw)
                    self.assertEqual(json.loads(raw)["provider"]["destination"], url)
                    args = [sys.executable, "-m", "commonlens", "inspect", item.id, "--contextual"]
                    preview = subprocess.run(args, capture_output=True, text=True, check=True)
                    self.assertIn(url, preview.stderr)
                    self.assertIn("title and body", preview.stderr)
                    payload = {"item_id": item.id, "text_fingerprint": fingerprint(item), "contextual": True}
                    for extra in (
                        {},
                        {"consent": True},
                        {"consent": "wrong"},
                        {"consent": url, "text_fingerprint": "old"},
                    ):
                        self.assertEqual(self.request("/api/inspect", {**payload, **extra})[0], 400)
                    self.assertEqual(requests, [])
                    status, _, raw = self.request("/api/inspect", {**payload, "consent": url})
                    self.assertEqual(status, 200)
                    report = json.loads(raw)["assessment"]
                    self.assertEqual(report["status"], "completed")
                    self.assertEqual(report["provenance"]["analyzer"], "contextual")
                    cli = subprocess.run(
                        [*args, "--send-to", url], capture_output=True, text=True, check=True
                    )
                    self.assertEqual(json.loads(cli.stdout), report)
                    self.assertNotIn("unit-test-secret", cli.stdout + cli.stderr)
                    self.assertEqual(len(requests), 2)
                    for path, authorization, body in requests:
                        self.assertEqual(
                            (path, authorization), ("/v1/chat/completions", "Bearer unit-test-secret")
                        )
                        self.assertEqual(
                            json.loads(body["messages"][1]["content"]), {"text": item_text(item)}
                        )
            finally:
                mock.shutdown()
                thread.join(timeout=2)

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
        for path in ("/api/import", "/api/passage", "/api/inspect", "/api/sweep"):
            self.assertEqual(self.request(path, "", headers={"Content-Length": "2000001"}, raw=True)[0], 413)
        self.assertEqual(
            self.request(
                "/api/session", "", headers={"Content-Length": str(MAX_SESSION_BYTES + 1)}, raw=True
            )[0],
            413,
        )

    def test_reading_session_is_stateless_and_never_authorizes_provider_access(self):
        config = {
            "COMMONLENS_ENDPOINT": "https://example.invalid/v1/chat/completions",
            "COMMONLENS_MODEL": "fixture",
            "COMMONLENS_API_KEY": "secret-for-tests",
        }
        passage = {
            "title": "Letters 🐝",
            "topic": "gardens",
            "body": "Disagreement proves disloyalty.",
            "source": "Test bulletin",
            "published_at": "2026-01-12T00:00:00Z",
        }
        with patch.dict(os.environ, config), patch("commonlens.provider._post") as wire:
            status, _, raw = self.request(
                "/api/passage", {"dataset": None, "passage": passage, "include_topic": True}
            )
            self.assertEqual(status, 200)
            first = json.loads(raw)
            _, _, raw = self.request(
                "/api/inspect", {"dataset": first["dataset"], "item_id": first["item_id"]}
            )
            assessment = json.loads(raw)["assessment"]
            assessment["findings"][0].update(review="accepted", note="Review again after the meeting.")
            _, _, raw = self.request(
                "/api/passage",
                {
                    "dataset": first["dataset"],
                    "passage": {**passage, "topic": "other"},
                    "include_topic": False,
                },
            )
            second = json.loads(raw)
            settings = {
                "profile_id": first["profile_id"],
                "query": "",
                "topics": ["gardens", "other"],
                "k": 4,
                "options": Options().__dict__,
            }
            _, _, raw = self.request(
                "/api/compare",
                {
                    **settings,
                    "dataset": second["dataset"],
                    "added_id": second["item_id"],
                },
            )
            before = json.loads(raw)
            self.assertFalse(before.pop("added_eligible"))
            envelope = {
                "format": FORMAT,
                "schema_version": 1,
                "version": __version__,
                "dataset": second["dataset"],
                "settings": {**settings, "displayed": {"left": "engagement", "right": "commonlens"}},
                "assessments": {first["item_id"]: assessment},
            }
            request = json.dumps(envelope).encode().ljust(MAX_SESSION_BYTES)
            status, _, raw = self.request("/api/session", request, raw=True)
            self.assertEqual(status, 200)
            result = json.loads(raw)
            self.assertEqual(result["session"], envelope)
            self.assertEqual(result["comparison"], before)
            self.assertFalse(any(value.encode() in raw for value in config.values()))
            self.assertEqual(
                self.request("/api/session", {**envelope, "consent": config["COMMONLENS_ENDPOINT"]})[0], 400
            )
            self.assertEqual(self.request("/api/session", b'{"version":1,"version":2}', raw=True)[0], 400)
            self.assertEqual(self.request("/api/session", b'{"version":"\xff"}', raw=True)[0], 400)
            wire.assert_not_called()
        _, _, raw = self.request("/api/bootstrap")
        self.assertEqual(json.loads(raw)["dataset"], load_demo().to_dict())


if __name__ == "__main__":
    unittest.main()

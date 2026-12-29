import json
import io
from pathlib import Path
import sys
import unittest
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


class AppTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        stats_env = patch.dict("os.environ", {"FOTD_STATS_DIR": directory.name})
        stats_env.start()
        self.addCleanup(stats_env.stop)
        self.stats_directory = Path(directory.name)

    def test_fact_requests_are_recorded_but_invalid_requests_are_not(self):
        status, body = self.request("/api/fact", "category=Antennas")
        self.assertEqual(status[0], "200 OK")
        fact = json.loads(body)
        self.request("/api/fact", "category=Invalid")
        paths = list(self.stats_directory.glob("facts-*.jsonl"))
        self.assertEqual(len(paths), 1)
        records = [json.loads(line) for line in paths[0].read_text().splitlines()]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["c"], fact["category"])
        self.assertEqual(records[0]["id"], fact["id"])
        self.assertEqual(records[0]["v"], 1)
        self.assertTrue(records[0]["at"].endswith("+00:00"))

    def test_logging_failure_does_not_prevent_serving_a_fact(self):
        errors = io.StringIO()
        result = []
        with patch.object(app, "record_fact", side_effect=OSError("unwritable")):
            body = b"".join(app.application({"PATH_INFO": "/api/fact", "wsgi.errors": errors},
                                            lambda status, headers: result.append(status)))
        self.assertEqual(result[0], "200 OK")
        self.assertIn("fact", json.loads(body))
        self.assertIn("unwritable", errors.getvalue())

    def test_catalog_ids_are_numeric_and_unique_per_category(self):
        with app.FACTS_PATH.open(encoding="utf-8") as source:
            catalog = json.load(source)
        seen = set()
        for state in ("vetted", "pending"):
            for category, entries in catalog[state]["category"].items():
                for entry in entries:
                    fact_id = entry.get("id")
                    with self.subTest(state=state, category=category, fact_id=fact_id):
                        self.assertIsInstance(fact_id, str)
                        self.assertRegex(fact_id, r"^[0-9]+$")
                        key = (category, fact_id)
                        self.assertNotIn(key, seen, f"Duplicate ID {fact_id!r} in category {category!r}")
                        seen.add(key)

    def test_reference_is_returned_only_for_valid_web_urls(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "facts.json"
            with patch.object(app, "FACTS_PATH", path):
                for ref, expected in [({"url": "https://example.org/topic"}, {"url": "https://example.org/topic", "title": None}),
                                      ({"url": "https://example.org/topic", "title": "More information"}, {"url": "https://example.org/topic", "title": "More information"}),
                                      ({"url": "javascript:alert(1)"}, None), ({"url": "https://"}, None), ({"title": "Missing URL"}, None), (None, None)]:
                    path.write_text(json.dumps({"vetted": {"category": {"Test": [{"id": "one", "fact": "Fact", "ref": ref}]}}, "pending": {"category": {}}}))
                    status, body = self.request("/api/fact", "category=Test")
                    self.assertEqual(status[0], "200 OK")
                    self.assertEqual(json.loads(body)["ref"], expected)

    def request(self, path, query=""):
        result = []
        body = b"".join(app.application({"PATH_INFO": path, "QUERY_STRING": query},
                                         lambda status, headers: result.append((status, dict(headers)))))
        return result[0], body

    def test_stats_dashboard_route(self):
        with patch.object(app.dashboard_auth, "check", return_value=None):
            status, body = self.request("/", "view=stats&period=30")
            self.assertEqual(status[0], "200 OK")
            self.assertIn(b"Fact usage statistics", body)
            self.assertIn(b'aria-current="page">Last 30 days', body)
            status, _ = self.request("/", "view=stats&period=invalid")
            self.assertEqual(status[0], "400 Bad Request")
        status, body = self.request("/")
        self.assertEqual(status[0], "200 OK")
        self.assertNotIn(b"Fact usage statistics", body)

    def test_catalog_has_expected_categories(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "facts.json"
            path.write_text(json.dumps({"vetted": {"category": {"Visible": [{"id": "v", "fact": "Ready"}]}},
                                        "pending": {"category": {"Pending": [{"id": "u", "fact": "Not ready"}]}}}))
            with patch.object(app, "FACTS_PATH", path):
                status, body = self.request("/api/categories")
                self.assertEqual(json.loads(body)["categories"], ["Visible"])
                status, body = self.request("/api/fact")
                self.assertEqual(json.loads(body)["id"], "v")
                status, _ = self.request("/api/fact", "category=Pending")
                self.assertEqual(status[0], "400 Bad Request")

    def test_category_api_and_fact_api(self):
        status, body = self.request("/api/categories")
        self.assertEqual(status[0], "200 OK")
        self.assertIn("Radios", json.loads(body)["categories"])
        status, body = self.request("/api/fact", "category=Antennas")
        self.assertEqual(status[0], "200 OK")
        self.assertEqual(json.loads(body)["category"], "Antennas")

    def test_fact_image_is_included_and_served(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "facts.json"
            path.write_text(json.dumps({"vetted": {"category": {"Test": [{"id": "001", "fact": "Illustrated fact", "image": "example.png"}]}}, "pending": {"category": {}}}))
            (path.parent / "images").mkdir()
            (path.parent / "images" / "example.png").write_bytes(b"image bytes")
            with patch.object(app, "FACTS_PATH", path):
                status, body = self.request("/api/fact", "category=Test")
                self.assertEqual(json.loads(body)["image"], "example.png")
                status, body = self.request("/images/example.png")
                self.assertEqual(status[0], "200 OK")
                self.assertEqual(body, b"image bytes")
                status, _ = self.request("/images/../facts.json")
                self.assertEqual(status[0], "404 Not Found")

    def test_image_only_selects_an_image_enabled_fact(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "facts.json"
            path.write_text(json.dumps({"vetted": {"category": {"Test": [
                {"id": "001", "fact": "No image"},
                {"id": "002", "fact": "Has image", "image": "example.png"},
                {"id": "003", "fact": "Missing image", "image": "missing.png"}
            ]}}, "pending": {"category": {}}}))
            (path.parent / "images").mkdir()
            (path.parent / "images" / "example.png").write_bytes(b"image bytes")
            with patch.object(app, "FACTS_PATH", path):
                fact = app.choose_fact("Test", image_only=True)
                self.assertEqual(fact["id"], "002")
                status, body = self.request("/api/fact", "category=Test&imageonly=true")
                self.assertEqual(status[0], "200 OK")
                self.assertEqual(json.loads(body)["image"], "example.png")
        status, body = self.request("/api/fact", "imageonly=perhaps")
        self.assertEqual(status[0], "400 Bad Request")
        self.assertIn("Invalid imageonly", json.loads(body)["error"])

    def test_feedback_link_respects_the_hidden_attribute(self):
        stylesheet = (Path(app.ROOT) / "static" / "style.css").read_text()
        self.assertIn("#feedback[hidden] { display: none; }", stylesheet)
        self.assertIn("#image-button[hidden] { display: none; }", stylesheet)

    def test_all_category_refresh_uses_category_and_id_to_avoid_repeats(self):
        catalog = [{"category": "One", "id": "001", "image": None},
                   {"category": "Two", "id": "001", "image": None}]
        with patch.object(app, "facts", return_value=catalog):
            result = app.choose_fact(previous="001", previous_category="One")
            self.assertEqual(result["category"], "Two")

    def test_credit_icon_is_inside_the_widget_header_area(self):
        template = (Path(app.ROOT) / "templates" / "index.html").read_text()
        stylesheet = (Path(app.ROOT) / "static" / "style.css").read_text()
        self.assertIn('class="credit" tabindex="0" aria-label="Powered by KR4ML.net"', template)
        self.assertIn(".credit { position: absolute; top: 14px; right: 16px;", stylesheet)

    def test_invalid_category_is_rejected(self):
        status, body = self.request("/api/fact", "category=Not+A+Category")
        self.assertEqual(status[0], "400 Bad Request")
        self.assertIn("Invalid category", json.loads(body)["error"])

    def test_previous_fact_is_avoided_when_possible(self):
        first = app.choose_fact("Radios")
        next_fact = app.choose_fact("Radios", first["id"])
        self.assertNotEqual(first["id"], next_fact["id"])

    def test_mount_redirect_preserves_query(self):
        result = []
        app.application({"PATH_INFO": "", "SCRIPT_NAME": "/fotd", "QUERY_STRING": "category=Radios"},
                        lambda status, headers: result.append((status, dict(headers))))
        self.assertEqual(result[0][1]["Location"], "/fotd/?category=Radios")


if __name__ == "__main__":
    unittest.main()

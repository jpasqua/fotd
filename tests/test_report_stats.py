import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("report_stats", Path(__file__).resolve().parents[1] / "scripts" / "report_stats.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class ReportTests(unittest.TestCase):
    def test_summary_csv_and_invalid_records(self):
        with tempfile.TemporaryDirectory() as directory:
            records = [
                {"v": 1, "at": "2026-12-13T12:00:00+00:00", "c": "Electronics / RF", "id": "001"},
                {"v": 1, "at": "2026-12-14T12:00:00+00:00", "c": "Radios", "id": "001"},
                {"v": 1, "at": "invalid", "c": "Radios", "id": "002"},
            ]
            (Path(directory) / "facts-2026-12.jsonl").write_text("\n".join(map(json.dumps, records)))
            for csv_mode in (False, True):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    report.main(directory, csv_mode)
                self.assertIn("Skipping invalid record", err.getvalue())
                if csv_mode:
                    self.assertIn("time_utc,category,fact_id", out.getvalue())
                    self.assertIn("Electronics / RF,001", out.getvalue())
                else:
                    self.assertIn("Total facts served: 2", out.getvalue())
                    self.assertIn("2026-12-13: 1", out.getvalue())
                    self.assertIn("Electronics / RF / 001: 1", out.getvalue())

import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest

import stats_dashboard


class DashboardTests(unittest.TestCase):
    def test_all_history_and_last_30_utc_days(self):
        with tempfile.TemporaryDirectory() as directory:
            events = [
                {'v': 1, 'at': '2026-11-30T12:00:00+00:00', 'c': '<Old>', 'id': '001'},
                {'v': 1, 'at': '2026-12-01T00:00:00+00:00', 'c': 'Antennas', 'id': '002'},
                {'v': 1, 'at': '2026-12-30T00:00:00+00:00', 'c': 'Future', 'id': '003'},
            ]
            Path(directory, 'facts-2026-12.jsonl').write_text(''.join(json.dumps(event) + '\n' for event in events))
            now = dt.datetime(2026, 12, 30, tzinfo=dt.timezone.utc)
            catalog = [{'category': 'Antennas', 'id': '002', 'fact': 'A <fact>'}]
            all_html = stats_dashboard.render(directory, catalog, now=now).decode()
            recent = stats_dashboard.render(directory, catalog, period='30', now=now).decode()
            self.assertIn('<strong>3</strong>', all_html)
            self.assertIn('&lt;Old&gt;', all_html)
            self.assertNotIn('A &lt;fact&gt;', all_html)
            fact_html = stats_dashboard.render(directory, catalog, now=now, section='facts').decode()
            self.assertIn('A &lt;fact&gt;', fact_html)
            self.assertIn('&lt;Old&gt;', fact_html)
            self.assertIn('<details open><summary>By day</summary>', all_html)
            self.assertIn('<details open><summary>By category</summary>', all_html)
            self.assertIn('<details id="facts"><summary>By fact</summary>', all_html)
            self.assertIn('<strong>2</strong>', recent)
            self.assertNotIn('&lt;Old&gt;', recent)
            self.assertIn('2026-12-01', recent)

    def test_empty_dashboard(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIn('No events in this period', stats_dashboard.render(directory, []).decode())


if __name__ == '__main__':
    unittest.main()

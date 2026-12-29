import datetime as dt
from pathlib import Path
import tempfile
import unittest

from scripts import create_test_stats, stats_store


class SyntheticStatsTests(unittest.TestCase):
    def test_boundaries_and_existing_directory(self):
        for today in (dt.date(2027, 1, 31), dt.date(2027, 3, 2)):
            with self.subTest(today=today), tempfile.TemporaryDirectory() as parent:
                root = Path(parent) / 'sample'
                create_test_stats.main(root, today)
                counts = stats_store.snapshot(root)
                self.assertEqual(sum(counts.values()), 6)
                cutoff = today - dt.timedelta(days=29)
                self.assertEqual(sum(count for (day, _, _), count in counts.items()
                                     if cutoff <= dt.date.fromisoformat(day) <= today), 3)
                before = dict(counts)
                self.assertGreater(stats_store.reduce(root, dt.datetime.combine(today, dt.time(), dt.timezone.utc)), 0)
                self.assertEqual(stats_store.snapshot(root), before)
                with self.assertRaises(FileExistsError):
                    create_test_stats.main(root, today)
                self.assertEqual(stats_store.snapshot(root), before)


if __name__ == '__main__':
    unittest.main()

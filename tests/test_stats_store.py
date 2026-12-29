import datetime as dt
import json
import multiprocessing
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import stats_store
import stats_dashboard

NOW = dt.datetime(2027, 1, 31, tzinfo=dt.timezone.utc)


def record(at='2026-12-31T23:00:00+00:00', category='Antennas', fact_id='001'):
    return {'v': 1, 'at': at, 'c': category, 'id': fact_id}


def write_records(path, records):
    path.write_text(''.join(json.dumps(row) + '\n' for row in records))


def child_append(directory, ready):
    ready.set()
    stats_store.append(directory, record())


class StoreTests(unittest.TestCase):
    def test_reduction_archive_dashboard_and_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / 'facts-2026-12.jsonl'
            current = root / 'facts-2027-01.jsonl'
            write_records(old, [record(), record(category='Radios')])
            write_records(current, [record('2027-01-02T00:00:00+00:00')])
            before = stats_store.snapshot(root)
            self.assertEqual(stats_store.reduce(root, NOW), 1)
            self.assertEqual(stats_store.snapshot(root), before)
            self.assertTrue(old.exists())
            self.assertTrue(current.exists())
            self.assertEqual(stats_store.read_summary(root)['files'], [old.name])
            self.assertEqual(stats_store.reduce(root, NOW), 0)
            with self.assertRaisesRegex(ValueError, 'already reduced'):
                stats_store.append(root, record())
            self.assertEqual(len(stats_store.raw_snapshot(root)), 3)
            script = Path(__file__).resolve().parents[1] / 'scripts' / 'report_stats.py'
            result = subprocess.run([sys.executable, str(script), directory, '--aggregate-csv'], capture_output=True, text=True, check=True)
            self.assertIn('2026-12-31,Antennas,001,1', result.stdout)
            old.unlink()  # Simulate manually archiving an incorporated file.
            self.assertEqual(stats_store.snapshot(root), before)
            self.assertIn('<strong>3</strong>', stats_dashboard.render(root, now=NOW).decode())
            self.assertIn('<strong>1</strong>', stats_dashboard.render(root, period='30', now=NOW).decode())
            result = subprocess.run([sys.executable, str(script), directory, '--csv'], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, '')
            self.assertIn(old.name, result.stderr)
            write_records(old, [record(), record(category='Radios')])
            self.assertEqual(len(stats_store.raw_snapshot(root)), 3)

    def test_cutoff_and_late_older_log(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            january = root / 'facts-2027-01.jsonl'
            write_records(january, [record('2027-01-31T00:00:00+00:00')])
            self.assertEqual(stats_store.reduce(root, dt.datetime(2027, 3, 1, tzinfo=dt.timezone.utc)), 0)
            self.assertEqual(stats_store.reduce(root, dt.datetime(2027, 3, 2, tzinfo=dt.timezone.utc)), 1)
            november = root / 'facts-2026-11.jsonl'
            write_records(november, [record('2026-11-15T00:00:00+00:00')])
            self.assertEqual(stats_store.reduce(root, dt.datetime(2027, 3, 2, tzinfo=dt.timezone.utc)), 1)
            self.assertEqual(stats_store.read_summary(root)['files'], [november.name, january.name])
            self.assertEqual(sum(stats_store.snapshot(root).values()), 2)

    def test_invalid_source_and_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / 'facts-2026-12.jsonl'
            old.write_text(json.dumps(record()) + '\ninvalid\n')
            with self.assertRaisesRegex(ValueError, 'Invalid record'):
                stats_store.reduce(root, NOW)
            self.assertFalse((root / 'summary.json').exists())
            write_records(old, [record('2027-01-01T00:00:00+00:00')])
            with self.assertRaisesRegex(ValueError, 'does not match'):
                stats_store.reduce(root, NOW)
            (root / 'summary.json').write_text('{invalid')
            with self.assertRaisesRegex(ValueError, 'Cannot read statistics summary'):
                stats_store.snapshot(root)
            with self.assertRaises(ValueError):
                stats_store.reduce(root, NOW)
            self.assertTrue(old.exists())

    def test_interruption_before_and_after_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / 'facts-2026-12.jsonl'
            write_records(old, [record()])
            with patch('scripts.stats_store.os.replace', side_effect=OSError('failed')):
                with self.assertRaises(OSError):
                    stats_store.reduce(root, NOW)
            self.assertFalse((root / 'summary.json').exists())
            with patch('scripts.stats_store.sync_directory', side_effect=OSError('interrupted')):
                with self.assertRaises(OSError):
                    stats_store.reduce(root, NOW)
            self.assertEqual(sum(stats_store.snapshot(root).values()), 1)
            self.assertEqual(stats_store.reduce(root, NOW), 0)
            self.assertTrue(old.exists())

    def test_writer_waits_for_reader(self):
        with tempfile.TemporaryDirectory() as directory:
            ready = multiprocessing.Event()
            with stats_store.lock(directory):
                process = multiprocessing.Process(target=child_append, args=(directory, ready))
                process.start()
                self.assertTrue(ready.wait(5))
                process.join(0.2)
                self.assertTrue(process.is_alive())
            process.join(5)
            self.assertEqual(process.exitcode, 0)
            self.assertEqual(sum(stats_store.snapshot(directory).values()), 1)


if __name__ == '__main__':
    unittest.main()

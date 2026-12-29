"""Consistent fact-log snapshots and crash-safe historical reduction."""
from collections import Counter
from contextlib import contextmanager
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import tempfile

FILE = re.compile(r'facts-(\d{4})-(\d{2})\.jsonl\Z')


@contextmanager
def lock(directory, exclusive=False):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / '.stats.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def valid_filename(name):
    match = FILE.fullmatch(name) if isinstance(name, str) else None
    return bool(match and 1 <= int(match[1]) <= 9999 and 1 <= int(match[2]) <= 12)


def valid_fact(category, fact_id):
    return (isinstance(category, str) and bool(category.strip()) and isinstance(fact_id, str)
            and fact_id.isascii() and fact_id.isdigit())


def read_summary(directory):
    path = Path(directory) / 'summary.json'
    if not path.exists():
        return {'v': 1, 'files': [], 'counts': []}
    try:
        with path.open(encoding='utf-8') as handle:
            data = json.load(handle)
        if not isinstance(data, dict) or type(data.get('v')) is not int or data['v'] != 1:
            raise ValueError('unsupported format')
        files, rows = data['files'], data['counts']
        if (not isinstance(files, list) or any(not valid_filename(name) for name in files)
                or len(set(files)) != len(files) or not isinstance(rows, list)):
            raise ValueError('invalid file list or counts')
        seen = set()
        for row in rows:
            day, category, fact_id, count = row['date'], row['category'], row['fact_id'], row['count']
            if (dt.date.fromisoformat(day).isoformat() != day or not valid_fact(category, fact_id)
                    or type(count) is not int or count <= 0):
                raise ValueError('invalid count')
            key = (day, category, fact_id)
            if key in seen:
                raise ValueError('duplicate count')
            seen.add(key)
        return data
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ValueError(f'Cannot read statistics summary {path}: {exc}') from exc


def read_events(path, strict=False):
    with path.open(encoding='utf-8') as handle:
        for number, line in enumerate(handle, 1):
            try:
                event = json.loads(line)
                if (not isinstance(event, dict) or type(event.get('v')) is not int or event['v'] != 1
                        or not isinstance(event.get('at'), str)
                        or not valid_fact(event.get('c'), event.get('id'))):
                    raise ValueError('invalid fields')
                stamp = dt.datetime.fromisoformat(event['at'])
                if stamp.utcoffset() != dt.timedelta(0):
                    raise ValueError('timestamp is not UTC')
                yield event['at'], event['c'], event['id']
            except (ValueError, TypeError, KeyError) as exc:
                if strict:
                    raise ValueError(f'Invalid record in {path} line {number}: {exc}') from exc
                print(f'Skipping invalid record in {path} line {number}', file=sys.stderr)


def summary_counts(summary):
    return Counter({(row['date'], row['category'], row['fact_id']): row['count'] for row in summary['counts']})


def snapshot(directory):
    with lock(directory):
        summary = read_summary(directory)
        counts = summary_counts(summary)
        for path in sorted(Path(directory).glob('facts-*.jsonl')):
            if path.name not in summary['files']:
                for timestamp, category, fact_id in read_events(path):
                    counts[(dt.datetime.fromisoformat(timestamp).date().isoformat(), category, fact_id)] += 1
        return counts


def raw_snapshot(directory):
    with lock(directory):
        summary = read_summary(directory)
        missing = [name for name in summary['files'] if not (Path(directory) / name).is_file()]
        if missing:
            raise ValueError('Individual-event CSV is incomplete; restore archived logs: ' + ', '.join(missing))
        return [event for path in sorted(Path(directory).glob('facts-*.jsonl')) for event in read_events(path)]


def append(directory, event):
    directory = Path(directory)
    with lock(directory, exclusive=True):
        summary = read_summary(directory)
        stamp = dt.datetime.fromisoformat(event['at']).astimezone(dt.timezone.utc)
        name = f'facts-{stamp:%Y-%m}.jsonl'
        if name in summary['files']:
            raise ValueError(f'Cannot append to already reduced file {name}.')
        with (directory / name).open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(event, separators=(',', ':'), ensure_ascii=False) + '\n')
            handle.flush()


def sync_directory(directory):
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def reduce(directory, now=None):
    directory = Path(directory)
    today = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).date()
    cutoff_month = (today - dt.timedelta(days=29)).strftime('%Y-%m')
    with lock(directory, exclusive=True):
        summary = read_summary(directory)
        counts = summary_counts(summary)
        incorporated = set(summary['files'])
        eligible = []
        for path in sorted(directory.glob('facts-*.jsonl')):
            if not valid_filename(path.name):
                raise ValueError(f'Invalid statistics filename: {path.name}')
            if path.name not in incorporated and path.name[6:13] < cutoff_month:
                eligible.append(path)
        for path in eligible:
            for timestamp, category, fact_id in read_events(path, strict=True):
                day = dt.datetime.fromisoformat(timestamp).date().isoformat()
                if day[:7] != path.name[6:13]:
                    raise ValueError(f'Event date does not match filename: {path.name}')
                counts[(day, category, fact_id)] += 1
        if eligible:
            incorporated.update(path.name for path in eligible)
            rows = [dict(date=day, category=category, fact_id=fact_id, count=count)
                    for (day, category, fact_id), count in sorted(counts.items())]
            temp_name = None
            try:
                with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=directory, prefix='.summary-', delete=False) as handle:
                    temp_name = handle.name
                    json.dump({'v': 1, 'files': sorted(incorporated), 'counts': rows}, handle, separators=(',', ':'), ensure_ascii=False)
                    handle.write('\n')
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_name, directory / 'summary.json')
                temp_name = None
                sync_directory(directory)
            finally:
                if temp_name is not None:
                    os.unlink(temp_name)
        return len(eligible)

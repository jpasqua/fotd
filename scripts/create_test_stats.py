#!/usr/bin/env python3
"""Create isolated synthetic fact logs for local statistics testing."""
import argparse
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(directory, today=None):
    directory = Path(directory)
    today = today or dt.datetime.now(dt.timezone.utc).date()
    with (ROOT / 'data' / 'facts.json').open(encoding='utf-8') as source:
        groups = json.load(source)['vetted']['category']
    facts = [(category, item['id']) for category, items in groups.items() for item in items
             if isinstance(item, dict) and isinstance(item.get('id'), str)
             and item['id'].isascii() and item['id'].isdigit()]
    if len(facts) < 2:
        raise ValueError('The catalog needs at least two vetted facts.')
    second = next((fact for fact in facts if fact[0] != facts[0][0]), facts[1])
    first = today - dt.timedelta(days=29)
    old = first.replace(day=1) - dt.timedelta(days=1)
    older = old.replace(day=1) - dt.timedelta(days=1)
    samples = [(older, facts[0]), (old, second), (first - dt.timedelta(days=1), facts[0]),
               (first, second), (today, facts[0]), (today, facts[0])]
    directory.mkdir(parents=True, exist_ok=False)
    for day, (category, fact_id) in samples:
        event = {'v': 1, 'at': f'{day.isoformat()}T12:00:00+00:00', 'c': category, 'id': fact_id}
        with (directory / f'facts-{day:%Y-%m}.jsonl').open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(event, separators=(',', ':'), ensure_ascii=False) + '\n')
    print(f'Created {len(samples)} synthetic events in {directory}.')
    print(f'Last 30 UTC calendar days: {first} through {today} (3 events).')
    print('Earlier dates contain 3 events; only full months before the window are eligible for reduction.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', help='new directory to create (must not already exist)')
    main(parser.parse_args().directory)

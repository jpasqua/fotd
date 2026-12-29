#!/usr/bin/env python3
"""Summarize fact usage or export events and aggregate counts as CSV."""
import argparse
from collections import Counter
import csv
import sys

try:
    from scripts import stats_store
except ModuleNotFoundError:
    import stats_store


def main(directory, export_csv=False, aggregate_csv=False):
    if export_csv:
        records = stats_store.raw_snapshot(directory)
        writer = csv.writer(sys.stdout, lineterminator='\n')
        writer.writerow(('time_utc', 'category', 'fact_id'))
        writer.writerows(records)
        return
    counts = stats_store.snapshot(directory)
    if aggregate_csv:
        writer = csv.writer(sys.stdout, lineterminator='\n')
        writer.writerow(('date_utc', 'category', 'fact_id', 'count'))
        for (day, category, fact_id), count in sorted(counts.items()):
            writer.writerow((day, category, fact_id, count))
        return
    days, categories, facts = Counter(), Counter(), Counter()
    for (day, category, fact_id), count in counts.items():
        days[day] += count
        categories[category] += count
        facts[(category, fact_id)] += count
    print(f'Total facts served: {sum(days.values())}')
    for heading, values in (('By UTC date', days), ('By category', categories), ('By fact', facts)):
        print(f'\n{heading}:')
        for key, count in sorted(values.items()):
            label = ' / '.join(key) if isinstance(key, tuple) else key
            print(f'  {label}: {count}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Summarize or export fact usage statistics.')
    parser.add_argument('directory', help='directory containing fact logs')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--csv', action='store_true', help='export individual events (requires all retained logs)')
    group.add_argument('--aggregate-csv', action='store_true', help='export daily counts by category and fact')
    args = parser.parse_args()
    try:
        main(args.directory, args.csv, args.aggregate_csv)
    except (OSError, ValueError) as exc:
        print(f'Statistics report failed: {exc}', file=sys.stderr)
        sys.exit(1)

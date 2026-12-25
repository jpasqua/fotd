#!/usr/bin/env python3
"""Summarize fact views or export individual events as CSV."""
import argparse
from collections import Counter
import csv
import datetime as dt
import json
from pathlib import Path
import sys


def events(directory):
    for path in sorted(Path(directory).glob("facts-*.jsonl")):
        with path.open(encoding="utf-8") as log:
            for line_number, line in enumerate(log, 1):
                try:
                    event = json.loads(line)
                    if (not isinstance(event, dict) or type(event.get("v")) is not int
                            or event["v"] != 1 or not isinstance(event.get("at"), str)
                            or not isinstance(event.get("c"), str) or not event["c"].strip()
                            or not isinstance(event.get("id"), str) or not event["id"].isascii()
                            or not event["id"].isdigit()):
                        raise ValueError("Invalid record")
                    timestamp = dt.datetime.fromisoformat(event["at"])
                    if timestamp.utcoffset() != dt.timedelta(0):
                        raise ValueError("Timestamp is not UTC")
                    yield event["at"], event["c"], event["id"]
                except (ValueError, TypeError, KeyError):
                    print(f"Skipping invalid record in {path}:{line_number}", file=sys.stderr)


def main(directory, export_csv=False):
    if export_csv:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(("time_utc", "category", "fact_id"))
        writer.writerows(events(directory))
        return
    days, categories, facts = Counter(), Counter(), Counter()
    for timestamp, category, fact_id in events(directory):
        days[timestamp[:10]] += 1
        categories[category] += 1
        facts[(category, fact_id)] += 1
    print(f"Total facts served: {sum(days.values())}")
    for heading, counts in (("By UTC date", days), ("By category", categories), ("By fact", facts)):
        print(f"\n{heading}:")
        for key, count in sorted(counts.items()):
            label = " / ".join(key) if isinstance(key, tuple) else key
            print(f"  {label}: {count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Summarize or export fact usage statistics.")
    parser.add_argument("directory", help="directory containing fact logs")
    parser.add_argument("--csv", action="store_true", help="export individual fact views as CSV")
    args = parser.parse_args()
    main(args.directory, args.csv)

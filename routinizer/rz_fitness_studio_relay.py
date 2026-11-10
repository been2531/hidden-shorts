#!/usr/bin/env python3
"""Print new lines from ai_queue/fitness_studio.jsonl for a Fitness Studio routine.

Same cursor pattern as the Stock relay (a sibling .relayed file holds the number
of lines already shown). First run with no cursor records the current line count
and prints nothing, so older items are not replayed. Later runs print only the
lines appended since then, then advance the cursor.

Does not send Telegram, does not message anyone, and does not create a routine.

  python3 /home/box/routinizer/repos/hidden-shorts-routinizer/routinizer/rz_fitness_studio_relay.py
  python3 .../rz_fitness_studio_relay.py --dry-run   # print new lines, do not advance the cursor
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import rz_common as rz  # noqa: E402

ROOT = rz.ROOT
JSONL = os.path.join(ROOT, "ai_queue", "fitness_studio.jsonl")
CURSOR = os.path.join(ROOT, "ai_queue", "fitness_studio.relayed")


def read_lines(path):
    if not os.path.isfile(path):
        return []
    return open(path, encoding="utf-8").read().splitlines()


def read_cursor(path, n_lines):
    if not os.path.isfile(path):
        return None
    try:
        return max(0, int(open(path, encoding="utf-8").read().strip() or "0"))
    except ValueError:
        return n_lines


def write_cursor(path, n):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(str(int(n)) + "\n")
    os.replace(tmp, path)


def new_lines(jsonl=None, cursor=None, dry=False):
    jsonl = jsonl or JSONL
    cursor = cursor or CURSOR
    lines = read_lines(jsonl)
    cur = read_cursor(cursor, len(lines))
    if cur is None:
        # First run: do not dump history. The pending db_row review (and any
        # older items) stay with Fitness Studio until a new line is appended.
        if not dry:
            write_cursor(cursor, len(lines))
        return []
    fresh = lines[cur:]
    if not dry:
        write_cursor(cursor, len(lines))
    return fresh


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true",
                    help="print new lines but do not advance the cursor")
    ap.add_argument("--jsonl", default=None, help="override path (tests)")
    ap.add_argument("--cursor", default=None, help="override cursor path (tests)")
    a = ap.parse_args(argv)
    for line in new_lines(jsonl=a.jsonl, cursor=a.cursor, dry=a.dry_run):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())

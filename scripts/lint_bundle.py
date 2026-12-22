#!/usr/bin/env python3
"""Checks a bundle file before it is signed or published.

    python3 -I scripts/lint_bundle.py android/carrier-bundle.json

Fails (exit 1, one line per problem) on:
  - anything that is not strict JSON: NaN/Infinity, or the same key twice in one object. Android's
    JSON parser silently keeps the LAST of a duplicated key, so a phone could run a value the
    reviewer never saw, and the app's own tests would not catch it;
  - a channel that doesn't match the folder. A file under test/ must say "channel": "test", so it
    can never be replayed on the live channel (the app refuses it there). Any other file must be
    live: no channel field, or "channel": "live".
Run by sign.sh and verify.sh. Python 3 standard library only.
"""
import json
import os
import sys


class _Problem(Exception):
    pass


def _no_duplicates(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise _Problem(f'key "{key}" appears twice in one object')
        seen[key] = value
    return seen


def _no_constants(name):
    raise _Problem(f"{name} is not valid JSON")


def _is_test_path(path):
    parts = os.path.normpath(path).replace("\\", "/").split("/")
    return "test" in parts[:-1]


def lint(path, text):
    """Problems with the bundle at `path` whose contents are `text`; empty means it is fine."""
    try:
        bundle = json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_no_constants)
    except _Problem as e:
        return [str(e)]
    except ValueError as e:
        return [f"not valid JSON: {e}"]
    if not isinstance(bundle, dict):
        return ["the top level is not a JSON object"]
    channel = bundle.get("channel", "live")
    if channel not in ("live", "test"):
        return [f'channel "{channel}" is not live or test']
    if _is_test_path(path) and channel != "test":
        return [f'{path} is in the test folder but does not say "channel": "test"']
    if not _is_test_path(path) and channel != "live":
        return [f'{path} says "channel": "test" but is not in the test folder']
    return []


def main(argv):
    if len(argv) != 2:
        print("usage: scripts/lint_bundle.py <path/to/carrier-bundle.json>", file=sys.stderr)
        return 2
    path = argv[1]
    with open(path, encoding="utf-8") as f:
        problems = lint(path, f.read())
    for p in problems:
        print(f"{path}: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

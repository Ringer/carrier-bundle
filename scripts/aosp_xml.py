#!/usr/bin/env python3
"""Generate the AOSP CarrierConfig submission file from a carrier bundle.

    python3 -I scripts/aosp_xml.py android/carrier-bundle.json                 # print to stdout
    python3 -I scripts/aosp_xml.py android/carrier-bundle.json -o OUT.xml      # write a file
    python3 -I scripts/aosp_xml.py android/carrier-bundle.json --compare F.xml # check against a filed copy

Which entries go in, per the bundle's own `aosp` field:
  both      - the app pushes it and the AOSP file carries it
  upstream  - only the AOSP file carries it
  app       - app only (handset vendor keys); never in the AOSP file
Where an entry has `upstreamValue`, the AOSP file uses that instead of `value`.

The output keeps the bundle's order. --compare ignores order and exits 1 on any key, type or value
difference. Python 3 standard library only.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

HEADER = '<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n'
INDENT = "    "

# bundle type -> (scalar tag, array tag)
SCALARS = {"bool": "boolean", "int": "int", "long": "long", "string": "string"}
ARRAYS = {"bool[]": "boolean-array", "int[]": "int-array", "long[]": "long-array", "string[]": "string-array"}
AOSP_VALUES = {"both", "upstream", "app"}


def quoteattr(value):
    """Always double-quoted, like the filed file (saxutils.quoteattr switches to single quotes)."""
    return '"' + escape(value, {'"': "&quot;"}) + '"'


def _text(value, kind):
    """The XML attribute/text form of one scalar value of bundle type `kind`."""
    if kind in ("bool", "bool[]"):
        if not isinstance(value, bool):
            raise ValueError(f"expected a boolean, got {value!r}")
        return "true" if value else "false"
    if kind in ("int", "long", "int[]", "long[]"):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"expected an integer, got {value!r}")
        return str(value)
    if not isinstance(value, str):
        raise ValueError(f"expected a string, got {value!r}")
    return value


def _lines(entry):
    key, kind = entry["key"], entry["type"]
    value = entry["upstreamValue"] if entry.get("upstreamValue") is not None else entry["value"]
    name = quoteattr(key)
    if kind == "string":
        return [f"{INDENT}<string name={name}>{escape(_text(value, kind))}</string>"]
    if kind in SCALARS:
        return [f"{INDENT}<{SCALARS[kind]} name={name} value={quoteattr(_text(value, kind))}/>"]
    if kind in ARRAYS:
        if not isinstance(value, list):
            raise ValueError(f"{key}: type {kind} needs a list, got {value!r}")
        tag = ARRAYS[kind]
        out = [f'{INDENT}<{tag} name={name} num="{len(value)}">']
        out += [f"{INDENT * 2}<item value={quoteattr(_text(v, kind))}/>" for v in value]
        out.append(f"{INDENT}</{tag}>")
        return out
    raise ValueError(f"{key}: unknown type {kind!r}")


def generate(bundle):
    """The whole submission file for `bundle` (a parsed carrier-bundle.json), as text."""
    lines = []
    for entry in bundle["carrierConfig"]:
        aosp = entry.get("aosp")
        if aosp not in AOSP_VALUES:
            raise ValueError(f"{entry.get('key')}: aosp {aosp!r} is not one of {sorted(AOSP_VALUES)}")
        if aosp == "app":
            continue
        try:
            lines += _lines(entry)
        except ValueError as e:
            raise ValueError(f"{entry.get('key')}: {e}") from None
    return HEADER + "<carrier_config>\n" + "".join(l + "\n" for l in lines) + "</carrier_config>\n"


def _entries(xml_text):
    """{name: (tag, value)} for a carrier_config document; arrays become a tuple of item values."""
    root = ET.fromstring(xml_text.encode("utf-8"))
    if root.tag != "carrier_config":
        raise ValueError(f"root element is <{root.tag}>, not <carrier_config>")
    out = {}
    for el in root:
        name = el.get("name")
        if el.tag.endswith("-array"):
            value = tuple(item.get("value") for item in el.findall("item"))
            if el.get("num") is not None and int(el.get("num")) != len(value):
                value = ("num mismatch",) + value
        elif el.tag == "string":
            value = el.text or ""
        else:
            value = el.get("value")
        if name in out:
            raise ValueError(f"{name} appears twice")
        out[name] = (el.tag, value)
    return out


def compare(generated, golden):
    """Differences between two carrier_config documents, ignoring order. Empty means a match."""
    a, b = _entries(generated), _entries(golden)
    problems = []
    for name in sorted(set(a) | set(b)):
        if name not in b:
            problems.append(f"{name}: generated but not in the filed copy")
        elif name not in a:
            problems.append(f"{name}: in the filed copy but not generated")
        elif a[name] != b[name]:
            problems.append(f"{name}: generated {a[name][0]} {a[name][1]!r}, filed {b[name][0]} {b[name][1]!r}")
    return problems


def main(argv=None):
    p = argparse.ArgumentParser(description="Generate the AOSP CarrierConfig file from a carrier bundle.")
    p.add_argument("bundle")
    p.add_argument("-o", "--out")
    p.add_argument("--compare", metavar="FILED_XML")
    args = p.parse_args(argv)
    with open(args.bundle, encoding="utf-8") as f:
        bundle = json.load(f)
    try:
        xml_text = generate(bundle)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(xml_text)
    elif not args.compare:
        sys.stdout.write(xml_text)
    if args.compare:
        with open(args.compare, encoding="utf-8") as f:
            filed = f.read()
        problems = compare(xml_text, filed)
        for line in problems:
            print(line)
        if problems:
            return 1
        same_order = list(_entries(xml_text)) == list(_entries(filed))
        print("match: every key, type and value agrees" + ("" if same_order else " (key order differs)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

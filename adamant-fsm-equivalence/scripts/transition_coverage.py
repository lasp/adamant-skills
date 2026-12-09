#!/usr/bin/env python3
"""
transition_coverage.py - Which transitions of a specification machine a test run exercised.

Usage:
    python3 transition_coverage.py --spec <spec.py> --records <records.jsonl> [--json out.json]

Records are JSON lines with at least "state" and "input" (integers in the specification's
encoding). Optional "next" and "output" are checked against the specification and every
disagreement is reported. A unit test emits such lines with one Put_Line per step; a ground
tool exports them from telemetry. The records file may be a raw test log: a line that does
not start with "{" is skipped and counted. Coverage is counted over the specification's
reachable (state, input) transitions. A record whose pair the specification cannot reach is
listed as outside it and never counts as covered. The specification may give INPUTS, the
number of input codes when fewer than 2**N_IN, and INPUT_NAMES, one name per input code or
one per input bit (bit 0 first).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


def load(path: str):
    p = Path(path)
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def input_count(spec) -> int:
    return int(getattr(spec, "INPUTS", 1 << spec.N_IN))


def input_name(spec, x: int) -> str:
    names = getattr(spec, "INPUT_NAMES", None)
    if names and len(names) == input_count(spec) and 0 <= x < len(names):
        return str(names[x])
    if names and len(names) == spec.N_IN and 0 <= x < 1 << spec.N_IN:
        return ",".join(f"{n}={(x >> i) & 1}" for i, n in enumerate(names))
    return str(x)


def reachable_transitions(spec):
    seen, queue, trans = {spec.RESET}, [spec.RESET], set()
    while queue:
        s = queue.pop(0)
        for x in range(input_count(spec)):
            trans.add((s, x))
            t = spec.next_state(s, x)
            if t not in seen:
                seen.add(t)
                queue.append(t)
    return seen, trans


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--records", required=True)
    ap.add_argument("--json")
    a = ap.parse_args()
    spec = load(a.spec)
    states, trans = reachable_transitions(spec)
    st_names = getattr(spec, "STATE_NAMES", None)
    hit, disagreements, n, skipped = set(), [], 0, 0
    for number, line in enumerate(Path(a.records).read_text().splitlines(), 1):
        if not line.lstrip().startswith("{"):
            skipped += 1 if line.strip() else 0
            continue
        try:
            r = json.loads(line)
            key = (int(r["state"]), int(r["input"]))
        except (ValueError, KeyError, TypeError) as e:
            raise SystemExit(f"{a.records}:{number}: not a record with integer state and input ({e})")
        n += 1
        hit.add(key)
        if key not in trans:
            continue
        if "next" in r and int(r["next"]) != spec.next_state(*key):
            disagreements.append({"record": n, "field": "next", "got": r["next"], "spec": spec.next_state(*key)})
        if "output" in r and int(r["output"]) != spec.output(*key):
            disagreements.append({"record": n, "field": "output", "got": r["output"], "spec": spec.output(*key)})
    missed, outside = sorted(trans - hit), sorted(hit - trans)

    def name(s, x):
        sn = st_names[s] if st_names and 0 <= s < len(st_names) else str(s)
        return f"({sn}, {input_name(spec, x)})"
    print(f"{n} records; {len(hit & trans)} of {len(trans)} reachable transitions exercised over {len(states)} reachable states; "
          f"{len(disagreements)} disagreements with the specification; {len(outside)} recorded pairs outside it"
          + (f"; {skipped} other lines skipped" if skipped else ""))
    for s, x in missed:
        print("  never exercised:", name(s, x))
    for s, x in outside:
        print("  outside the specification:", name(s, x))
    for d in disagreements[:20]:
        print("  disagreement:", d)
    if a.json:
        Path(a.json).write_text(json.dumps({"records": n, "reachable_states": len(states), "reachable_transitions": len(trans),
                                            "exercised": len(hit & trans), "missed": missed, "outside": outside,
                                            "disagreements": disagreements, "skipped_lines": skipped}, indent=1))
    return 0 if not missed and not outside and not disagreements else 1


if __name__ == "__main__":
    sys.exit(main())

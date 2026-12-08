#!/usr/bin/env python3
"""
linear_check.py - Is a bit function a GF(2)-linear map (CRC step, randomizer, parity,
scrambler), and is it the one its specification gives? Two linear maps that agree on zero
and on the n basis vectors agree on all 2**n inputs.

Usage:
    python3 linear_check.py --function <module.py>:<name> --n-in N --n-out M [--reference <module.py>:<name>]
    python3 linear_check.py --exec "<driver command>" --n-in N --n-out M [--reference <module.py>:<name>]
    Both forms take [--samples 2000] [--json out.json].

The function takes one integer of N bits and returns one integer of M bits. A driver answers
"eval <x>" lines on stdin with the decimal result on stdout, one per line, so an Ada
implementation built on the host can be checked as it is. The check computes the image of
every basis vector, then compares the function with the linear map those images define on
every basis pair and on random inputs. The samples are evidence of linearity, not a proof:
a defect that only some inputs reach (one wrong table entry) is found when a sample reaches
it, so raise --samples for a rarely reached one. With --reference, a Python function
written from the specification, zero, every basis vector and every sample are also compared
with it. Without it the verdict says only that the function is linear, and a different
polynomial passes. The report gives the XOR count of the naive parallel form and of a greedy
shared-pair form.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
import shlex
import subprocess
import sys
from pathlib import Path


def load_function(ref: str):
    path, name = ref.split(":")
    p = Path(path)
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, name)


class ExecFunction:
    def __init__(self, cmd: list[str]):
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def __call__(self, x: int) -> int:
        self.p.stdin.write(f"eval {x}\n")
        self.p.stdin.flush()
        out = self.p.stdout.readline()
        if not out:
            raise SystemExit("driver closed its output")
        return int(out.strip().split()[0], 0)

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=5)
        except Exception:
            self.p.kill()


def matrix(f, n_in: int, n_out: int) -> list[int]:
    """rows[k] = mask of input bits that feed output bit k, from the basis images."""
    rows = [0] * n_out
    zero = f(0)
    for i in range(n_in):
        img = f(1 << i) ^ zero
        for k in range(n_out):
            if (img >> k) & 1:
                rows[k] |= 1 << i
    return rows


def shared_xor_count(rows: list[int]) -> int:
    """Greedy pair sharing: repeatedly factor the input pair used by the most rows."""
    work = [r for r in rows if r]
    count = sum(bin(r).count("1") - 1 for r in work)
    next_bit = max((r.bit_length() for r in work), default=0)
    while True:
        best, best_pair = 1, None
        bits = sorted({b for r in work for b in range(r.bit_length()) if (r >> b) & 1})
        for i, a in enumerate(bits):
            for b in bits[i + 1:]:
                c = sum(1 for r in work if (r >> a) & 1 and (r >> b) & 1)
                if c > best:
                    best, best_pair = c, (a, b)
        if best_pair is None:
            return count
        a, b = best_pair
        count -= best - 1
        new = 1 << next_bit
        next_bit += 1
        work = [(r & ~((1 << a) | (1 << b))) | new if (r >> a) & 1 and (r >> b) & 1 else r for r in work]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--function")
    ap.add_argument("--exec", help="driver command line, quoted as one argument")
    ap.add_argument("--reference", help="<module.py>:<name> of the specification function to compare with")
    ap.add_argument("--n-in", type=int, required=True)
    ap.add_argument("--n-out", type=int, required=True)
    ap.add_argument("--samples", type=int, default=2000)
    ap.add_argument("--json")
    a = ap.parse_args()
    if bool(a.function) == bool(a.exec):
        ap.error("give exactly one of --function or --exec")
    raw = load_function(a.function) if a.function else ExecFunction(shlex.split(a.exec))
    mask = (1 << a.n_out) - 1
    f = lambda v: raw(v) & mask  # noqa: E731
    ref = load_function(a.reference) if a.reference else None
    differs = None
    try:
        zero = f(0)
        rows = matrix(f, a.n_in, a.n_out)
        for v in ([0] + [1 << i for i in range(a.n_in)]) if ref else []:
            if differs is None and f(v) != ref(v) & mask:
                differs = (v, f(v), ref(v) & mask)

        def linear_image(v: int) -> int:
            out = 0
            for k, r in enumerate(rows):
                if bin(r & v).count("1") & 1:
                    out |= 1 << k
            return out ^ zero
        failure = None
        for i in range(a.n_in):
            for j in range(i + 1, a.n_in):
                v = (1 << i) | (1 << j)
                if f(v) != linear_image(v):
                    failure = v
                    break
            if failure is not None:
                break
        rng = random.Random(1)
        for _ in range(a.samples):
            if failure is not None:
                break
            v = rng.getrandbits(a.n_in)
            got = f(v)
            if got != linear_image(v):
                failure = v
            if ref and differs is None and got != ref(v) & mask:
                differs = (v, got, ref(v) & mask)
    finally:
        if isinstance(raw, ExecFunction):
            raw.close()
    naive = sum(max(0, bin(r).count("1") - 1) for r in rows)
    res = {"function": a.function or a.exec, "n_in": a.n_in, "n_out": a.n_out, "affine_constant": zero,
           "linear": failure is None, "first_failure_input": failure, "rows": rows, "naive_xors": naive, "shared_xors": shared_xor_count(rows),
           "reference": a.reference, "first_input_differing_from_reference": differs[0] if differs else None}
    print(("LINEAR" if res["linear"] else f"NOT LINEAR (first failing input {failure:#x})")
          + f" over {a.n_in} -> {a.n_out} bits; affine constant {zero:#x}; XORs naive {naive}, shared {res['shared_xors']}")
    if ref and differs is None:
        print(f"EQUAL TO REFERENCE on zero, {a.n_in} basis vectors and the samples taken")
    elif ref:
        print(f"DIFFERS FROM REFERENCE (first differing input {differs[0]:#x}: got {differs[1]:#x}, reference {differs[2]:#x})")
    else:
        print("no --reference given: linear, but not compared with any specification")
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))
    return 0 if res["linear"] and differs is None else 1


if __name__ == "__main__":
    sys.exit(main())

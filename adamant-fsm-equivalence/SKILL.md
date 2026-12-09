---
name: adamant-fsm-equivalence
description: Check that an Adamant component's state machine, or the SPARK logic package extracted from it, implements its specification machine exactly. The check is product-state reachability against a Python specification, through a small natively built Ada driver. Also lists transitions a unit test or regression run never exercised, from recorded (state, input) lines, and checks CRC, randomizer and parity code as GF(2)-linear maps against a reference function. Use when a state machine is extracted, refactored or generated, when a test suite's coverage of a machine is in question, or when a checksum implementation changes.
---

# FSM Equivalence

Unit tests establish behavior along the sequences they run. A specification machine and a
reachability check establish equivalence for every reachable state and input, and the first
counterexample is a sequence a test can replay. This skill has three standalone checks
(Python standard library only) and the pattern for making an Adamant machine checkable without
touching the component body.

## Quick Start

```bash
# the machine's logic package against its specification, through a driver built natively
mkdir -p obj && gnatmake -q -gnat2022 -I<logic_package_dir> -D obj driver.adb
python3 scripts/fsm_product_check.py --spec spec_<machine>.py --exec ./driver

# which transitions a test run exercised, from JSON lines in the test's output
python3 scripts/transition_coverage.py --spec spec_<machine>.py --records <test_output_log>

# is this CRC or randomizer linear, and equal to the reference written from the document
python3 scripts/linear_check.py --n-in 24 --n-out 16 --exec ./driver --reference spec_<function>.py:step
```

## The specification contract

A specification module is written from the requirement or ICD, never from code:

```python
N_IN = 4                   # input bits per step (event code)
N_OUT = 3                  # output bits per step (next state code, or an output)
STATES = 6                 # states 0 .. STATES-1
RESET = 0
def next_state(s, x): ...  # int, int -> int
def output(s, x): ...      # int, int -> int
INPUTS = 11                # optional: input codes 0 .. INPUTS-1, when fewer than 2**N_IN
STATE_NAMES = [...]        # optional, one name per state, for reports
INPUT_NAMES = [...]        # optional, one name per input code
```

Give `INPUTS` whenever the event enumeration is not a power of two long. Without it the
checks try every code of `N_IN` bits, and a driver that converts with `'Val` stops on a
code that has no event.

The implementation is reached through a driver (`references/driver-main.md`): an Ada main
that answers `reset` and `step <x>` lines with the machine's output and a state token, built
on the host against the logic package the component calls. A Python transcription of the
machine (`reset()`, `step(state, x)`) serves this role during design review.

## Procedure

1. Make the machine callable as pure functions: `Next_State (State, Event)` and an output
   function, with the component body reduced to calling them. In Adamant these live beside
   the component in a logic package (`adamant-spark-logic-packages` gives its placement and
   marking). If the machine is still inline in the component body, extract it first.
   Extraction is what makes it testable at all.
2. Write the specification module from the document. Encode states and events as integers
   in Ada enumeration order when they agree. Keep any other mapping inside the driver, so
   the specification stays readable against the document.
3. Write the driver from its template, build it with the native compiler (`gnatmake`,
   the one that builds the Linux unit tests), and run `fsm_product_check.py --exec`. Zero
   mismatches over the reachable pairs is equivalence; report the pair count with the
   verdict.
4. When a counterexample appears, replay it as a unit test through the tester component
   before changing anything: the driver is a second implementation and can be wrong.
5. Have the unit test print one JSON line per step (`{"state": s, "input": x, "next": n}`,
   integers from `'Pos` in the specification's encoding), or export the same lines from a
   regression run's telemetry, and run `transition_coverage.py` on that output. Other log
   lines are skipped. A transition the specification reaches that no record touched
   has not been tested, whatever passed.
6. For CRC, randomizer, parity or scrambler code, write the function in Python from the
   document, build the `eval <x>` driver, and run `linear_check.py --reference`. Two linear
   maps that agree on zero and on every basis vector agree on every input.
7. Record the check, with the specification's source and version, in the change's review
   notes. Each script's JSON output is the artifact.

## Reading the results

- Zero mismatches with few visited pairs means a small machine, not a weak check: the pair
  count is the whole reachable product.
- Bounded tests (every sequence of length L from reset) can pass while the product check
  fails. The divergence sits behind a state code that matches for L steps. Never report a
  passing suite as equivalence.
- Coverage counts the specification's transitions. A record in a state the specification
  never reaches is listed as outside it and fails the run, which is its own finding.
- `LINEAR` with no reference says only that the function is some linear map. A wrong
  polynomial is linear too. Equality needs `--reference`.
- Linear maps with n input and m output bits need at most n*m XORs. The shared-pair count
  is the size of the parallel hardware form if the function ever moves to fabric.

## Checklist

- [ ] Machine reachable as pure functions in a logic package; component body only calls them.
- [ ] Specification written from the document, with source and version named.
- [ ] Driver built on the host; `reset` and `step` answers checked by hand for two inputs.
- [ ] Product check run; counterexample replayed as a unit test before any fix.
- [ ] Coverage report lists unexercised (state, input) pairs by name.
- [ ] Linear check run with `--reference` for any checksum or scrambler change.

## Common Errors

- Writing the specification by reading the Ada: the check then proves code equal to
  itself.
- Encoding mismatch between the specification's integers and the Ada enumerations: fix it in
  the driver, never by reordering the enumeration (its encoding is part of the telemetry).
- Printing `'Image` with its leading space in the driver: the token then differs from the
  same state printed elsewhere. Trim it.
- Printing a record's `'Image` as the state token: under `-gnat2022` it spans several
  lines and the checker reads one. Join its fields' images with a separator.
- Event enumerations that are not a power of two long, with no `INPUTS` in the
  specification: the driver raises `Constraint_Error` on the first code past the last event.
- Building with `-D obj` before `obj` exists: `gnatmake` stops with "cannot find object
  directory".
- State that includes a timer or a wide counter: the product explodes; bound it in the driver
  at the specification's granularity and say so in the report.
- Treating "all tests pass" as equivalence: it is coverage of the sequences those tests ran.
- Checking a CRC by a few known vectors: a table with one wrong entry passes most of
  them. Compare with the reference on the basis vectors and keep the random samples, which
  are what reach a single table entry.

## References

- `references/driver-main.md`: protocol, the two Ada templates, build and run commands.
- `references/method-notes.md`: reachability, bounded-trace blind spot, coverage over the
  specification, linear maps by basis vectors and samples.
- `scripts/`: the three checks; each prints `--help`.

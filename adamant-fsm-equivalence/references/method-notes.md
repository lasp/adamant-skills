# Method notes

## Product-state reachability

Pair the specification's reset state with the implementation's reset state and explore every
input from every reachable pair, breadth first, comparing outputs at each step. When the
queue empties with zero mismatches, both machines agree on every reachable behavior. The
visited pair count is the size of that argument, and the first disagreeing input sequence is
a test a person can replay. For the machines in a component (tens of states, one to four
input bits) this runs in seconds even through a driver process.

The check is complete for a finite machine, but only over what the driver exposes. Timers
or wide counters in a machine's state make the product explode. The driver abstracts them
to the specification's granularity (a bounded countdown, a saturated count), and the script
stops at a pair limit and says so.

## Why passing tests are not equivalence

A search that scored a divide-by-ten machine on every 12-step input sequence from reset
produced machines with zero trace mismatches and 15 reachable disagreements: a state code
that matched the specification for twelve steps and diverged afterwards. Every test suite
is a set of bounded traces and establishes behavior along those traces only. Equivalence
comes from the reachability check. The coverage script shows which transitions those traces touched. Report each as what it is.

## Coverage over the specification

Replaying records of (state, input) over the specification counts exercised transitions
among reachable ones. It measures tests, not the implementation. An implementation's extra
states are never reached by specification transitions, so a record in one is listed as
outside the specification. A transition the specification
reaches that no record touched has not been tested. Records that also include `next` and
`output` are checked against the specification. This catches a test expectation written
from code instead of from the document.

A unit test emits records with one `Put_Line` per step; keep the JSON one line per record
and integers in the specification's encoding. The script reads the test's whole output and
skips every line that does not start with `{`. Coverage of a whole regression campaign uses
the same file format from a telemetry export.

## Linear maps

CRC steps, additive scramblers and randomizers, parity and Gray-code functions are linear
over GF(2): `f(a xor b) = f(a) xor f(b)`. Such a function is determined by its images of the
basis vectors, so two linear maps that agree on zero and on the n basis vectors agree on all
2^n inputs. With `--reference` the script makes that comparison against a function written
from the document.

Linearity of the implementation is the premise, and the script tests it. It compares the
function with the map its basis images define, on every basis pair and on random inputs,
and names the first failure. That test is evidence, not proof.

A table-driven CRC with one corrupted entry passes most test vectors. Basis vectors and
pairs reach only table indexes with one or two bits set, so a random sample is what finds
any other entry. Each sample of a byte step reaches a given entry with probability 1/256,
and the default 2000 samples miss it about once in 2500 runs. Raise `--samples` for a
defect that fewer inputs reach.

Rows of the basis images also give a
parallel hardware form, one XOR tree per output bit with shared pairs factored (a CRC-16 byte step is 56 XORs
naive and 24 shared at depth 3).

## Reporting

State the specification's source and version, and how the driver abstracts implementation state. Give the verdict with the pair count or the counterexample. Give
coverage as exercised against reachable transitions, with unexercised ones named. For
linear checks, name the reference function, and give the verdict against it, the sample
count, the affine constant and the XOR counts.

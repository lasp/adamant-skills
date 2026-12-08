# Method notes: measuring an implementation on the target

## The two size numbers

Object sizes come from `gprbuild -c` of the unit at the profile's flags followed by
`size -A`: text is code, rodata is constants. A package that keeps its specification as a constant array
(a decision table, a validity matrix) has that array in rodata whether or not any code
reads it at run time. The framework links with `-ffunction-sections -fdata-sections` and
`-Wl,--gc-sections`, so an unreferenced constant leaves the image. The image delta is
therefore the number to decide by, and it is taken as the difference between two links:

- `main.adb`: declares each input as a `Volatile` variable initialized to a literal, calls
  the unit, and stores the result in a `Volatile` sink.
- `baseline_main.adb`: the same declarations, a constant stored in the sink, and one compare
  of an input so the compiler keeps the declarations.

The difference (text and rodata, `.text*`, `.rodata*`, `.srodata*`) is what the unit costs
in an image. Deltas compare across variants of one unit because the baseline is shared; a
small negative rodata delta means the baseline's constants outweighed the unit's and is
not a saving. The mains need `use all type <Enum>.E;` for every enumeration they compare.

A pair for a function of two enumerations declared in the unit's own package:

```ada
with <Unit>; use <Unit>;

procedure Main is
   Mode : Mode_Type := Standby with Volatile;
   Request : Request_Type := Go with Volatile;
   Sink : Boolean := False with Volatile;
begin
   Sink := Allowed (Mode, Request);
end Main;
```

```ada
with <Unit>; use <Unit>;

procedure Baseline_Main is
   Mode : Mode_Type := Standby with Volatile;
   Request : Request_Type := Go with Volatile;
   Sink : Boolean := False with Volatile;
begin
   Sink := True;
   if Mode = Idle then
      Sink := False;
   end if;
end Baseline_Main;
```

## Profiles

The two profiles are the framework's bareboard project files, each on top of
`a_bareboard_base.gpr` (`-ffunction-sections -fdata-sections`,
`-fno-delete-null-pointer-checks`, the Ravenscar and sequential-elaboration configuration
pragmas): `production` is `a_bareboard_production.gpr` (`-gnato -gnata -O2 -gnatn`) and
`safe` is `a_bareboard_safe.gpr` (`-O0 -gnatp`). Every compile goes through `gprbuild` with
the runtime named in the project file, so the runtime's required switches (ISA, ABI, linker
script) apply and the script sets none.

A project's own target often adds to these: validity checks (`-gnatVdcf`), a workaround
switch. Read them from the target `.gpr` and pass them in `METRICS_TARGET_FLAGS`. They go
after the profile's switches, so an optimization level given there replaces the profile's
`-O2`. The optimizer changes the picture, not only the size: a `mod 10` is `li; remu; seqz`
at `-Os` and a multiply-shift sequence at `-O2`.

Contracts without an `Assertion_Policy (... => Ignore)` block execute under `-gnata`. In one
measurement a postcondition over a 16-entry table took a unit from 160 to 388 image bytes,
and the same unit with the policy block measured 160. A unit with proof-only contracts
must have the block, and the report must say which posture it measured.

## Static instruction count

The script counts the instruction lines of the cross `objdump -d` of the object, which is
right for fixed and for compressed encodings. For a straight-line body (a bit-mask lookup,
a gate network) the count is close to the executed path; for a case ladder it is an upper
bound on any path. Cycles per call are a Renode measurement and are reported as "not
measured" when they were not.

## Relative costs of implementation forms, measured once

Eight decision tables of 6 to 256 rows over enumerations, a 32-bit RISC-V soft-core target,
`production` profile (`-O2`), image deltas:

- Constant-array lookup is the smallest code when the table already exists as data
  (32 bytes of code plus the table, for 256 rows).
- Bit-packed bodies were the smallest form in the image for every table measured, or tied
  for it. That includes the 256-row table, 248 bytes against 280 for its byte-table lookup,
  because masks replace the table. Such a body has one 32-bit mask constant per output bit,
  indexed by the concatenated input code and read with a shift and an `and`.
- Hand-written case ladders and compare chains measured 0 to 128 bytes above the packed
  body.
- Gate-network bodies cost 1.0 to 3.0 times the packed body.
- Case-split (staged) bodies, one arm per value of one input, never beat the whole packed
  body. Each table's best split was 40 to 360 bytes larger, because dispatch and result
  assembly cost more than the smaller arms save.
- Hand-written bodies proved as they were under a table specification (a constant table,
  a postcondition that reads it, the policy block). Their image text did not change and
  rodata moved by 4 bytes at most, so a proof can be adopted on existing code before any
  body change.

With `-gnatVdcf` added, those forms measured 0 to 164 bytes larger and the packed body was
the smallest for every table. At `-Os` with the same validity checks it was also the
smallest for every table, with hand-written bodies 16 to 80 bytes above it.

Use these as expectations to check a measurement against, not as substitutes for it.

## Reporting

One table per profile: unit, variant, object text, object rodata, image text delta, image
rodata delta, image sum, static instructions, proof totals with the unproved count. Name
the compiler version and runtime the script printed. State the decision against the
project's merge rule. Where that rule ranks binary size first, the order is image bytes,
proof status, then instruction count. A speed claim without a cycle measurement does not
justify a larger image.

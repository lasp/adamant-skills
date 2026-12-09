# The driver main

`fsm_product_check.py --exec` and `linear_check.py --exec` talk to any program over stdin and
stdout, one command per line. For an Adamant unit the natural driver is a small Ada main
built with the native compiler against the logic package that has the machine's pure
functions. `adamant-spark-logic-packages` says where that package lives and how it is
marked. This check asks one more thing of it: `Next_State (State, Event)` and an output
function, or one `Step` procedure. The component body stays untouched, because the driver
calls the same package the component calls.

## Protocol

```
reset          -> <state_token>
step <x>       -> <y> <state_token>
eval <x>       -> <y>                (linear_check only)
```

`<x>` and `<y>` are decimal integers. `<x>` is an input code of the specification:
`0 .. INPUTS-1` when it gives `INPUTS`, else every code of `N_IN` bits. The token is one
string without spaces that identifies the implementation's whole state. An enumeration
image is one. For a record state, build the token from its fields
(`Trim (S.Mode'Image) & "/" & Trim (S.Count'Image)`): under `-gnat2022` the `'Image` of a
record spans several lines, and an answer is one line. The checker replays traces from
reset, so the driver keeps its state in a variable and never needs to set it directly.

## Template for a state machine

```ada
with Ada.Text_IO; use Ada.Text_IO;
with <Logic_Package>; use <Logic_Package>;

procedure Driver is
   State : State_Type := Reset_State;

   function Trim (S : in String) return String is
      (S (S'First + (if S (S'First) = ' ' then 1 else 0) .. S'Last));

   function To_Event (X : in Natural) return Event_Type is (Event_Type'Val (X));

   function Output_Code (S : in State_Type; E : in Event_Type) return Natural is
      (if Output (S, E) then 1 else 0);
begin
   loop
      declare
         Line : constant String := Get_Line;
      begin
         if Line = "reset" then
            State := Reset_State;
            Put_Line (Trim (State'Image));
         elsif Line'Length > 5 and then Line (Line'First .. Line'First + 4) = "step " then
            declare
               E : constant Event_Type := To_Event (Natural'Value (Line (Line'First + 5 .. Line'Last)));
               Y : constant Natural := Output_Code (State, E);
            begin
               State := Next_State (State, E);
               Put_Line (Trim (Y'Image) & " " & Trim (State'Image));
            end;
         end if;
      end;
   end loop;
exception
   when End_Error => null;
end Driver;
```

`To_Event` and `Output_Code` are the two places to adapt. `Event_Type'Val (X)` is right when
the specification numbers events in enumeration order, and a small `case` serves otherwise.
`'Val` raises `Constraint_Error` for a code past the last event, so give `INPUTS` in the
specification when the event count is not a power of two. `Output_Code` packs the package's
outputs into one integer in the specification's bit order. `Reset_State` stands for the
machine's initial state. Keep the conversions in the driver, not in the package.

## Template for a linear function

```ada
with Ada.Text_IO; use Ada.Text_IO;
with Interfaces; use Interfaces;
with <Package>;

procedure Driver is
   function Trim (S : in String) return String is
      (S (S'First + (if S (S'First) = ' ' then 1 else 0) .. S'Last));

   function Eval (X : in Unsigned_32) return Unsigned_32 is
      (Unsigned_32 (<Package>.Step (Unsigned_16 (Shift_Right (X, 8)), Unsigned_8 (X and 16#FF#))));
begin
   loop
      declare
         Line : constant String := Get_Line;
      begin
         if Line'Length > 5 and then Line (Line'First .. Line'First + 4) = "eval " then
            Put_Line (Trim (Eval (Unsigned_32'Value (Line (Line'First + 5 .. Line'Last)))'Image));
         end if;
      end;
   end loop;
exception
   when End_Error => null;
end Driver;
```

`Eval` unpacks `<x>` into the function's arguments and packs the result. The example is a
CRC-16 byte step: 16 bits of register above 8 bits of data, so `--n-in 24 --n-out 16`. Write
the reference function in Python with the same packing.

## Build and run

```bash
mkdir -p obj && gnatmake -q -gnat2022 -I<logic_package_dir> -D obj driver.adb
python3 scripts/fsm_product_check.py --spec spec_<machine>.py --exec ./driver
python3 scripts/linear_check.py --n-in 24 --n-out 16 --exec ./driver --reference spec_<function>.py:step
```

`gnatmake` stops when the `-D` directory is missing, hence the `mkdir`. The native compiler
is the one that builds the project's Linux unit tests. A cross compiler is not needed: the
check is about the logic, and the same package compiles for the target. If the package
depends on generated enumeration specs, put their directory on the `-I` path. The generated
`*_enums.ads` files are plain Ada.

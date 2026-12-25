# EdgeCommit ASIC design course

Start with a controller that asks a sensor for a frame and stops halfway. **When should the sensor forget that frame?** You will predict what happens on the wire, edit a program, follow the circuit implementing the rule, check its behavior and inspect the physical chip. You need a computer, GitHub access for hosted runs and disk space for tools. You can do every required exercise without an FPGA or board.

[Open the measured reference results and layout](results.md) after making your predictions.

## Work in this order

Open one lab at a time. Keep the same checkout and shell variables. Read each command before running it. Stop if a prerequisite fails. Save your artifacts in a folder outside the clone or under ignored `build/`. Use a separate branch for experiments.

| Lab | What you do | Evidence to keep before moving on |
|---|---|---|
| [1 · Editor to waveform](lab-rtl.md) | Install tools, open VS Code, trace the firmware and Hardcaml, regenerate Verilog, use cocotb, Icarus and GTKWave | Source revision, empty regeneration diff, six green test groups, two interrupted reads |
| [2 · Logic and testability](lab-logic.md) | Run formal checks, synthesize logic, inspect a netlist, check equivalence and identify gaps in manufacturing tests | Proof scope, netlists, cell statistics and test limitations |
| [3 · From floorplan to GDSII](lab-physical.md) | Build with Tiny Tapeout, read timing and power reports, inspect placement, clocks, wires, SRAM power and layout checks | Run URL, worst paths, power assumptions, area, LVS, precheck and layout |
| [4 · Post-route simulation](lab-gates.md) | Simulate the same public pins on the routed gate netlist and compare captures | Matching gate and RTL test results, decoded waveforms and file hashes |
| [5 · Acceptance review](lab-review.md) | Audit the delivery bundle against the exact build | Passing run, matching files, answered technical questions and a list of personal decisions |

**Start by reproducing the reference before editing it.** For each exercise record your prediction, command, input version, output path, observation and next decision. If you cannot explain a difference between the prediction and the observation, keep the logs and investigate before changing another variable.

## Know which question each tool answers

| Question | First useful evidence | What remains uncertain |
|---|---|---|
| Does a retry return the right data? | Behavioral reference and pin-level RTL simulation | Untried inputs, clock drift, silicon |
| Can a queue advance early? | A formal property with explicit legal configuration and initialization | Behavior outside the property and assumptions |
| Does synthesis preserve logic? | Logical equivalence checking (LEC) for the compared modules | Other synthesis and place-and-route transformations |
| Can I detect manufacturing defects? | A design-for-test (DFT) plan and fault simulation | Functional coverage alone gives no scan fault coverage |
| How big is it? | Mapped cells and macro area, then DEF floorplan and final GDS | The tile envelope includes routing and unused space |
| Will it run at 60 MHz? | Static timing analysis (STA) on extracted interconnect at the required corners | Asynchronous device and board margins |
| What power does it need? | Cell library power, voltage, clock rate, assumed or measured switching activity | Workload, thermal behavior and measured silicon |
| Is the layout acceptable? | Routing checks, layout versus schematic (LVS), design rule checks (DRC) and hosted precheck | Checks that were disabled, abstracted or outside the process deck |

The clock in an RTL simulation is an input. Changing its period can change a protocol waveform without proving the gates can keep up. The project uses **Tiny Tapeout's LibreLane flow for IHP CMOS5L**. Keep its tile template, metal limits, SRAM views and supply connections together. Other OpenLane tutorials can teach concepts but their project commands and PDK settings differ.

## A first experiment after the baseline

1. Create a branch. Open `examples/uart_tx.asm`. Change only `TX 0x96` to `TX 0xA5`. Predict start, eight data bits LSB-first, and stop. Assemble it using Lab 1.
2. Run the protocols test. Expect a failure at the first differing data bit because the scoreboard still expects 0x96. Save the failing waveform. Check `git diff` and verify no RTL was edited.
3. On your lab branch, change the corresponding UART TX expectation in `test/pio_cases.py` to your independently predicted value and rerun just the protocols test. Check the period is still 521 clocks. Other software tests still describe the reference firmware.
4. Return both files to their original values in the editor, check `git diff`, and rerun the normal tests. A different UART payload used the same die. For your first physical change use the single-density experiment at the end of Lab 3.

If you want to write the design yourself from scratch, use an empty practice folder. Recreate the interface in `formal/retire.v` in your own Hardcaml module first, then implement the counter and deselect rule using the invariants in `formal/properties.sv`. Add the SPI decoder, one instruction at a time from the ISA, the loader, then the SRAM arbiter. Compare at each boundary. Use a new project name for experimental builds so you never confuse their results with the reference submission.

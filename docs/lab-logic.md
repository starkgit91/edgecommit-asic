# Lab 2 · Logic and testability

[Course index](start.md) · [Previous lab](lab-rtl.md) · [Next lab](lab-physical.md)

Use the checkout and shell from Lab 1. All commands start in the repository root. This lab needs Yosys with ABC, Python 3 and a POSIX shell. It uses the generated Verilog already in the repository. Keep the source revision with your results.

## Install Yosys and ABC

Use a recent [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build/releases) because older Yosys packages may lack the formal commands. These commands are for x86-64 Linux or Ubuntu in WSL2. Check `uname -m`. For another architecture choose the matching package on the release page.

```bash
sudo apt install curl
mkdir -p "$HOME/tools/edgecommit"
curl -fL --retry 3 https://github.com/YosysHQ/oss-cad-suite-build/releases/download/2026-12-24/oss-cad-suite-linux-x64-20261224.tgz -o "$HOME/tools/edgecommit/suite.tgz"
tar xzf "$HOME/tools/edgecommit/suite.tgz" -C "$HOME/tools/edgecommit"
export PATH="$PATH:$HOME/tools/edgecommit/oss-cad-suite/bin"
command -v yosys
yosys -V
```

Repeat the export in each shell. Appending the path leaves Icarus and your Python environment from Lab 1 first. If an older Yosys appears first, use `export PATH="$HOME/tools/edgecommit/oss-cad-suite/bin:$PATH"` only in a separate synthesis terminal. The reference run used Yosys 0.72+113. If the dated release is unavailable, record the version you use and check that all the commands succeed.

## 1. Prove one rule

In [the controller](../formal/retire.v), find the output `head`. Trace it back to its register. Predict whether a sample at the threshold can advance that register while the device remains selected. Compare your prediction to [the monitor](../formal/properties.sv), especially `consumed`, `last_head` and the assertion comparing the new head with the old one.

```sh
git rev-parse HEAD
yosys -V
mkdir -p build
make formal > build/formal.log 2>&1
grep -E 'Induction step proven|SAT proof finished|ERROR' build/formal.log
```

Check the exit status of `make formal` before relying on any success lines. Expect one successful induction and three successful SAT checks. A SAT solver looks for values that contradict the property. An induction proof establishes a starting case and then shows the rule continues to hold. An intermediate failure at a short induction length can be followed by a successful longer proof.

The first edge clears the controller. Depth and frame length are constant and bounded by 2 and 56. The sample, selection and match signals can vary every cycle. A qualifying deselect advances the queue. Reaching the threshold alone does not. The three separate [pad checks](../formal/pads.ys) ask whether any bidirectional driver can remain enabled during reset, project deselection or configuration. They allow arbitrary SRAM read data.

Simulation in Lab 1 answers what happened on particular traces. Formal checks cover all inputs allowed by the assumptions, only for the assertions actually written. For example, an incorrect SPI command decoder could still satisfy the queue assertions because the controller receives a match signal as an input.

Try `python3 scripts/check_mutation.py`. It makes a temporary copy with a one-sample-late commit rule. You should see the message that the proof rejected the change. This checks whether the harness catches a real off-by-one bug.

## 2. Synthesize and inspect a small netlist

```sh
sh scripts/lec/run.sh retire
out=scripts/lec/build
grep -A 23 '^=== retire ===' "$out/retire.log" | head -24
grep -n -E 'posedge|assign (head|empty|count|taken)' "$out/retire.v"
```

Open [retire.ys](../scripts/lec/retire.ys) beside `formal/retire.v` and the new `scripts/lec/build/retire.v`. Follow the commands in order.

1. `read_verilog` parses the hardware description. `synth -top retire` lowers clocked processes into flip-flops, simplifies logic and maps Boolean operations to generic gates.
2. `check -assert` stops on structural errors such as conflicting drivers. `stat` counts cells. In the reference run, Yosys 0.72+113 reported 118 cells including eight enabled and two other synchronous flip-flops. Find the ten stored bits in the source. There are six counter bits, two head bits, one previous selection and one commit pulse.
3. `write_verilog` writes the generic netlist. The writer represents many gates as assignments and flip-flops as clocked blocks. Follow one counter bit back through the logic that selects its next value. Cell counts can change with tool versions. They do not give area or maximum frequency.

## 3. Check that synthesis preserved behavior

Logical equivalence checking (LEC) compares two implementations. The small script clears Yosys's working design, reads the emitted file back as `gate` and independently reads the original RTL as `gold`. A **miter** connects both to the same inputs and raises `trigger` whenever any compared output differs. The proof requires `trigger` to stay low after one initial clear edge. Inputs are otherwise free. Both copies could still contain the same specification error. That is why step 1 matters.

Now run the full exercise. It repeats the small check first and rewrites only the generated lab outputs.

```sh
sh scripts/lec/run.sh
out=scripts/lec/build
grep -A 28 '^=== tt_um_edgecommit ===' "$out/chip.log" | head -29
grep -A 17 'RM_IHPSG13_1P_256x16_c2_bm_bist sram' "$out/chip.v"
```

The [chip script](../scripts/lec/chip.ys) keeps one IHP SRAM instance in the generic netlist. For comparison it exposes the memory connections on both sides. Both receive the same arbitrary 16-bit read data. The solver compares the signals driving the macro, including address, mask, enables and write data. It also compares external outputs.

For this larger design the check cuts matching flip-flop feedback paths. Imagine connecting the same arbitrary current bit to both copies, then comparing what each would store on the next clock. The script uses two SAT time steps to observe one transition. It skips the initial register outputs and checks the second step. Matching depends on the current emitter's register names. Inspect `names.ys` and `boundaries.json` if the generator changes.

The reference circuit has 3,504 generic cells including one SRAM and 994 flip-flops. There are 986 matching feedback bits. The eight registered `uo_out` bits are already visible at the interface. The RTL side retains 21 additional register bits discarded by synthesis. Those start unconstrained. Their values need not match anything, but they cannot change the compared results. Expect a successful induction message for the small module and a successful SAT message for the chip. A failure requires checking the first mismatched state or output and the name mapping before changing any assumptions.

This is a one-transition comparison under matched state. It excludes SRAM internals, independent power-up states, physical timing, and the mapped or routed netlists from later labs. [Lab 4](lab-gates.md) checks the routed netlist with simulation.

## 4. Audit design for test

Design for test (DFT) helps detect faults in a manufactured part. Inspect the SRAM instance printed above. `A_BIST_EN`, the test clock, controls, address, data and mask are tied low. The built-in self-test interface is inactive. The functional host loader can exercise memory, but a successful readback does not establish fault coverage. The reference flow adds no scan chain or automatic test pattern generation (ATPG).

* **Inspect functional coverage.** List the addresses in the loader test in [test.py](../test/test.py). Compare them with the 256 SRAM words. Separate that list from the command-key sweep and capture checks in [spi_cases.py](../test/spi_cases.py). Several keys can address the same packed word.
* **Plan a memory test.** On a disposable simulation or board image, stop execution and preserve any needed data. Write zeros to all 256 words. In increasing address order read zero and write ones. In decreasing order read ones and write zero, then read back zeros. Record failing addresses and bit masks. This destructive exercise is optional and does not characterize every memory fault.
* **Plan a scan exercise.** Use a separate practice design with a supported scan-cell library, placement and spare scan ports. Consult the [OpenROAD DFT guide](https://openroad.readthedocs.io/en/latest/main/src/dft/README.html) for the installed version. Examine `scan_replace`, `report_dft_plan` and `execute_dft_plan`. Compare eligible flip-flops against stitched ones, trace scan-in to scan-out, test shifting and capture, then repeat functional equivalence with scan disabled. Scan insertion can change timing and area.
* **Report the right denominator.** Scan coverage counts stitched over eligible registers. Fault coverage needs a named fault model, ATPG patterns and fault simulation. Report detected, untested, aborted and excluded faults separately. No measured stuck-at or transition fault coverage is available here.

## 5. Run a memory exercise using only pins

Save your previous FST and XML first. These commands use a fresh simulation and overwrite those two test files.

```bash
(cd test && PYTHONPATH="$PWD/../scripts" make COCOTB_TEST_MODULES=sram_lab)
grep memory_sweep test/results.xml
cp test/tb.fst build/sram-sweep.fst
gtkwave build/sram-sweep.fst
```

Read [the sweep](../scripts/sram_lab.py) beside [the host driver](../test/bus.py). The sweep follows the sequence in section 4 and uses ordinary host accesses with the engine stopped. Inspect the UI6 strobes, UI5–3 operation and UO readback bytes. Expect one passing group with 768 writes and 768 reads. A failed read reports the address, expected and actual words and their XOR mask. To check that a bad comparison fails, temporarily change the last expected value from 0 to 1 in the script, rerun, then restore the file and rerun. This exercises the tester, without injecting a physical fault. Rerun `make test` to restore the standard six-group results.

Save both netlists, proof logs, tool version and a sentence about each proof's limits. Continue to [Lab 3](lab-physical.md) to connect the logic to actual standard cells and wiring.

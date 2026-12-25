# Lab 1 · From an empty editor to an SPI waveform

Predict what the chip will do if an SPI read ends **one clock early**. Then use
the software model, generated circuit and waveform viewer to test your
prediction. Everything runs on a computer. No FPGA, sensor, PDK or physical
board is required.

By the end you should be able to read an instruction word, find its hardware
implementation, distinguish a launched bit from a sampled bit, and explain why
two nearly identical reads return different data on retry.

## 1. Choose your terminal and install VS Code

### Ubuntu 24.04 LTS desktop

Open Terminal with **Ctrl+Alt+T**. Install [Visual Studio Code](https://code.visualstudio.com/docs/setup/linux)
from the official Snap package.

```bash
sudo snap install code --classic
code --version
```

If Snap is unavailable, download the matching Ubuntu `.deb` from that page
and open it in Ubuntu's software installer. Continue with the Linux commands below.

### Windows with WSL2

1. Install [VS Code for Windows](https://code.visualstudio.com/download).
   Keep **Add to PATH** enabled. In VS Code use **Ctrl+Shift+X**, find
   **WSL** by Microsoft (`ms-vscode-remote.remote-wsl`) and install it.
2. Open **PowerShell as Administrator** and run the following. Skip the
   installation command if this distribution already exists.

   ```powershell
   wsl --install -d Ubuntu-24.04
   ```

3. Restart Windows if prompted. Launch **Ubuntu 24.04** from Start and create
   your Linux username and password. Password entry in Linux is invisible.
4. In PowerShell, check the installation and open Ubuntu.

   ```powershell
   wsl --update
   wsl --list --verbose
   wsl -d Ubuntu-24.04
   ```

   Look for version **2**. If it says 1, close Ubuntu, run
   `wsl --set-version Ubuntu-24.04 2` from PowerShell and reopen it.
   [Microsoft's WSLg setup](https://learn.microsoft.com/windows/wsl/tutorials/gui-apps)
   covers the display needed by GTKWave.

From here on, run every command in **Ubuntu Bash**. Keep the project under
your Linux home directory so paths, permissions and line endings stay consistent.

## 2. Clone the project and record the revision

```bash
sudo apt update
sudo apt install git ca-certificates make build-essential python3 python3-venv \
    python3-pip iverilog gtkwave opam m4 pkg-config libgmp-dev
git --version
mkdir -p ~/chips
cd ~/chips
git clone --branch main https://github.com/starkgit91/edgecommit-asic.git
cd edgecommit-asic
git rev-parse --show-object-format
git rev-parse HEAD
git status --short
code .
```

This repository uses **Git SHA-256 objects**. Expect `sha256`, a 64-digit
hexadecimal revision and no changed paths in a fresh checkout. Record the
revision in your lab notes. The tip of `main` can change. Use the same revision
when comparing results against a [CI run](https://github.com/starkgit91/edgecommit-asic/actions).
If you already have a clone, open that folder and run the three checks there.

If Git reports an unsupported hash or object format, check `which git` inside
Linux. Use a current Git with SHA-256 support. The reference checkout used
Git 2.56.1. The [Git Linux download page](https://git-scm.com/download/linux)
lists the Ubuntu Git maintainers' PPA. To use that package source if needed,
run the following and retry the clone into a fresh directory.

```bash
sudo apt install software-properties-common
sudo add-apt-repository ppa:git-core/ppa
sudo apt update
sudo apt install git
git --version
```

Git detects the remote format on a fresh clone. Starting with an empty SHA-1
repository and fetching this remote into it can produce a format mismatch.
An archive from GitHub's **Code → Download ZIP** also works for the model and
simulation. It has no Git history, so skip the Git revision and diff checks.

In VS Code on WSL, verify the lower left corner shows **WSL: Ubuntu-24.04**.
Open **Terminal → New Terminal** and run `pwd`. Your directory should contain
`Makefile`, `src/`, `rtl/`, `test/` and `examples/`. Reopen this directory
after a restart. Unless a command explicitly changes directories, work from
the repository root throughout this lab.

## 3. Set up the simulator

```bash
mkdir -p ~/.venvs
python3 -m venv ~/.venvs/edgecommit
source ~/.venvs/edgecommit/bin/activate
python3 -m pip install -r test/requirements.txt
python3 --version
command -v cocotb-config
cocotb-config --version
iverilog -V
vvp -V
mkdir -p build
```

The virtual environment keeps Python packages separate from Ubuntu. Run
`source ~/.venvs/edgecommit/bin/activate` in each new terminal. Expect Python
3.10 or newer and cocotb 2.0.1. Icarus compiles Verilog with `iverilog` and
runs it using `vvp`. The reference simulation used Python 3.12.4 and Icarus
14.0 development. Ubuntu may supply a different Icarus version.

Optional editor setup: install the Microsoft Python extension, press
**Ctrl+Shift+P**, choose **Python: Select Interpreter** and select
`~/.venvs/edgecommit/bin/python`. Use **Ctrl+P** to open a file by path,
**Ctrl+Shift+F** to search the project, and **Ctrl+\** to split the editor.

## 4. Follow a signal through the repository

Start with the [README](../README.md), then the [pin map](../info.yaml)
and [architecture diagram](architecture.md). Open files in pairs. For each
pair write down which value enters and which value comes out.

| Question | Open these files | Find this connection |
|---|---|---|
| What problem motivated the design? | [Proposal](../EdgeCommit.pdf), [notes](original-proposal.md), [profiles](profiles.md) | The original ideas evolved. Use [the implemented ISA](isa.md) for coding. |
| What is a correct retry? | [Original oracle](../edgecommit.py), [fixture](../test/original_vectors.csv), [reproducer](../test/reproduce.py) | A cut length maps to a frame prefix and a complete expected retry. |
| Which configuration does the chip receive? | [Compiler](../sw/edgecommit.py), [schedule search](../sw/schedule.py), [reference report](../reports/schedule.txt) | A profile becomes register bytes, SRAM words and a service bound. |
| How do pin programs run? | [Examples](../examples), [assembler](../sw/asm.py), [interpreter](../sw/pio_model.py), [hardware](../rtl/pio.ml) | Follow opcode A from text to TX shift and output enable. |
| How does the host load those words? | [Pin protocol](info.md), [test driver](../test/bus.py), [top level](../rtl/emit.ml) | Find the low-byte latch, high-byte write, increment and run enable. |
| Who decides to consume a frame? | [SPI adapter](../rtl/target.ml), [retirement logic](../rtl/retire.ml) | Trace `sample`, `padding`, `count`, `ended`, `take` and `head`. |
| How is Verilog generated? | [Package](../edgecommit.opam), [Dune project](../dune-project), [root](../dune), [executable](../rtl/dune), [Makefile](../Makefile), [normalizer](../scripts/normalize_mux.py) | Two outputs are [the whole chip](../src/project.v) and [the retirement block](../formal/retire.v). |
| What does the simulator see? | [Test build](../test/Makefile), [testbench](../test/tb.v), [SRAM model](../test/sram_model/README.md), [suite](../test/test.py) | `tb` wraps `tt_um_edgecommit`. The behavioral SRAM replaces the [black box](../src/sram_bb.v) under simulation. |

For a complete inventory, run `git ls-files`. The remaining files serve later
stages. The `formal/` harnesses check properties, `fpga/ram.v` adapts the
memory, and `src/config.json`, `src/pdn_cfg.tcl` and the top-level Python
power-grid helpers support layout. The [workflows](../.github/workflows)
show automation for each stage. [Verification notes](verification.md)
explain scope. License files and [NOTICE](../NOTICE) cover reuse.

## 5. Run the software models first

```bash
make model
python3 sw/schedule.py
python3 sw/edgecommit.py bmp388 --slots 24 --capture > build/bmp388.json
head -n 20 build/bmp388.json
```

Check for **90** read/retry vectors, **8,320** timing cases, **256** commands,
eight passing sequencer tests and one passing write test. The schedule
comparison prints nothing on equality. The standalone schedule command
displays the table. See [firmware tests](../test/pio_software.py) and
[write tests](../test/write_software.py) for the specific checks.

Read the JSON's `timing` section. Expect `split`, two reads, 12 clocks per
SPI bit, a grant every 24 clocks, a maximum service interval of 28 and four
clocks of margin. This models reply-table contention. The two sensor frames
live in registers. A delayed table read cannot explain the sensor retry rule.

**Try a failure.** Run `python3 sw/edgecommit.py table --layout pair --slots 24`.
The compiler should reject that schedule because the pair layout guarantees
only 16 clocks. Change 24 to 16 or replace `pair` with `split`. Predict which
change costs another read.

## 6. Assemble and trace a UART byte

```bash
python3 sw/asm.py examples/uart_tx.asm
```

Count 13 words. Decode the first four by hand using [the ISA table](isa.md).
A word's top four bits select the operation. Address zero executes first.

| Address | Word | Action |
|---|---|---|
| 0 | `1002` | Set OUT bit 1 high, with the pin still released. |
| 1 | `2002` | Enable UIO1 as an output. It now drives the idle level. |
| 2 | `3096` | Load TX with hexadecimal 96. |
| 3 | `4008` | Set the loop count to eight. |
| 4 | `5208` | Wait 521 clocks. The low 12 bits encode 520. |
| 5–6 | `1000 5207` | Drive the start bit low and wait 520 more clocks. |
| 7–9 | `a102 5206 6007` | Send one low-order bit, delay 519 clocks and branch back while the count remains nonzero. |
| 10–12 | `1002 5207 0000` | Drive the stop bit high, wait, then halt with the pin high. |

One data bit takes **1 + 519 + 1 = 521 clocks**. At 60 MHz this gives about
115,163 baud. Hexadecimal 96 is binary 10010110. A UART sends the least
significant bit first, so predict `0 | 0 1 1 0 1 0 0 1 | 1` including start
and stop. Two initial zeroes merge into one long low pulse.

Run the interpreter and print only changes. Cycle zero is the first executed
instruction. The model omits the host loading interval.

```bash
python3 - <<'PY'
from pathlib import Path
from sw.asm import assemble
from sw.pio_model import Engine
p = Engine(assemble(Path("examples/uart_tx.asm").read_text()))
previous = None
for tick in range(6000):
    out, oe, mailbox = p.step()
    level = (out >> 1) & 1 if oe & 2 else "released"
    if level != previous:
        print(tick, level)
        previous = level
PY
```

Expect a released pin at cycle 0, high at 1, low at 525 and high again at
1567. As an exercise, copy `examples/uart_tx.asm` to `build/pattern.asm`,
change the TX byte to `0x55`, and point the snippet at the copy. The first
low pulse should shrink from 1,042 clocks to 521. The original RTL tests
continue to load the original example.

## 7. Read and regenerate the Hardcaml design

OCaml builds a graph of registers and combinational logic. It runs during
generation. A simulator then evaluates the generated register-transfer
level (RTL) design on clock edges. The repository includes that Verilog,
so you can continue to section 8 while setting up the compiler separately.

In [pio.ml](../rtl/pio.ml), search for `assign pc`. Read `mux2 condition a b`
as selecting `a` when true and `b` otherwise. If stalled, PC holds. A taken
branch selects the target. Otherwise PC increments. `reg` stores a value on
a clock edge. `reg_fb` gives its update expression access to the prior value.
`bit` and `select` extract bits, `@:` concatenates, and `&:` and `|:` form
logic gates. Compare this with `Engine.step` in the Python interpreter.

In [emit.ml](../rtl/emit.ml), follow `pad @: raw` through two input registers.
A synchronized UI6 rising edge in configuration mode enables a host write.
For instruction `0x1002`, the host selects address zero, stages `0x02` using
operation 1, then writes high byte `0x10` using operation 2. The chip keeps
the sequencer stopped until a word has been loaded at address zero.

Use a separate OCaml switch. Run the first two commands once on a new
installation. If opam already exists, check `opam switch list` first and
reuse a compatible switch.

```bash
opam init --bare --no-setup
opam switch create edgecommit-lab ocaml-base-compiler.4.14.2
eval "$(opam env --switch=edgecommit-lab --set-switch)"
opam install hardcaml.v0.16.0 dune
ocamlc -version
dune --version
opam list --installed hardcaml
git status --short
```

For a new shell repeat the `eval` line. Confirm OCaml 4.14.2, Dune 3.8 or
newer and Hardcaml v0.16.0. Start with clean generated files.
**The following target overwrites both Verilog outputs.** Save any experiments
outside those files first.

```bash
opam exec -- make check-generated
git diff --stat -- src/project.v formal/retire.v
```

Success means exit code zero and no diff. The generator runs twice, once
for the chip and once for the retirement block. The normalizer changes only
the assignment style inside generated combinational mux cases. Make edits
in `rtl/*.ml`, regenerate with `make generate`, inspect the diff, and rerun
simulation. Never depend on generated wire numbers staying constant.

## 8. Run a focused RTL simulation

Start with the short loader test. Use the parentheses so the shell returns
to the repository root. The inner Makefile uses the working directory to
find the SRAM models and RTL.

```bash
source ~/.venvs/edgecommit/bin/activate
(cd test && make COCOTB_TEST_FILTER=loader)
(cd test && make COCOTB_TEST_FILTER=protocols)
cp test/tb.fst build/protocols.fst
(cd test && make COCOTB_TEST_FILTER=input_phase)
cp test/tb.fst build/input-phase.fst
python3 scripts/validate_edges.py test/output/edges.json
```

Verify that each selected test appears by name with **PASS** in its run.
Each invocation replaces `test/tb.fst` and `test/results.xml`. Keep the two
copies for separate viewing. The input-phase test also writes the JSON edge
record. Its independent [decoder](../scripts/validate_edges.py) prints
12 lines, two cuts at each of six offsets. The first two should read

```text
  100 ps   25 samples   retry 84112233
  100 ps   26 samples   retry 84A1B2C3
```

[cocotb](https://docs.cocotb.org/en/stable/) runs Python coroutines that
drive a simulated design. Read [test.py](../test/test.py) beside
[bus.py](../test/bus.py). Each test starts a 16,666 ps project clock.
Most input changes happen on falling edges so they settle before the next
rising edge. [evidence.py](../test/evidence.py) intentionally moves the
external SPI transitions relative to that clock.

## 9. Measure the waveform in GTKWave

```bash
gtkwave build/protocols.fst
```

1. In the hierarchy pane select **tb**. In its signal list select `clk`,
   `ena`, `rst_n`, `ui_in`, `uio_in`, `uio_oe`, `uio_out` and `uo_out`.
   Double-click each signal or select the group and click **Append**.
   The testbench deliberately dumps only this level. Start a fresh view
   because the template `test/tb.gtkw` refers to an older hierarchy.
2. Right-click buses and choose **Data Format → Hex**. For individual bits,
   highlight a bus and use **Edit → Expand**. Keep both the bus and selected
   bits if convenient. Bit 0 is the rightmost bit.
3. Fit the trace using **Zoom Full**. Right-drag over the opening interval
   to zoom in, then repeat until you can resolve clock edges. Left-click
   an edge to place the time marker. Read its timestamp, then click the next
   edge and subtract the two timestamps. GTKWave versions with a middle-click
   baseline also show the difference directly. Use the same edge direction
   at both ends when measuring a full period.
4. At reset, `ena=1`, `rst_n=0` and `ui_in=84`. Verify the drivers are
   disabled. During the following load, UI7 stays high, UI6 pulses and
   `uio_in` carries the program bytes. After UI7 falls, look for
   `uio_oe=02` and `uio_out=02`. The UART is now idle high.
5. Find the first falling edge of `uio_out[1]` while `uio_oe[1]` remains high.
   This is the start bit. Measure to the next rising edge. Expect **17.365972 µs**
   for the merged start bit and first data zero, exactly 1,042 test clocks.
   One bit spans 8.682986 µs. Sample half a bit after the starting edge and
   every bit period thereafter. Compare all ten samples with section 6.
6. Save the layout under `build/` if desired. Close the window and open the
   second trace.

```bash
gtkwave build/input-phase.fst
```

Append the same signals. Expand **ui_in[2]** for active-low chip select,
**ui_in[1]** for SPI clock, **ui_in[0]** for MOSI, **uio_oe[0]** for response
enable and **uio_out[0]** for MISO. The current test selects the status
monitor with `ui_in[6:5]=01`. Its registered value appears on `uo_out`.
The monitor lags pin transitions. Let it settle before reading the result.

### Decode one retry by hand

1. Skip the configuration pulses. Find the first `ui_in` transition
   from **26** to **22** hexadecimal. CS falls while SCLK is high.
   In mode 3 the **falling** SCLK edge launches a bit and the **rising**
   edge samples it. Both are observed through the project clock.
2. Measure successive rising SCLK edges. A half-period is six project ticks
   or 99.996 ns. A full period is **199.992 ns**. At each rising edge with
   CS low, read MOSI. The first eight bits are `10010100`, command `0x94`.
   Ignore MISO while its enable is low. A zero in the output register with
   enable low has no meaning on the wire.
3. Count the next eight samples as dummy zeroes. Data begins on rising edge
   **17**. Include the frame header byte `84` in the count. Stop when CS
   rises. The first selection has 41 rising edges overall. Subtract the
   16 overhead bits to obtain 25 frame samples.
4. Measure the first CS-low interval from falling to rising CS. Expect
   **8.299668 µs** in this fixture. The next CS-low interval is the retry,
   with 48 edges total. Skip the command and dummy bits again and group
   MISO into four groups of eight, most-significant bit first. Expect
   `84 11 22 33`.
5. The next test case resets and reconfigures the fixture. Its first CS-low
   interval lasts **8.499660 µs** and contains 42 rising edges. That extra
   SPI period reaches 26 data samples. Wait for CS to rise and for the
   synchronized status to settle. The retry now reads `84 A1 B2 C3`.
   Both frames start with `84`. Check the second byte to distinguish them.

| First selection | Settled UO in the gap before retry | Interpretation |
|---|---|---|
| 25 data samples | `00` | Head remains zero. Frame A is still queued. |
| 26 data samples | `20` | Head advances once to one. Frame B is next. |

The consumed count occupies UO bits 6 and 5. In [retire.ml](../rtl/retire.ml)
find `ended` and the expression assigned to `take`. A matching frame can
reach the threshold while CS stays low. The head advances only when the
transaction ends. [The launched-only case](../test/spi_cases.py) additionally
interrupts after launching bit 26 and before sampling it. Predict the retry
there before looking at its assertion.

### Cross-check the cursor measurements without a GUI

The edge log records picoseconds relative to each case's own start. Absolute
times differ from GTKWave. Compare durations instead. The recorder stores
only the low three UI bits, so hexadecimal `26` in GTKWave appears as 6 here.

```bash
python3 - <<'PY'
import json
from pathlib import Path
rows = json.loads(Path("test/output/edges.json").read_text())
for row in rows[:2]:
    edges = row["edges"]
    first = edges[0][0]
    end = next(t for t, pins, _, _ in edges if pins & 4)
    print(row["cut"], end - first, "ps", f'{int(row["retry"], 2):08X}')
PY
```

Expect `25 8299668 ps 84112233` and `26 8499660 ps 84A1B2C3`. The independent
decoder in section 8 reconstructs the response from individual transitions
instead of using the stored retry string.

## 10. Run the entire regression

```bash
set -o pipefail
make test 2>&1 | tee build/rtl.log
grep -E 'TESTS=|on time|Replayed|Captured' build/rtl.log
python3 -m cocotb_tools.check_results test/results.xml
python3 scripts/validate_edges.py test/output/edges.json
```

Allow several minutes. The reference run simulated about **10.92 ms** of
chip time and reported **TESTS=6 PASS=6 FAIL=0 SKIP=0**. Wall time depends
on the machine. Inspect the first failing assertion before reading later
errors.

| Test | Read next | Result to verify |
|---|---|---|
| `loader` | [test.py](../test/test.py) | Eight SRAM addresses, including 0 and 255, read back in reverse order. |
| `protocols` | [pio_cases.py](../test/pio_cases.py) | UART, all four SPI controller modes, I²C ACK behavior and JTAG reset pass. |
| `transactions` | [spi_cases.py](../test/spi_cases.py) | 90 original retries, extended cuts, randomized requests, memory lookups, grant phases and capture ring pass. |
| `board_image` | [board_cases.py](../test/board_cases.py), [load.py](../board/load.py) | The loader's write and readback sequence works on simulated pins. |
| `input_phase` | [evidence.py](../test/evidence.py) | 12 retry records cover six external clock offsets. |
| `address_and_write` | [write_case.py](../test/write_case.py), [write program](i2c_write.md) | Address NACK, both ACK and data NACK yield mailbox values 3, 5 and 7. |

The transaction test intentionally permits unsafe schedules. At a 24-tick
service interval, waiting for the complete byte succeeds in **4/24** phases,
pair prefetch in **16/24**, and split prefetch in **24/24**. With immediate
priority, pair prefetch also achieves **24/24** and uses just one read.
A missed deadline must suppress the response and set the underrun flag.
These are phase counts for this workload. They do not establish a universal
speed advantage.

## Troubleshooting

| Symptom | Check or fix |
|---|---|
| `code` missing in WSL | Install VS Code on Windows with PATH enabled, close and reopen Ubuntu, then retry `code .`. |
| Python reports an externally managed environment or `cocotb-config` is missing | Reactivate the virtual environment from section 3 and install the pinned requirements there. Confirm `command -v python3` and `command -v cocotb-config` point to the same environment. |
| Missing SRAM module, wrong paths or missing PDK | From the root run `unset GATES WAVES`, then `(cd test && make clean)` and `make test`. Save existing traces first. The RTL build includes both behavioral SRAM files. |
| The test filter runs zero tests | Match the function name in `test/test.py` exactly, for example `input_phase`. Clear an inherited filter with `unset COCOTB_TEST_FILTER COCOTB_TESTCASE` before a full run. |
| `edges.json` missing or stale | Run the focused `input_phase` case, verify PASS and check its file timestamp. A loader-only run does not create new edges. |
| GTKWave is empty | Open the copied FST directly and append signals from `tb`. Run `unset WAVES` and regenerate the trace if dumping was disabled. |
| GTKWave cannot open a display in WSL | Save work in all WSL sessions. Run `wsl --update` and `wsl --shutdown` from PowerShell, reopen Ubuntu and retry. The JSON decoder works without a display. |
| UO contains X or MISO looks stuck | Inspect reset, configuration writes and monitor selection. Unwritten SRAM is undefined. Only decode MISO with UIO0 enabled. |
| Regenerated Verilog differs | Check `opam switch show`, `ocamlc -version`, `opam list --installed hardcaml` and the normalizer step. Inspect the diff before changing the reference. |

**Completion check.** Keep your revision, the two focused traces, the complete
regression log and the decoded retry results. Explain which event changes the
queue head and which workload motivates a second SRAM read. These observations
establish digital behavior for the tested sequences. Physical timing,
metastability and fabrication checks require separate evidence.

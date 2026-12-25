# Verification protocol

## Independent observations

The original [research oracle](../edgecommit.py) models a read and retry without a clock. `make model` regenerates its CSV in a fresh directory and compares it byte for byte with [the fixture](../test/original_vectors.csv). The [profile compiler](../sw/edgecommit.py) has an independent transaction model. The [program interpreter](../sw/pio_model.py) decodes 16-bit words and checks firmware at cycle granularity. None of these alone establishes an RTL result.

The next layer drives only public chip pins. The RTL and gate-level benches use the IHP behavioral SRAM. After reset they use the same host port available on a board. There is no direct initialization of internal memories. Test the emitted Verilog with `make test`. The gate workflow uses the netlist from the same build and the PDK primitive models without extracted propagation delays.

| Test | Failure it can expose |
|---|---|
| Loader and board image | Byte reversal, lost strobes, address wrap or conflicting bus ownership |
| Firmware | Incorrect pin timing, sampling order, clock stretching, open-drain behavior, stop-bit handling or bad mailbox values |
| 90 read/retry vectors | Advancing on launch, counting dummy edges or losing a partially read frame |
| Extended cuts and randomized commands | Aborted lookup leaking into the next transaction, wrong mode, exhausted queue, overread or false match |
| SRAM phase sweep | Missed deadline, missing underrun flag or unexpected enable on a rejected reply |
| Capture ring | Lost or duplicated writes, failure to wrap, timestamp discontinuity under idle conditions |
| Clock phase sweep | Sensitivity to the relative offset between externally driven SCLK and the project clock |

The phase test records 25- and 26-sample interruptions at six offsets with a 16,666 ps test clock. `scripts/validate_edges.py` reconstructs mode-3 transfers from pins and compares whole retry words to literal expected values. Use `python3 scripts/demo.py test/output/edges.json build/demo.mp4` to render a slowed replay with Pillow, DejaVu and FFmpeg. The video draws the sampled data and an idealized clock for readability. The JSON retains the actual timestamps.

## Formal scope

`make formal` uses Yosys SAT. [The retirement block](../rtl/retire.ml) is instantiated inside the chip and separately emitted as the formal top. A reference monitor compares the next count and head to values observed on previous edges. Depth is constant from 0 to 2, frame length is constant from 0 to 56, threshold is constant and the first edge clears state. Selection, command match and sample events may change on every edge. The monitor checks saturation, reset, exact threshold behavior, no advance without deselect, no consecutive commits, and empty and head invariants.

Three one-step checks on the entire generated design verify disabled bidirectional drivers during reset, deselection of the Tiny Tapeout project and configuration. SRAM output is unconstrained. These safety checks do not prove liveness, protocol decoding, or arbitrary firmware timing. The test suite covers concrete command traces. Physical timing, analog effects and metastability are separate concerns.

## AI assistance

Codex and parallel agents helped research prior work, interpret data sheets, implement Hardcaml and Python, design experiments, debug the build, and write documentation. The verification strategy checks their work against the initial project artifacts, explicit wire bytes, negative tests, Yosys proofs, and repeated execution through independent toolchains. The documented fixtures implement subsets of those devices. They have not been validated against physical sensors.

## Generated Verilog

Hardcaml v0.16 emits nonblocking assignments inside multiway combinational muxes. Verilator reports COMBDLY for that syntax. The generator normalizes only those case arms to blocking assignments using [normalize_mux.py](../scripts/normalize_mux.py). Clocked assignments remain nonblocking. CI regenerates the design and checks the committed Verilog for changes.

## Can the proof catch an error?

First run `make formal` on the real design. Then run `python3 scripts/check_mutation.py`. In a temporary copy of the generated retirement logic the latter changes the requirement from at least the threshold to strictly more than the threshold. It succeeds only if Yosys finds a base-case counterexample. The production Verilog stays untouched. The script checks the current emitter syntax and stops if it no longer recognizes exactly one comparator. This negative control tests the proof's sensitivity to one important defect.

## Replay the capture

[Lab 4](lab-gates.md) explains how to compare two independent simulation captures. The reference [video](../reports/EdgeCommit.mp4) uses the RTL trace at an offset of 4,000 ps. The six-offset file records both interrupted reads and their retries. Run `python3 scripts/validate_edges.py reports/edges.json` to decode them without a waveform viewer.

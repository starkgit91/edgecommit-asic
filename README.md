# EdgeCommit

**CircuitalSociety · Jane Street Protocol Emulator ASIC Competition · Based on IHP CMOS5L**

What happens if an SPI controller stops reading a sensor one bit too early? In the BMP388 pressure-frame fixture, after **25** sampled frame bits the retry must repeat the original data. After **26** bits the retry must return the next frame. The hardware has already prepared both responses. Only the sampling history and the end of the transaction determine which one is consumed.

| First read | Retry after CS rises | Queue action |
|---|---|---|
| 0x94, eight dummy clocks, 25 data clocks | `84 11 22 33` | Replay A |
| 0x94, eight dummy clocks, 26 data clocks | `84 A1 B2 C3` | Advance to B |

This is a selected device behavior, with the frame header included and dummy clocks excluded. The fixtures also include ADXL346-like discard and BMI160-like replay. The [profile notes](docs/profiles.md) distinguish documented cases from model choices.

[Build report](docs/results.md) · [GDS and netlist](evidence) · [Watch the 21-second replay](reports/EdgeCommit.mp4) · [Inspect the captured transitions](reports/edges.json) · [Follow the five ASIC labs](docs/start.md)

[![Two simulated reads cut at 25 and 26 frame bits](reports/EdgeCommit.png)](reports/EdgeCommit.mp4)

## Architecture

- **Programmable I/O.** A [32 × 16 sequencer](rtl/pio.ml) executes host-loaded programs after fabrication. [Examples](examples) include UART TX/RX, four SPI controller modes, I²C probes and target acknowledgement, an [I²C data write](docs/i2c_write.md), and JTAG TAP reset.
- **Transactional target.** [The SPI adapter](rtl/target.ml) prepares candidate matches after seven command bits. A [separate retirement block](rtl/retire.ml) consumes a frame only on a qualifying deselect. Both frames are local. There is no live sensor producer.
- **SliceAhead.** The [profile compiler](sw/edgecommit.py) selects a one-read byte-pair table or a two-read high/low nibble layout. The latter can start a read one SPI bit earlier and costs an extra port access. A concurrent trace writer uses unused SRAM cycles. A priority-mode comparison demonstrates the cost when an early lookup is unnecessary.

[Design and memory map](docs/architecture.md) · [Instruction reference](docs/isa.md) · [Pin and host protocol](docs/info.md) · [Board bring-up](docs/bringup.md) · [Verification methodology](docs/verification.md)

## Reproduce

Use Python 3.10+ for the reference models and assembler. No Python dependencies are needed for these three commands.

```sh
make model
python3 sw/asm.py examples/uart_tx.asm
python3 sw/edgecommit.py bmp388 --slots 24 --capture > bmp388.json
```

Use a clean OCaml 4.14.2 switch with Dune and Hardcaml v0.16.0 to regenerate both Verilog files. All functional RTL is authored in OCaml. The ASIC memory declaration, FPGA memory adapter and verification harnesses are external Verilog interfaces.

```sh
opam install hardcaml.v0.16.0 dune
opam exec -- make check-generated
```

The simulation uses the checked-in generated RTL, Icarus Verilog, the IHP SRAM model and cocotb. Use a Python virtual environment. Formal checks and synthesis require a recent Yosys with the SAT engine.

```sh
python3 -m pip install -r test/requirements.txt
make test
make formal
sh scripts/lec/run.sh
make synth
make fpga
```

The [Actions runs](https://github.com/starkgit91/edgecommit-asic/actions) record build results per commit. The GDS workflow uses the official ttihp27a action. Its precheck and gate-level jobs operate on artifacts from that build. The iCE40 target substitutes inferred RAM only in the FPGA job. Neither the board script nor an FPGA bitstream constitutes physical testing.

## Origins and scope

The [original proposal](EdgeCommit.pdf), [research notes](docs/original-proposal.md) and [logical model](edgecommit.py) describe the starting hypothesis. The implemented ISA, timing model and tests are documented separately above. In particular the target handles transactional control alongside the programmable engine. The original speculative instruction list is not the assembler syntax.

The source is offered under [MIT](LICENSE), with [Apache-2.0](LICENSE.Apache-2.0) notices preserved for third-party files. See [NOTICE](NOTICE). The [verification write-up](docs/verification.md) describes AI use and remaining measurement limits.

## Contributing

**Try the BMP388 fixture in five minutes.** From the repository root, use Python 3.10 or newer to decode the recorded SPI simulation. No board or simulator is needed.

```sh
python3 scripts/validate_edges.py reports/edges.json
```

Compare the two rows at each of the six clock offsets. After 25 sampled frame bits, the retry replays frame A (`84112233`). After 26, it advances to frame B (`84A1B2C3`). Count the frame header and skip the eight dummy clocks.

For a first contribution, pick one small change.

- Add a sensor profile in [sw/edgecommit.py](sw/edgecommit.py) and cite the datasheet’s retry rule in the [profile notes](docs/profiles.md).
- Add a protocol test in [test/spi_cases.py](test/spi_cases.py) for a read interrupted during the dummy clocks.
- Verify one retry by counting sample edges in the [trace](reports/edges.json), or document how you decoded it in the [verification guide](docs/verification.md).

[Open an issue](https://github.com/starkgit91/edgecommit-asic/issues/new) to report a mismatch, or fork the repository and [open a pull request](https://github.com/starkgit91/edgecommit-asic/compare) from your branch into `main`. Include the commit, command, fixture inputs and expected versus observed output. For timing changes, include the clock offset and a short trace excerpt.

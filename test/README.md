# Pin-level verification

Use Icarus Verilog with SystemVerilog support, make, Python 3.10 or newer and the pinned Python dependencies. Run `make test` at the repository root. To isolate a failure use `cd test && make COCOTB_TEST_FILTER=transactions`. Waveforms go to `test/tb.fst`.

The same cocotb tests run after layout using `make GATES=yes` in this directory. The Tiny Tapeout action supplies gate_level_netlist.v and the PDK. The IHP SRAM behavioral model remains in both builds. Every assertion uses pins available on the chip. The digital models do not simulate metastability, board jitter or analog rise times.

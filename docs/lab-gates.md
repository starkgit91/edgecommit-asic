# Lab 4 · Compare the routed chip to its source

Use the same Linux shell, repository root and Python environment as Lab 1. There are two routes. Run the hosted tests first. The local route lets you stop on an individual failure. No physical hardware is involved.

## 1. Identify exactly what you are testing

In **GitHub → Actions → gds**, open the workflow run for your chosen design. Match the full build commit to the value in the downloaded `commit_id.json`. Copy the run URL into your notes. Click **gl_test → GL test**. Expand the simulator output. There should be six test groups with no failures or skips. Open the **test** workflow for the same commit and compare the groups. If a change only reran documentation, use the previous design run and confirm that the functional files are unchanged.

In the physical lab you set `LAB` to the local artifact directory and `S` to the extracted submission. Keep these values in the terminal or restore them from section 2 of that lab. To use the public reference bundle instead, set `S="$PWD/evidence"` and `LAB="$PWD/build/reference"`. Use the original design commit when reproducing a historical result.

```bash
mkdir -p "$LAB"
cat "$S/commit_id.json" "$S/pdk.json"
grep -m1 'module tt_um_edgecommit' "$S/tt_um_edgecommit.v"
grep -m1 RM_IHPSG13 "$S/tt_um_edgecommit.v"
grep -m1 'MACRO tt_um_edgecommit' "$S/tt_um_edgecommit.lef"
sha256sum "$S"/tt_um_edgecommit.{gds,lef,v}
```

The gate file contains standard cells and one SRAM instance. The LEF describes the external pins, bounds and routing blockages. GDSII holds the manufactured shapes. Never compile the GL top and `src/project.v` together. They define the same module. A Verilog header stub is insufficient for functional simulation.

## 2. Reproduce the tests locally

1. Return to the repository root. Keep the Python virtual environment from Lab 1 active. Run the RTL simulation and save the files before the second run overwrites them.

   ```bash
   mkdir -p "$LAB"/{rtl,gates}
   make test
   cp test/{results.xml,tb.fst,output/edges.json} "$LAB/rtl/"
   ```

2. Install the exact PDK revision from the artifact with Ciel. Point it at a dedicated directory. This needs network access and disk space. If a different project needs another PDK revision, use a separate root. Check the filenames explicitly.

   ```bash
   python3 -m pip install ciel==3.3.0
   export PDK=ihp-sg13cmos5l
   export PDK_ROOT="$HOME/.edgecommit-pdks"
   mkdir -p "$PDK_ROOT"
   version=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["PDK_VERSION"])' "$S/pdk.json")
   echo "$version"
   ciel enable --pdk "$PDK" --pdk-root "$PDK_ROOT" "$version"
   ls "$PDK_ROOT/$PDK/libs.ref/sg13cmos5l_stdcell/verilog"
   ls "$PDK_ROOT/$PDK/libs.ref/sg13cmos5l_io/verilog"
   ```

   Look for `sg13cmos5l_stdcell.v`, its UDP primitive definitions and `sg13cmos5l_io.v`. The memory model is already in `test/sram_model`. If Ciel cannot fetch the exact revision, use the hosted job until you can restore the matching model set. Do not switch processes.

3. Run the same testbench with the post-route gate netlist. GNU Make reads `GATES=yes` in [test/Makefile](../test/Makefile). It selects the PDK files, the SRAM models and the copied netlist, and leaves the RTL out. Use a separate build directory for each variant. The gate simulation can take several minutes.

   ```bash
   cp "$S/tt_um_edgecommit.v" test/gate_level_netlist.v
   (cd test && make clean && make GATES=yes && python3 -m cocotb_tools.check_results results.xml)
   cp test/{results.xml,tb.fst,output/edges.json} "$LAB/gates/"
   python3 scripts/validate_edges.py "$LAB/gates/edges.json"
   python3 scripts/compare_captures.py "$LAB/rtl/edges.json" "$LAB/gates/edges.json"
   ```

   Stop at the first failed command. If you run just one test, use `(cd test && make GATES=yes COCOTB_TEST_FILTER=input_phase)`. A filtered run updates the XML and may leave older evidence for other groups. Rerun all six before saving results. The comparator checks relative times, SPI input pins, MISO including output enable and the status byte at recorded transitions. This covers twelve read/retry cases. It does not compare all signals continuously.

## 3. Read and debug the waveforms

Open two GTKWave windows. For downloaded artifacts use `find "$LAB" -name tb.fst` to find the two files. The hosted RTL waveform is in the separate **test → test-results** artifact.

```bash
gtkwave "$LAB/rtl/tb.fst" &
gtkwave "$LAB/gates/tb.fst" &
```

In both windows expand **tb**, select and append `clk`, `rst_n`, `ena`, `ui_in`, `uio_oe`, `uio_out`, and `uo_out`. Expand the vectors into bits. Select hexadecimal for the full UO bus. Zoom to the **input_phase** test using the starting simulation time from the log. Align cursors on the falling edge of UI2 after configuration. Inspect UI1 rising edges while UI2 is low. Confirm the eight command samples, eight dummy samples, then 25 or 26 frame samples. UIO0 is meaningful only when its enable bit is high. Zoom to the retry to decode its four bytes. Compare against [the saved trace](../reports/edges.json).

- If both designs fail in the same place, first check the assembled image, input setup and sampling edge.
- If only the gate output is unknown, check the reset sequence, model version, UDP files and whether a location was read before initialization. Look at the first divergence, including output enable.
- If pin values agree but timing slack is negative, reopen the extracted timing reports. These functional simulations omit SDF delay annotation. They cannot predict metastability, pad delay, power or frequency.
- An RTL-to-generic proof, matching pin tests on the routed netlist and extracted STA answer three separate questions. Do not report them as a full formal equivalence proof of the physical design.

## 4. Preserve the evidence

Record the commit, workflow URLs, artifact names, SHA-256 file digests, exact PDK and tools, and any skipped checks. Rebuild after a design or timing change. A new build can have different routing even when it uses the same RTL. Never mix the GDS from one run with a LEF, gate netlist or precheck from another. Keep the original logs locally because hosted artifacts expire.

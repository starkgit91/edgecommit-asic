# Physical design lab · Follow one EdgeCommit build from logic to layout

Start with one question. **Can a read reach the IHP SRAM and return on time at a 60 MHz project clock, with a connected power grid and legal wiring?** By the end, you should be able to show a timing path, locate the memory in the layout and point to the checks that support your answer.

Use GitHub Actions for the build, a text editor for reports and [KLayout](https://www.klayout.de/build.html) for the layout. The commands below use Bash on Linux, macOS or WSL. Continue from the [RTL lab](lab-rtl.md). In VS Code, open the checkout and choose **Terminal → New Terminal**. You can study an existing run without pushing anything.

On Ubuntu or Ubuntu under WSLg, install the optional desktop viewer and command-line client with the following commands. For Windows without WSLg, use the Windows KLayout installer and run `explorer.exe .` in the extracted artifact folder to open it in File Explorer.

```bash
sudo apt update
sudo apt install klayout gh
gh auth status
```

If you want to use the CLI and the last command reports that you are signed out, run `gh auth login` and follow its browser prompts. The hosted flow already supplies its own EDA tools and process files.

## 1. Select a revision and start the build

1. Open [Actions → gds](https://github.com/starkgit91/edgecommit-asic/actions/workflows/gds.yaml). Select a run and record its commit, run ID and attempt. To start a new run with write access, choose **Run workflow**, select the branch and confirm. On a fork, use its own Actions page.
2. For an experiment, first make a branch in your checkout. Check that `origin` is the repository where you intend to publish the branch.

   ```bash
   git remote -v
   git status --short
   git switch -c lab/physical-01
   ```

3. Make **one** change, such as the density experiment in section 10. Start from a clean checkout so the commit includes only your experiment. For an RTL change, edit [the Hardcaml sources](../rtl) and run `opam exec -- make generate`. The physical flow reads the checked-in [project.v](../src/project.v). Follow the [setup instructions](../README.md) for prerequisites. The example below commits only a configuration experiment.

   ```bash
   make model
   make test
   make synth
   git diff -- src/config.json
   git add src/config.json
   git diff --cached
   git commit -m "Compare placement density on the same EdgeCommit RTL"
   git push -u origin HEAD
   git rev-parse HEAD
   ```

4. A push changing `src/config.json` triggers [gds.yaml](../.github/workflows/gds.yaml). Other paths are filtered. If no run appears, check the filter and use the manual trigger. The **gds** job uses the Tiny Tapeout `ttihp27a` flow with `ihp-sg13cmos5l`. The workflow includes a [Git revision compatibility step](../scripts/tt_metadata.py) for SHA-256 repositories. After **gds**, **precheck** checks layout integration and **gl_test** simulates the gate netlist. **viewer** is optional and can be skipped.

Choose the **gds** run to study how a layout was built. If you also see **custom_gds**, that companion workflow compares a saved GDS, LEF and netlist against a hosted build, repackages them and runs precheck. It does not generate a new placement, route or timing report.

Expand **gds → Build GDS**. Tiny Tapeout runs `tt_tool.py --create-user-config`, then `--harden` and, after success, `--create-tt-submission`, each with `--pdk ihp-sg13cmos5l`. LibreLane orchestrates the individual tools. If a job fails, open the first failed step, find the earliest specific error and note its stage. Later messages about missing reports often follow from that first failure.

## 2. Make a working directory for the reports

On one run's **Summary** page, download the available artifacts under **Artifacts**. For the commands below, extract each archive into its own named folder. Alternatively, with an authenticated [GitHub CLI](https://cli.github.com/) in your checkout, use the numeric run ID from the page URL.

```bash
gh run list --workflow gds.yaml --limit 8
read -rp "Run ID: " RUN
gh run view "$RUN" --json headSha,conclusion,url
LAB="$PWD/build/physical/$RUN"
mkdir -p "$LAB"
gh run download "$RUN" -D "$LAB"
R="$LAB/GDS_logs/runs/wokwi"
S="$LAB/tt_submission/tt_submission"
P="$LAB/precheck_reports"
ls "$R"
cat "$S/commit_id.json" "$S/pdk.json"
```

Keep the same terminal open. `R` points to the stage reports and intermediate designs. `S` contains the final files. `P` contains the precheck results. For manual extraction, set `LAB` to the directory containing the artifact folders. If the archive utility flattened a directory, use `find "$LAB" -name resolved.json -o -name results.md` to locate it and adjust the variables. Use a fresh directory for a rerun.

| Artifact | First file to inspect |
|---|---|
| `GDS_logs` | `runs/wokwi/resolved.json` records the effective configuration. Numbered folders hold individual steps. Partial logs can survive a failure. |
| `tt_submission` | `tt_submission/tt_um_edgecommit.gds` is the final layout. Its siblings include the LEF abstract, gate netlist, OASIS layout, extracted parasitics and build metadata. |
| `precheck_reports` | `results.md` lists checks. `results.xml` records test details. |
| `gatelevel_test_results` | Locate `results.xml` and the waveform. See the [verification guide](verification.md) for what the tests exercise. |
| `gds_render` | Optional PNG overview. Use the actual GDS for inspection. |

If the build stopped early, only the stages reached are available. An absent report means the result is unknown. Keep all comparisons on the same revision and attempt. The runner's absolute paths inside JSON refer to its filesystem.

## 3. Understand synthesis and the floorplan

Open [info.yaml](../info.yaml) and [src/config.json](../src/config.json) side by side. The first sets the top module, files, clock metadata and tile count. The second specifies what to build physically. Compare them to the effective configuration.

```bash
python3 - "$R/resolved.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for key in ("DESIGN_NAME", "PDK", "DIE_AREA", "CLOCK_PORT", "CLOCK_PERIOD",
            "STA_CORNERS", "RT_MAX_LAYER", "FP_DEF_TEMPLATE", "MACROS"):
    print(key, d.get(key))
PY
cat "$R"/*-yosys-synthesis/reports/stat.rpt
find "$R" -name '*.odb' | sort
```

**Synthesis.** Verilator checks RTL. Yosys maps logic to standard cells. Find the cell count, area in µm² and one `RM_IHPSG13_1P_256x16_c2_bm_bist` instance. Its declaration is [sram_bb.v](../src/sram_bb.v). The process design kit (PDK) supplies pin geometry in LEF, timing in Liberty files and shapes in GDS. A black box can contribute no area to a synthesis total. Check the report before adding any macro area. `make synth` is a quick generic logic check. Use the hosted mapped results for area.

**Floorplan.** OpenROAD creates the die outline and placement rows. The support tools supply `tt_block_8x4_pgvdd.def` for the fixed boundary pins. Look for `openroad-floorplan`, `odb-manualmacroplacement` and `odb-applydeftemplate` among the numbered directories. The 8×4 template rectangle is 1724.16 × 710.64 µm, about 1.225 mm². Margins, the SRAM and routing space reduce the area available for cells.

Locate `sram` in [rtl/emit.ml](../rtl/emit.ml) and the `MACROS` entry. It occupies 236.8 × 118.78 µm at (3.36, 3.78) µm, orientation `FS`, with signal pins facing upward. A missing-instance error usually means the name after synthesis differs from the configuration. Compare the synthesized netlist and both power mappings before moving it.

## 4. Trace the power grid across the SRAM

The power distribution network (PDN) brings supply and ground to cells. In this tile vertical Metal4 stripes also have to reach the SRAM. TopMetal1 is reserved for the chip-level grid.

```bash
cat "$R"/*-project-extendpowerstripes/*.log
cat "$R"/*-openroad-irdropreport/irdrop.rpt
```

1. Read [pdn_cfg.tcl](../src/pdn_cfg.tcl). The initial generator leaves the macro for a later step. The config sets a 44.96 µm pitch and 2.1 µm stripe width.
2. Follow `OpenROAD.GeneratePDN` into [Project.ExtendPowerStripes](../librelane_plugin_sram_pdn.py). [The stripe script](../odb_stripes.py) aligns stripes to the macro. Verify that `VPWR` reaches both `VDD!` and `VDDARRAY!`, and `VGND` reaches `VSS!`. Look for added pairs and any skipped connections.
3. Initial PDN violations are nonfatal here because the extension runs later. Require the **final** IR-drop report to confirm all shapes connected on each rail. Check LVS in section 8 as well. If either fails, inspect the macro name, rail mappings, position and stripe log. Keep LEF and GDS consistent. Changing only the abstract can conceal an unpowered memory.

## 5. Follow placement, clock distribution and routing

Open the corresponding numbered directories in `R`. The prefix numbers can change, so search by stage name. In VS Code, use **File → Open Folder** in a second window and select the extracted `GDS_logs/runs/wokwi` folder. This keeps the reports searchable even when the project ignores the build directory.

```bash
grep -Ei 'GPL-0019|density|overflow' "$R"/*-openroad-globalplacement/*.log | tail -15
cat "$R"/*-openroad-cts/cts.rpt
find "$R" \( -name '*.drc' -o -name antenna_summary.rpt -o -name '*.lyrdb' \) | sort
grep -Ei 'instance.*area|utilization|wirelength|antenna|drc' "$R/final/metrics.csv"
```

| Stage | What to inspect | If a problem appears |
|---|---|---|
| Global and detailed placement | The placer groups connected cells, then legalizes them onto rows. Compare the measured utilization with the configured 60% target density. | If the minimum feasible density is higher than the target, read OpenROAD's suggested minimum. If crowding blocks routes near SRAM pins, try more space there or reduce surrounding logic. |
| Clock tree synthesis (CTS) | Clock buffers distribute `clk` to register and SRAM clock pins. Review sink and buffer counts in `cts.rpt`. Compare endpoint clock arrival times in the final skew reports. | Investigate missing clock sinks and large skew. Check clock constraints and placement around the macro before tuning buffers. |
| Global routing | Wires get approximate paths and capacity estimates, up to Metal4. | `GRT_ALLOW_CONGESTION` permits this step to continue with overflow. Locate crowded regions and check the detailed result. |
| Detailed routing and antenna repair | Wires and vias acquire exact geometry. Review the final router violation count and latest antenna report. Antenna checks address fabrication charge buildup. | Inspect the net, layer and coordinates of persistent markers. Improve pin access or routing space, rerun and check for new timing failures. |

### Optional exercise in the OpenROAD GUI

With a GUI-enabled [OpenROAD](https://openroad.readthedocs.io/) build compatible with the runner's database version, run `openroad -gui` in another terminal. In its Tcl console, replace the path below with one printed by `find` in section 3.

```tcl
read_db {/absolute/path/to/tt_um_edgecommit.odb}
```

Start after `project-extendpowerstripes`, then open a fresh session for `openroad-detailedplacement`, `openroad-cts` and `openroad-detailedrouting`. Use the display controls to toggle cells, signal nets and power shapes. Zoom to the lower-left SRAM. Compare the free space above its pins before and after routing. If the database version is incompatible, use KLayout on the final GDS. The saved database alone does not reproduce the timing libraries and constraints used by the runner.

## 6. Read extracted timing one path at a time

OpenRCX estimates wire resistance and capacitance from the routed geometry and writes SPEF files. OpenSTA uses these values, the timing libraries and clock constraints for static timing analysis (STA). Use **post-route** reports for the decision.

```bash
find "$R/final" -name '*.spef' -o -name '*.sdc'
STA=$(find "$R" -type d -name '*-openroad-stapostpnr' -print -quit)
cat "$STA/summary.rpt" "$STA/frequencies.rpt"
ls "$STA"
grep -in -m 3 'sram' "$STA"/*/max.rpt
```

1. Check `clk` and the requested 16.666 ns period, approximately 60 MHz. Compare each reported corner with `STA_CORNERS`. In this PDK the standard cell corners cover slow, typical and fast behavior. Read the actual SRAM library paths too. The fast SRAM model uses −55 °C while the fast standard cell corner uses −40 °C.
2. In `summary.rpt`, inspect every corner and both full and register-to-register columns. Aim for worst slack (WS) ≥ 0 ns, total negative slack (TNS) = 0 and zero violations for **setup and hold**. Also inspect capacitance and slew. A blank or N/A result needs explanation. Treat `frequencies.rpt` as a modeled estimate. A positive setup margin cannot compensate for a failing hold path.
3. Open the worst corner's `max.rpt` for setup and `min.rpt` for hold. Find the startpoint, endpoint, launch and capture clocks, cell delays, wire delays, arrival time and required time. For setup, arrival at 16.3 ns against a 16.0 ns requirement gives −0.3 ns slack. For hold, data must arrive **after** the minimum required time.
4. Look for a path into the `sram` address or control pins and another from `A_DOUT`. Relate them to the loader, lookup and trace multiplexer in `rtl/emit.ml`. Reports list a limited set of paths. A missing search hit cannot establish that a path was checked. Review `checks.rpt` for unconstrained endpoints, missing clocks, unannotated nets and electrical violations. Inspect `skew.min.rpt` and `skew.max.rpt` if clock arrival differences dominate.
5. For a setup failure, simplify a long logic cone or shorten a long net. A pipeline stage changes the reply schedule, so rerun the SPI deadline tests. For a hold failure, inspect the clock skew and post-CTS or post-routing hold repair. A slower clock generally cannot fix hold. Avoid hiding a real path with an unjustified false-path exception.

The 60 MHz clock applies to the **internal project clock**. The [pin protocol](info.md) budgets at least six project clocks per SPI target half-period. At 60 MHz that gives a nominal 5 MHz SPI ceiling under that rule. Static timing inside the tile cannot establish asynchronous sampling reliability or board-level SPI timing. Measure those separately.

## 7. Estimate power and inspect voltage drop

```bash
for report in "$STA"/*/power.rpt; do
  echo "$report"
  tail -15 "$report"
done
grep -Ei 'connected|voltage|drop' "$R"/*-openroad-irdropreport/irdrop.rpt
```

Record internal, switching and leakage power with units and corner. Check whether the memory has modeled power and what activity the analysis assumed. The hosted flow does not feed these reports the SPI test waveform. Treat them as estimates. IR drop is the voltage lost along resistive power wires. Record both rails, the worst drop, assumed sources and any warnings about missing voltage-source locations. Investigate disconnected islands before interpreting a small drop as good news.

## 8. Check physical correctness and export

**Stream-out** converts the routed design and cell layouts into mask geometry. In `resolved.json`, check `PRIMARY_GDSII_STREAMOUT_TOOL`. This PDK selects KLayout. Inspect the `klayout-streamout` log for missing cell layouts. Magic writes the abstract LEF used for integration. Tiny Tapeout copies the selected layout from `final/gds` into the submission and creates the companion OASIS file.

```bash
tail -40 "$R"/*-netgen-lvs/reports/lvs.netgen.rpt
cat "$P/results.md"
ls "$S"
cmp "$R/final/gds/tt_um_edgecommit.gds" "$S/tt_um_edgecommit.gds"
```

A successful `cmp` exits silently. If the files differ, check the run and attempt before debugging the layout.

- **Layout versus schematic (LVS).** Magic extracts a circuit and Netgen compares it with the powered netlist. Read the final match statement and check mismatch counts and black-box warnings. A mismatch near SRAM calls for reviewing the pin order, model, supply hooks and physical stripes. The macro abstract limits what this proves about its internal circuitry.
- **Design rule checks (DRC).** This configuration disables LibreLane's Magic DRC, KLayout DRC and KLayout XOR steps. It also makes Magic extraction overlap markers nonfatal because the abstract SRAM obstruction can overlap real stripes. Investigate markers outside that explanation. A clean detailed router result alone is insufficient.
- **Independent Tiny Tapeout precheck.** The separate job runs the CMOS5L KLayout deck on the exported GDS. It checks the boundary, allowed layers, pin geometry against LEF and the template, labels, cell names and other integration requirements. Inspect every applicable row in `results.md`. Open `results.xml` or the job log for failure details. The downstream gate test checks digital behavior without extracted timing delays.

## 9. Inspect the final layout in KLayout

1. Use **File → Open** to load `tt_um_edgecommit.gds` from `S`, or run `klayout "$S/tt_um_edgecommit.gds"`. Select `tt_um_edgecommit` in the cell hierarchy and show all hierarchy levels.
2. If you have the matching PDK and have set `PDK_ROOT`, launch with `klayout -l "$PDK_ROOT/ihp-sg13cmos5l/libs.tech/klayout/tech/sg13cmos5l.lyp" "$S/tt_um_edgecommit.gds"` for named layers. Otherwise use numeric layers. Locate Metal4 drawing (50/0), pin (50/2) and text (50/25).
3. Hide other layers. Follow the wide vertical stripes through the lower-left memory. Zoom in at its upper edge and restore Metal3 and vias to inspect the signal escape routes. Compare the overall dimensions with the template using the ruler.
4. For DRC failures, open **Tools → Marker Browser**, load `drc_sg13cmos5l.xml` from `P` if present, select a rule and double-click a marker. Record its coordinates and nearby shapes. Router `.lyrdb` files also open here. Fix the source or configuration and regenerate the layout so the reports and exported data remain consistent.

## 10. Run a controlled comparison

Keep the same RTL, PDK, tool revisions and period. If the original placement log shows enough room, try changing only `PL_TARGET_DENSITY_PCT` from 60 to 55 in `src/config.json` on the lab branch. Repeat sections 1–9. If placement rejects the target, record the reported minimum and return to the baseline. A lower target can ease local congestion or lengthen critical wires. Check which effect wins here.

| Record for each commit | Baseline | Experiment |
|---|---|---|
| Run link, commit, PDK and tool versions | | |
| Mapped cell area, placed utilization and routed wire length | | |
| Worst setup and hold slack with corner and endpoint | | |
| Power estimate with corner and worst rail drop | | |
| Connectivity, router markers, antenna, LVS and precheck | | |
| Gate tests and any protocol latency changes | | |

Keep the baseline if the experiment sacrifices correctness or timing. A complete review ties the archive, timing paths, rail checks, LVS, precheck and gate results to the same revision.

**Reference implementations** · [Tiny Tapeout GDS action](https://github.com/TinyTapeout/tt-gds-action/tree/ttihp27a) · [Support tools](https://github.com/TinyTapeout/tt-support-tools/tree/18d837117bb87eb958fb0bd8702b498aed1652f7) · [CMOS5L SRAM integration](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example) · [LibreLane documentation](https://librelane.readthedocs.io/)

## 11. Reproduce the SRAM correction

[An earlier 8×4 run](https://github.com/starkgit91/edgecommit-asic/actions/runs/51786724445) stopped at the final IR drop check. OpenROAD reported nine PSM-0043 shorts on Metal4 at y = 77.355–83.475 µm. The 2×2 reference supplied the stripe code. The macro's abstract has routing obstructions between its VDD! and VDDARRAY! pins. Both pins share VPWR in this design. A full-height stripe crosses the obstruction between them. Leave the final connectivity check enabled.

For the FS orientation the local vertical interval 39.085–45.205 µm transforms to the reported interval by subtracting from 3.78 + 118.78 µm. The first affected column begins at x = 3.36 + 4.26 µm. Use the original IHP macro GDS, show all hierarchy levels and isolate layer 50/0 in KLayout. Compare the gap to the LEF Metal4 OBS section. Reproduce all nine emptiness checks using the PDK installation from Lab 4.

```bash
python3 -m pip install klayout
python3 scripts/sram_abstract.py
git diff --exit-code -- src/RM_IHPSG13_1P_256x16_c2_bm_bist.lef
```

The [script](../scripts/sram_abstract.py) checks the two upstream view hashes and recursively intersects actual Metal4 shapes with each window expanded by 0.255 µm. It generates a local LEF with only nine obstruction rectangles split. Each opening is 2.81 µm wide around a 2.1 µm stripe. The PDK geometry, pin rectangles, timing libraries and original PDK files remain unchanged. Changing the SRAM revision or moving the macro requires a fresh review. Check both rails after routing, then inspect LVS and hosted precheck.

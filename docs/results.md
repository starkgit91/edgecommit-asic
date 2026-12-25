# EdgeCommit build report

Use design commit [1bd1fa1](https://github.com/starkgit91/edgecommit-asic/tree/1bd1fa181242d040b876749300ab146b4dc735a9636181a0ec81161d6afebd67) for the chip. The [archive commit](https://github.com/starkgit91/edgecommit-asic/tree/992013d0762a9ea9f190f2da8bbee06611fde166d17ee8dfbfe6bf27f2619681/evidence) adds the matching delivery. Reproduce the design by following [the five labs](start.md).

![Layout with the SRAM in the lower left](../evidence/layout.png)

## Delivery

- [GDSII layout](../evidence/tt_um_edgecommit.gds) · [matching LEF](../evidence/tt_um_edgecommit.lef) · [routed Verilog netlist](../evidence/tt_um_edgecommit.v) · [SHA-256 checksums](../evidence/SHA256SUMS)
- [Build identity](../evidence/commit_id.json) · [PDK revision](../evidence/pdk.json) · [resolved settings](../evidence/resolved.json) · [flow metrics](../evidence/stats/metrics.csv)
- [Hosted GDS run](https://github.com/starkgit91/edgecommit-asic/actions/runs/51788851830) · [extra archive check](https://github.com/starkgit91/edgecommit-asic/actions/runs/51790862419) · [RTL regression](https://github.com/starkgit91/edgecommit-asic/actions/runs/51788851746)

KLayout opened the GDS with one top cell named `tt_um_edgecommit` and one direct SRAM instance. The GDS bounding box and LEF dimensions agree at 1,724.16 × 710.64 µm. The LEF has 45 pins including power and ground. The archived GDS, LEF and netlist matched the files under `GDS_logs/runs/wokwi/final` byte for byte. The [second workflow](../.github/workflows/custom_gds.yaml) compares the same three files against the original hosted submission before repackaging.

The official [hosted precheck report](../evidence/checks/precheck/results.md) passed all ten checks including KLayout SG13CMOS5L DRC. The design was built on GitHub Actions. Choose that branch of the form and link the GDS run above. The [archived-file check](../evidence/checks/custom-precheck/results.md) also passed all ten checks on the identical GDS.

## Physical results

| Measurement | Result | Where to check |
|---|---|---|
| Target | IHP SG13CMOS5L, 8 × 4 tiles, 16.666 ns period | [Clock and I/O constraints](../evidence/checks/resolved.sdc) |
| Worst setup slack | +5.7914 ns, slow corner, ena to uio_oe[0] | [Post-route STA](../evidence/checks/summary.rpt) |
| Worst hold slack | +0.0244 ns, fast corner, register to register | [Post-route STA](../evidence/checks/summary.rpt) |
| Setup and hold TNS | 0 ns across slow, typical and fast. No cap or slew violations reported | [Timing summary](../evidence/checks/summary.rpt) |
| Mapped synthesis | 6,148 cells in the synthesis report | [Cell counts](../evidence/stats/synthesis-stats.txt) |
| Post-route area | 126,972 µm² standard cells and 28,127.1 µm² macro. Reported core utilization 12.84% | [Final metrics](../evidence/stats/metrics.csv) |
| Estimated total power | 5.112 mW at 1.20 V, 25 °C, including the macro model | [Typical power report](../evidence/checks/nom_typ_1p20V_25C-power.rpt) |
| Power grid | All shapes connected on each rail. Typical estimated worst drop 0.171 mV on VPWR and 0.186 mV on VGND | [Final IR analysis](../evidence/checks/irdrop.rpt) |
| Detailed routing and antenna | Zero final router errors and antenna violations | [Metrics](../evidence/stats/metrics.csv) |
| Netgen LVS | Circuits match uniquely. Cell internals are abstracted | [LVS comparison](../evidence/checks/lvs.netgen.rpt) |

**Timing interpretation.** The default constraints include 3.3332 ns input and output delays, 0.25 ns uncertainty, 0.15 ns clock transition and 0.006 pF external loads. The three STA corners use nominal wire extraction. The smallest hold margin is about 24 ps. Recheck after every physical change. The SPI target tests use six or more project clocks per half-cycle. At 60 MHz that gives 5 MHz SPI at the shortest tested half-cycle. Asynchronous setup margins, jitter and metastability require additional assessment.

**Power and area interpretation.** The power report uses modeled activity. We did not back-annotate a workload or provide package voltage-source positions. The IR values are estimates. The core is lightly occupied. Filler and decap cells cover otherwise empty space, so the total instance area including fill is much larger than the logic area. The tile size follows the requested contest allocation.

## Reproduction and flow changes

1. Start from the [Hardcaml sources](../rtl) and [Makefile](../Makefile). Regenerate with OCaml 4.14.2, Hardcaml v0.16.0 and Dune. The checked-in Verilog includes a combinational mux assignment normalization. The SRAM declaration is external to the generated circuit.
2. Use [gds.yaml](../.github/workflows/gds.yaml) on GitHub Actions. It fetched [ttihp27a at cb8b422](https://github.com/TinyTapeout/tt-gds-action/tree/cb8b42247b1281559588339aa31dc0229e10a273) and [support tools at 18d8371](https://github.com/TinyTapeout/tt-support-tools/tree/18d837117bb87eb958fb0bd8702b498aed1652f7). A [metadata patch](../scripts/tt_metadata.py) uses native Git to read the full SHA-256 project revision. The hosted precheck action is unchanged.
3. The build used LibreLane 3.1.0, IHP-Open-PDK e73adb4045731ddec21634146d536380057f6a26, Verilator 5.054, Yosys 0.72, Magic 8.3 revision 706 and Netgen 1.5.336. The LibreLane Docker image digest was `sha256:7ef59cbef9f3285e519f94ae394147614e0cdf10c65f0b9635d98be2860e0830`. Use the same image for its OpenROAD and extraction tools.
4. [config.json](../src/config.json), [pdn_cfg.tcl](../src/pdn_cfg.tcl), [the LibreLane plugin](../librelane_plugin_sram_pdn.py) and [the stripe script](../odb_stripes.py) use the Tiny Tapeout IHP SRAM example. The [extension log](../evidence/checks/project-extendpowerstripes.log) shows 11 power and 11 ground stripes over the memory. The 14,263 early PDN markers in the metrics precede the custom stripe step. The final IR analysis explicitly checked both nets. See [the SRAM lab](lab-physical.md) for nine GDS-verified openings in the project-local Metal4 obstruction abstract. Foundry GDS and pin shapes stayed unchanged. No manual layout edits followed hardening.
5. The example makes preliminary PDN and Magic abstract-overlap findings nonfatal. Magic DRC, inline KLayout DRC and XOR are disabled. The official hosted precheck performs its own DRC. The router logged unsupported LEF58 enclosure variants, the long-wire threshold was unset, and lint reported 144 unused-signal warnings. Keep these limitations with the results.

## Simulation and formal evidence

[Hardcaml regeneration](https://github.com/starkgit91/edgecommit-asic/actions/runs/51750366628) and [generic equivalence checks](https://github.com/starkgit91/edgecommit-asic/actions/runs/51787651565) ran on earlier revisions with unchanged functional RTL. The design passed retirement induction and three full-chip pad checks. The generic netlist comparison matches 986 feedback bits and checks outputs and SRAM interface behavior for a transition. These proofs exclude internal SRAM correctness and physical implementation transformations. See [Lab 2](lab-logic.md).

All six RTL groups passed. The [trace](../reports/edges.json) and [video](../reports/EdgeCommit.mp4) illustrate the sample threshold. At 12 clocks per bit with one SRAM grant every 24 clocks, the direct, pair and split layouts met 4, 16 and 24 of 24 tested phase deadlines. Priority pair also met 24 of 24 with a single access. Use split when the single-port schedule delays a late fetch. A direct claim of industry novelty or a universal speed advantage would need additional evidence.

The [iCE40UP5K build](https://github.com/starkgit91/edgecommit-asic/actions/runs/51750366618) reported 2,031 of 5,280 logic cells, one RAM and a 12 MHz timing pass. It uses inferred RAM and its own clock target. No board, manufactured ASIC or sensor was tested. No scan insertion, ATPG, production fault coverage or full post-route formal proof is claimed.

## Post-route checks

The six [RTL groups](../evidence/checks/rtl.xml) and six [hosted gate groups](../evidence/checks/gate.xml) passed. Compare [RTL](../evidence/checks/rtl.fst) and [gate](../evidence/checks/gate.fst) waveforms with GTKWave. The following command matched 2,208 pin observations across the two sample cuts and six offsets, including retries. The separate local [memory sweep](../scripts/sram_lab.py) passed 768 reads and 768 writes in both RTL and gate simulation. The gate simulations use the PDK's functional models with no extracted delays.

```bash
python3 scripts/compare_captures.py reports/edges.json evidence/checks/gate-edges.json
```

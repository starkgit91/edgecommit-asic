# What consumes a frame?

The first read asks for 0x94 and pauses after 25 data bits. The retry should return frame A. If the same read pauses one clock later, the retry should return B. An SPI output shift register alone cannot distinguish bits the controller has sampled from bits it could have sampled.

EdgeCommit keeps these events separate. A candidate match or a RAM read only prepares data. The chip drives a bit on the SPI launch edge. It counts the opposite edge, when the controller samples that bit. The queue advances at deselect, once per transaction, if the count meets the active threshold.

```text
  configuration port ─┬─ 32 × 16 program ── programmable I/O ──────┐
                      ├─ command rules and timing                   │
                      ├─ frames A and B ── peek ── shift ──┐        │
                      └─ reply table ── SRAM ── selector ──┴─ MISO ─┤
                                         ▲                         │
             pin capture ── ring writer ─┘                         ▼
  pins ── two registers ── edge and command decoder           pad ownership
                               │                                  │
                               └─ sample counter ── retire ──┐     ▼
                                                    FIFO head   output pins
```

The project generates one flattened circuit from [Hardcaml](../rtl). The named SRAM instance uses the IHP views provided by the PDK. [The macro integration](../src/config.json) uses the power stripe extension from the Tiny Tapeout example. The synchronous input and output path uses the project clock. SCLK is data, never an internal clock.

## Timing path

1. Two registers sample the input buses together. Edges are detected on the synchronized clock. A legal test stimulus gives MOSI setup time around each sample edge and separates CS changes from SCLK edges. A synchronizer reduces risk but cannot guarantee alignment for unrelated bus transitions.
2. After seven command samples, four programmable comparisons compute the result for each possible last bit. The last MOSI sample chooses between those results. Both sensor frames reside in local registers. The selected frame is copied into the shifter without popping it.
3. A parallel read-only lookup begins on the sixth, seventh or eighth key bit, according to the layout. On a sensor command these reads can be discarded. The 03h memory-window mode accepts a single address in the lowest 256 bytes. Window accesses take 32 request clocks.
4. The launch edge updates MISO and its enable. A missing table word sets the sticky underrun flag and suppresses the rest of that reply. After a complete reply, extra clocks do not start a second one. On deselect all temporary state clears, including each pending grant. The head and the sticky error survive until configuration or reset.

The internal selection fits one register update in the design. Board response also includes asynchronous input phase, synchronization, the next legal launch edge, the pad path and the receiving controller's setup time. A 60 MHz internal clock does not imply 16.67 ns pin-to-pin latency.

## Host port

[Board instructions](info.md) describe UI7 and the UI6 rising strobe. UI5–3 select the operation. The host uses UIO for an eight-bit input bus only while stopped. Host writes take place after input synchronization. The board loader holds each level for 20 µs at a minimum 1 MHz clock. The host must release the bus before entering run mode. A configuration byte is never interpreted as a pin instruction.

| Operation | Effect |
|---|---|
| 0 | Set address for program, register or SRAM access |
| 1 | Stage the low byte of the next word |
| 2 | Commit one instruction, using address bits 4–0, then increment |
| 3 | Commit one SRAM word and increment |
| 4 | Write one configuration byte and increment |
| 5, 6 | Show SRAM low or high byte on UO without a strobe |
| 7 | Read trace pointer with no strobe. A strobe clears the pointer |

UI6–5 select the run monitor. Data on UO is registered.

| Selector | UO[7:0] |
|---|---|
| 00 | Sequencer mailbox |
| 01 | Underrun, consumed count (2 bits), empty, commit pulse, MISO OE, valid reply, active select |
| 10 | Zero followed by the next 7-bit trace write address |
| 11 | Last complete command byte or last address byte in window mode |

The 128-word ring overwrites old samples. Each entry stores the low eight timestamp bits, UI6–0 and MISO. Read grants leave holes in time, visible in successive timestamps. The pointer wraps without a separate full flag. The trace can include an undriven MISO value. Use the status monitor separately for enable information.

## Design boundaries

- Configuration is trusted firmware. Load address zero and every reachable instruction. The sequencer cannot run after reset until word zero has been written. HALT holds the final pin state. Reset the device before changing applications to invalidate the loaded program. Program RAM and SRAM contents are not zeroized.
- The two-frame queue is a fixed stimulus source with no concurrent producer. Reset and reload to change the frames. The commit policy models ordinary reads for the [three sensor examples](profiles.md). A speculative grant has no external side effect.
- The programmable engine can implement additional pin protocols without changing the die. The SPI address lookahead and queue logic are optional specialized hardware. No CPU, external DRAM or PLL is needed.
- The comparison to [Resident Lookahead](https://github.com/parzi-val/janestreet-asic/blob/main/lead/README.md#how-lookahead-works) concerns its two-candidate packing concept. The baseline is our own implementation using the same SRAM port. Its results do not measure another entrant's chip. Byte prefetch, transactional FIFOs and programmable pin engines all have prior art.

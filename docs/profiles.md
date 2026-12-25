# EdgeCommit SPI targets

A controller can stop an SPI read at any sample edge. What should it get on the next read? The answer depends on the device. The target keeps the oldest frame available until chip select rises. A configurable count of sampled frame bits determines whether the next transaction sees that frame again or advances.

## Reproduce a read and its retry

Use Python 3.10 or newer in the repository root. The compiler and software checks use only the standard library.

```sh
python3 sw/edgecommit.py --selftest
python3 sw/edgecommit.py bmp388 --slots 24 --capture > bmp388.json
python3 sw/edgecommit.py window --layout split --slots 24 > window.json
python3 sw/schedule.py --period 12 --slots 24
```

Load the JSON `cfg` object as register index/value pairs and the `ram` array as 128 consecutive 16-bit words starting at address 0. Stop the chip in configuration mode before writing either. The `timing` object reports the compiler's service assumption and the memory layout. The controller supplies the SPI clock. Changing `--period` changes the compiler's timing calculation only. The default reply image maps keys to themselves except for 34h–37h and D0h–D1h. Supply `--table replies.bin` to use any 256-byte image.

For the BMP388 example, transfer 94h, clock eight dummy bits, then sample **25 frame bits**. Raise CS, wait 10 µs and repeat the command and dummy clocks. A full read now gives `84 11 22 33`. Restart the example and change the first cut to **26 frame bits**. The next read gives `84 A1 B2 C3`. The two traces differ by one sample. The 84h frame header counts toward the threshold. The command and dummy bits do not.

## Device policies

All three fixtures use SPI mode 3 and transmit MSB first. They emulate selected read behavior with two preloaded frames. No live producer, sensor conversion, overflow handling, register map, special frames or multi-frame bursts are modeled.

| Profile | Read command | Dummy bits | Frame bits | Consume on deselect after | Source behavior |
|---|---|---:|---:|---:|---|
| `adxl346` | B2h single byte or F2h burst | 0 | 48 | 8 samples | A one-byte read discards the remaining axis data. A full burst consumes the entire sample. |
| `bmi160` | A4h | 0 | 56 | 56 samples | Partial reads repeat the regular accelerometer frame, including its header. |
| `bmp388` | 94h | 8 | 32 | 26 samples | Two bits of the last byte suffice to discard this pressure-only data frame. |

The software checks the latest threshold consistent with every supplied observation. For ADXL346 the two device-specific cases are B2h with eight samples and F2h with 48. Thresholds 1 through 8 fit both. Eight is a design choice for other cuts. The hardware treats both commands as aliases, so ending a B2h access after one byte is the controller's responsibility. Other cut positions in the regression test the configured policy. They make no additional claims about real ADXL346 behavior.

Primary references are the [ADXL346 data sheet, pp. 14 and 20](https://www.analog.com/media/en/technical-documentation/data-sheets/ADXL346.pdf), [BMI160 §§2.5.1 and 2.5.2.3](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi160-ds000.pdf) and [BMP388 §§3.6.5, 3.6.6.2, 4.3.10 and 5.3](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp388-ds001.pdf). The 10 µs gap comes from the test vectors. ADXL346 specifies at least 5 µs between FIFO reads. Real devices also impose limits on clock frequency, bus timing and initialization.

## Configuration

The target treats each matched command as a request for one frame. Until the entire command matches, MISO stays disabled. Dummy clocks return zero. Only sample edges advance the frame-bit count. A launch followed by deselect leaves the unsampled bit out of the count. The counter saturates at frame length, so extra clocks cannot consume another frame. MISO is released after the last bit or on deselect. An empty FIFO has no output. Re-entering configuration mode rewinds the local queue.

| Register | Meaning |
|---|---|
| 0 | Bits 0 through 7 enable the target, select CPHA, select CPOL, select split packing, enable capture, give reads priority, enable the 03h window and force direct lookup, respectively. |
| 1 | Grant interval minus one, from 0 through 63. Priority mode ignores this interval. |
| 2, 22, 23, 24 | Four possible FIFO read commands, in that order. |
| 3, 4 | Frame length and commit threshold, with 1 ≤ threshold ≤ length ≤ 56. |
| 5, 6 | Dummy bits (0–15) and number of queued frames (0–2). |
| 8–14, 15–21 | First and second frames, first transmitted byte first, zero-padded on the right. |
| 26 | Low four bits enable the four corresponding command comparisons. |

In ordinary operation a command outside the enabled set selects a single SRAM byte without dummy clocks. The `table` profile disables all FIFO commands. The `window` profile accepts only `03 00 00 aa`, where `aa` is the byte index. It returns one byte without dummy clocks. Other opcodes and addresses outside 000000h–0000FFh keep MISO disabled. This is a 256-byte read window patterned after the [23LC1024 single-byte read, §2.3](https://ww1.microchip.com/downloads/en/DeviceDoc/20005142C.pdf).

## Timing and memory

Two independent calculations answer different questions.

* **Local prefix.** Suppose a body read makes the entire remaining frame available at cycle L. Bit i is due at D + iT. For a W-bit frame, the minimum local prefix is `min(W, max(0, ceil((L-D)/T)))`. At L = 18, D = 4 and T = 12 the first two deadlines are 4 and 16. The third is 28. Two bits must already be local. This calculation assumes the prefix can be staged. The present FIFO stores both entire frames locally.
* **Table packing.** A synchronous 16-bit SRAM port serves a 256-entry byte table. Direct lookup waits for the entire key. Pair lookup fetches both possible bytes after seven input bits. Split lookup fetches four high nibbles after six bits, then four low nibbles in a second read. The final key bits select the lane. Only the selected byte is driven. All forms occupy 128 words.

For keys 34h through 37h the example bytes are A7h, 31h, CFh and 58h. The split image stores `0x5c3a` at word 13 and `0x8f17` at word 77. Key 36h picks lane 2, transmitting C then F. A speculative memory read never consumes a queued frame.

At 60 MHz core and 5 MHz SPI, one bit lasts 12 core ticks. Let tick 0 be observation of the synchronized final key bit. Requests require one cycle to form. The first word must be ready by +5, one tick before the first launch. The split tail is due at +53. An unavailable word at launch sets sticky underrun and disables the rest of that reply. Relative phase is measured at the synchronized inputs.

| Layout | Request earliest | Reads | Worst allowed service per read | Model success with grants every 24 ticks |
|---|---:|---:|---:|---:|
| Direct | +1 | 1 | 4 ticks | 4/24 phases |
| Pair | −11 | 1 | 16 ticks | 16/24 phases |
| Split | −23 | 2 | 28 ticks | 24/24 phases |
| Pair with priority | −11 | 1 | 16 ticks | 24/24 phases because priority bypasses the slot restriction |

The compiler prefers pair if it meets the bound, then split. It rejects unsupported timing. Direct is a comparison mode. The larger layout family in `sw/schedule.py` is for exploration only. The 24-tick grant interval is a controlled contention experiment. It does not measure the SRAM's intrinsic latency. Split costs one extra port access per reply. Capture writes a timestamp, seven input bits and MISO into the upper 128 words on cycles without a table grant. The next capture index wraps modulo 128. Two grants therefore leave two gaps in capture.

## Verification scope

[The original 90 vectors](../test/original_vectors.csv) fix the first command, expected prefix, consume decision, quiet gap, retry command and expected frame. The independent Python model compares both reads against the CSV. Its timing sweep covers eight first deadlines, four bit periods, 65 latencies and four widths, or 8,320 cases. It also checks all 256 synthetic keys, including the D0h → 55h and D1h → AAh last-bit distinction.

[The cocotb suite](../test/spi_cases.py) uses public pins, monitor status and stopped-mode readback. It replays the vectors, sweeps additional deselect positions and tests all four SPI modes with deterministic random inputs. It also checks the 03h window, memory layouts, underrun behavior and capture ring. At 12 clocks per bit each 16-bit trial occupies 210 ticks including setup and release. Seven extra idle ticks move the next trial by exactly one position modulo 24.

These are digital checks. The 24-offset sweep varies memory arbitration. A separate pin test shifts the external SPI source across six positions within a core clock period. Board operation still requires setup and hold margin, synchronizer analysis and measurements through the pads and mux.

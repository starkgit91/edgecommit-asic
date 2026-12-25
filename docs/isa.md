# EdgeCommit pin sequencer

The sequencer executes a 32-word program loaded by the host. Each 16-bit
instruction occupies one word. The instruction store has its own read path,
so shared SRAM arbitration cannot stretch a programmed delay.

## First program

From the repository root, run the assembler and the standalone regression.

```sh
python3 sw/asm.py examples/uart_tx.asm
python3 test/pio_software.py
```

The assembler writes one hexadecimal word per line, starting at address 0.
The Python entry point is `sw.asm.assemble(source_text)`, returning a list
of integers. Assembly uses one instruction per line, optional commas,
`#` comments and case-sensitive `name:` labels. Mnemonics and pin names
are case-insensitive. Numbers accept decimal, `0x` hexadecimal and `0b`
binary. Jump targets are absolute word addresses or labels. Programs shorter
than 32 words must end in `HALT` or `JMP` and targets must be inside the
loaded image.

The [pin-level test helpers](../test/bus.py) demonstrate programming the
host port. After reset in configuration mode, load the assembled words at
address zero. Set configuration register 7 to the open-drain pin mask
(`0x0c` for the I²C examples, zero for push-pull). For a standalone
sequencer demonstration, leave the SPI target disabled. Start in run mode
with UI6 and UI5 low to observe the mailbox on UO. UI7 selects configuration
mode and cannot serve as an independent data input while running. In hardware,
release the host's UIO drivers before the sequencer takes control. Connect
only devices that tolerate the shared configuration bus, or isolate them
while loading.

Reset or leaving run mode synchronously clears PC, OUT, OE, TX, RX, loop
counter, delay counter, mailbox and the halted flag. The program store is
uninitialized at power-up and does not clear on reset. Load every reachable
word before running and reload after power loss. Writes are accepted only
when stopped and out of reset. Halted code retains the last pin values,
directions and mailbox until the sequencer stops.

## Encoding and timing

The opcode is bits 15 through 12. Unused fields encode as zero. Each normal
instruction takes one rising clock edge, including taken branches. PC advances
modulo 32. Input operations sample synchronized levels. Include the top-level
synchronizer, pad delay and external device setup time in any timing budget.
WAIT detects levels, so a short pulse between sampling edges can be lost.

| Hex | Instruction | Operand bits | Effect |
|---|---|---|---|
| 0 | `HALT` | — | Set halted and hold PC. |
| 1 | `OUT byte` | 7..0 | Replace all eight output levels. |
| 2 | `OE byte` | 7..0 | Replace all eight driver enables. One enables an output. |
| 3 | `TX byte` | 7..0 | Load the transmit shift register. |
| 4 | `COUNT n` | 7..0 | Load the single loop counter, 1 through 255. |
| 5 | `DELAY n` | 11..0 = n−1 | Spend 1 through 4096 total cycles, counting issue. |
| 6 | `LOOP target` | 4..0 | Decrement the 8-bit count, branch if the result is nonzero. |
| 7 | `JMP target` | 4..0 | Set PC unconditionally. |
| 8 | `WAIT pin level` | pin 8..5, level 9 | Hold PC until the input matches. |
| 9 | `IN pin order` | pin 8..5, order 9 | Shift one bit into RX. |
| A | `SEND mask order kind` | mask 7..0, order 8, kind 9 | Shift one TX bit out to the selected pins and fill with zero. |
| B | `BNE target` | 4..0 | Branch if RX differs from the current TX register. |
| C | `PUSH` | — | Copy RX to the one-byte mailbox, overwriting its old value. |
| D | `BR pin level target` | pin 8..5, level 9, target 4..0 | Branch if the input matches. |
| E | `STATUS byte` | 7..0 | Write the immediate byte to the mailbox. |
| F | `XOR mask bank` | mask 7..0, bank 8 | Toggle masked bits in OUT (0) or OE (1). |

Input pin numbers 0–7 correspond to `UI0`–`UI7` and 8–15 to
`UIO0`–`UIO7`. Each output mask bit selects its corresponding UIO pin,
subject to pin ownership in the top level. Level is 0 or 1. Order `MSB` (0)
shifts left and receives at bit 0. Order `LSB` (1) shifts right and receives
at bit 7. Send kind `OUT` (0) copies the selected bit into OUT under the
mask. Kind `OD` (1) writes the inverted bit into OE, driving a zero or
releasing for a one. Keep OUT low on open-drain pins and use external pull-ups.
Load COUNT before each counted loop. A raw count of zero wraps to 255 on
decrement. WAIT has no automatic timeout.

## Example programs at a 60 MHz core clock

| Program in [examples](../examples/) | Interface and behavior |
|---|---|
| `uart_tx.asm` | UIO1, one 8N1 frame containing 0x96. 521 clocks per bit gives about 115,163 baud. |
| `uart_rx.asm` | UI3, one 8N1 frame after idle. Rejects a false start, then samples near bit centers. A bad stop writes 0xff, indistinguishable from valid 0xff data. |
| `spi_mode0.asm` through `spi_mode3.asm` | UIO4 CS_n, UIO5 SCLK, UIO6 MOSI, UIO7 MISO. Controller exchanges 0x96 for one mailbox byte, MSB first. Each half-period takes 30 clocks, giving 1 MHz. |
| `i2c_100.asm`, `i2c_400.asm` | UIO2 SDA and UIO3 SCL. Address-only write probe to 7-bit address 0x50, followed by STOP. Mailbox 0 means ACK and 1 means NACK. Waits for SCL to rise after release. |
| `i2c_target.asm` | Same pins. Receives a single address byte into the mailbox and ACKs 0xa0 only. |
| [`i2c_write.asm`](i2c_write.md) | Write 0x96 to address 0x50 and branch on both acknowledgements. Requires a non-stretching peripheral. |
| `jtag_reset.asm` | UIO5 TCK, UIO6 TMS, UIO4 TDI low. Five rising edges with TMS high, then one low to enter Run-Test/Idle. |

The I²C examples assume a bus initially idle and one controller. The ideal
address-bit periods are 600 and 150 cycles with a two-stage input synchronizer.
Pull-up rise time and stretching can slow the bus. These examples omit payload
transfers, arbitration and repeated START handling. The JTAG program demonstrates
TAP reset and entry into idle only.

The [software regression](../test/pio_software.py) executes the assembled
words in an independent [cycle model](../sw/pio_model.py). It connects two
model instances over wired-AND I²C lines, tests both ACK and NACK, checks SPI
edge spacing in every mode and exercises UART and JTAG. The separate
[cocotb suite](../test/pio_cases.py) uses chip pins and adds a stretching
peripheral, unrecognized addresses and external MISO data. Neither the
ideal model nor digital RTL simulation establishes board timing or electrical
compliance.

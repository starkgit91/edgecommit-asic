# One-byte I²C write

[The 32-word write example](../examples/i2c_write.asm) addresses 0x50 for
writing and sends 0x96 if the address is acknowledged. It issues STOP after
an address NACK or after the data acknowledgment. Change the first TX to
`address << 1` and the TX immediately before `JMP byte` to the desired
payload. Use a test peripheral where this write is safe.

```sh
python3 sw/asm.py examples/i2c_write.asm
python3 test/write_software.py
```

Program it as described in the [sequencer guide](isa.md), with register
7 set to 0x0c, the SPI target disabled and UI set to 0x04 throughout run.
Use pull-ups on UIO2 (SDA) and UIO3 (SCL). Isolate the target during host
programming, release the shared data pins and allow at least 4.7 µs of
bus idle time before starting. The firmware drives START on its second
instruction. Use a single controller and a peripheral that does not stretch
the clock. The fixed timing leaves no bus arbitration or stretch handling.

At 60 MHz the normal clock period is 660 cycles (11 µs, about 90.9 kHz),
with SCL driven low for 324 cycles and released for 336. The transition
between address ACK and the first data bit adds five low cycles. Check rise
times on the physical bus, especially with high-capacitance wiring.

Both bytes share a single eight-bit loop. After each byte the program
shifts the ACK level and then a high marker from UI2 into RX. Only the
first ACK yields 1 and allows another byte. Read UO after STOP and PUSH.
Allow 225 µs from launch at 60 MHz for the longest path.

| UO | RX history in binary | Result |
|---|---|---|
| 0x03 | 11 | Address NACK, no payload sent |
| 0x05 | 0101 | Address and data ACK |
| 0x07 | 0111 | Address ACK and data NACK |

The [standalone test](../test/write_software.py) checks all three traces
with the ISA model and counts the SCL periods. The [cocotb case](../test/write_case.py)
loads the same program through the host pins and supplies a target ACK on
each selected ninth clock. Neither test models analog pull-up behavior.

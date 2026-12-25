## How it works

EdgeCommit emulates digital peripherals. It has one programmable pin sequencer and a concurrent SPI target. Both run from the project clock. A host loads instructions, device settings and reply data through the pins after reset. The chip has no nonvolatile storage.

The sequencer runs 32 writable 16-bit instructions. It can wait on input levels, time a pulse, sample and drive pins, shift in either direction, loop and branch. Programs include UART, SPI controller, I²C and JTAG sequences. The target takes over UIO0 when enabled. Reserve that pin in concurrently running programs.

The target recognizes up to four read commands. A matched read peeks at one of two local 56-bit frames. An independent counter advances only on sampled data bits. Chip-select release consumes the frame once if the count reached its programmed threshold. In the pressure-sensor example an interruption after 25 data bits makes the next read repeat the frame. A 26th data bit causes the next read to return a different frame.

An ordinary unmatched byte selects an entry in a 256-byte reply table. The lower half of a single-port IHP 256×16 SRAM stores this table. The upper half is a circular trace. SliceAhead packs four first nibbles per word so the initial lookup can start before the last two address bits arrive. A second read obtains the tails. A simpler option packs two complete replies per word.

## How to test

Use the project clock throughout. Reset with UI7 high, UI6 low and CS high, for at least six clocks. Release reset and wait six clocks. For programming, isolate peripherals on UIO and drive UI with 0x84. Only drive UIO from the host after the chip has released its pins.

Each host transfer uses UI7 high, a three-bit operation number on UI5–3, and a data byte on UIO. Hold UI6 low, high and low again for at least three clocks each. Hold operation and data stable throughout. Operation 0 loads the address. Operation 1 latches the low byte. Operations 2 and 3 combine the latched byte with the high byte on UIO and write one instruction or SRAM word. Operation 4 writes a configuration byte. Writes increment the address. To read SRAM use operation 0, then hold operation 5 for the low byte or 6 for the high byte with UI6 low. Read UO after five clocks. Strobing operation 7 resets the trace pointer.

For a quick test, load 0x1002, 0x2002, 0xe05a and 0x0000 at instruction addresses 0 through 3. Release all host UIO drivers before lowering UI7. Drive UI with 0x04. After 12 clocks UIO1 should drive high and UO should show 0x5a. The program has halted. Raising UI7 returns to configuration mode. Re-entering run mode restarts the program and rewinds the queue.

During operation, UI0, UI1 and UI2 are MOSI, SCLK and active-low CS for the target. UIO0 is MISO. Set idle SCLK for the selected SPI mode before asserting CS. Allow at least six project clocks per half-period and six clocks of inactive CS between commands. Start slowly and check the external timing on the actual board. UI6–5 select UO. Selection 0 shows the program mailbox, 1 the target status, 2 the next capture index, and 3 the last received lookup key.

At 60 MHz, the UART examples use UI3 for receive and UIO1 for transmit at approximately 115200 baud. I²C uses UIO2 for SDA and UIO3 for SCL. The SPI controller examples use UIO4–7 for CS, SCLK, MOSI and MISO in order. Use separate reset and reload cycles when switching fixtures.

## External hardware

A clock and digital host suffice for programming. An SPI controller or logic analyzer can exercise the target. Use external pull-ups for I²C and set configuration register 7 to 0x0c. Check the demo board's I/O voltage before connecting peripherals. Disconnect competing drivers during programming. Do not connect a second output to a driven pin.

# Board bring-up

Choose the EdgeCommit design on the Tiny Tapeout demo board using the shuttle's firmware. Isolate peripherals that could drive UIO during programming. Start with a stable clock at 1 MHz or higher. Unconnected inputs should have defined levels. On the host computer, create the files with

```sh
python3 sw/edgecommit.py bmp388 --slots 24 --capture > bmp388.json
python3 sw/asm.py examples/uart_tx.asm > uart.hex
```

Copy those files and [load.py](../board/load.py) to the RP2350 filesystem. In the Tiny Tapeout MicroPython console, with the project selected and `tt` available, run

```python
from load import load, read_cut
tt.clock_project_PWM(1000000)
load(tt, image="bmp388.json", idle=0x26)
read_cut(tt, 25)
hex(read_cut(tt, 32))    # expect 0x84112233
load(tt, image="bmp388.json", idle=0x26)
read_cut(tt, 26)
hex(read_cut(tt, 32))    # expect 0x84a1b2c3
```

The loader checks all 128 reply words over the host bus. The script bit-bangs mode 3 slowly and uses the RP2350 to sample MISO. It is a bring-up test, not a frequency measurement. Confirm the firmware API for the shipped board before use. Do not connect a second SPI controller while the RP2350 drives UI.

For UART, set the core to 60 MHz only after verifying clock constraints and board timing. Attach an input-only analyzer to UIO1. Run `load(tt, program="uart.hex")`. Decode one 8N1 character at 115200 baud. To test both functions together use both image and program arguments and `idle=0x26`. The target then owns UIO0, and the independent microcode drives UIO1. For I²C isolate host writes from the peer, connect pull-ups, and set `od_mask=12`. Use a high-impedance bus switch or equivalent isolation if sharing with an external driver.

For FPGA synthesis, `make fpga` uses a synchronous inferred memory. The FPGA workflow targets the Tiny Tapeout ICE40UP5K simulation board at its own clock. Timing loops such as UART must be rescaled when the core frequency differs from 60 MHz. The FPGA model depends on the ASIC tying the mask high and BIST low.

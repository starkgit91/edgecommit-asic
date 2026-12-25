"""MicroPython host for the Tiny Tapeout RP2350 demo board.

Select the project and start a stable clock before calling load. Isolate any
external UIO drivers until it returns. See docs/info.md for the full protocol.
"""
import time


def load(tt, image=None, program=None, od_mask=0, idle=4):
    """Load precompiled profile JSON and/or one hex instruction per line.

    idle is the seven-bit UI value to drive on leaving configuration.
    Hold CS high while entering run. The host releases all UIO before run.
    """
    import json
    if not 0 <= idle < 128 or not 0 <= od_mask <= 255:
        raise ValueError("invalid pin value")
    if image:
        with open(image) as f:
            data = json.load(f)
    else:
        data = {"cfg": {}, "ram": []}
    if program:
        with open(program) as f:
            words = [int(line, 16) for line in f if line.strip()]
    else:
        words = []
    if len(words) > 32 or (program and not words) or len(data["ram"]) > 128:
        raise ValueError("wrong image size")
    if any(not 0 <= w <= 65535 for w in words + data["ram"]):
        raise ValueError("bad word")
    config = [(int(a), int(b)) for a, b in data["cfg"].items()]
    if any(not 0 <= a <= 26 or not 0 <= b <= 255 for a, b in config):
        raise ValueError("bad register")
    if dict(config).get(0, 0) & 1 and not idle & 4:
        raise ValueError("start with CS high")
    # 20 us exceeds three clocks at a minimum 1 MHz running core.
    def pause():
        time.sleep_us(20)
    def cmd(op, byte):
        control = 0x84 | (op << 3)
        tt.ui_in.value = control
        tt.uio_in.value = byte
        pause()
        tt.ui_in.value = control | 0x40
        pause()
        tt.ui_in.value = control
        pause()

    tt.uio_oe_pico.value = 0
    tt.ui_in.value = 0x84
    tt.reset_project(True)
    pause()
    tt.reset_project(False)
    pause()
    tt.uio_oe_pico.value = 255
    try:
        for op, values in ((2, words), (3, data["ram"])):
            cmd(0, 0)
            for word in values:
                cmd(1, word & 255)
                cmd(op, word >> 8)
        for addr, value in config + [(7, od_mask)]:
            cmd(0, addr)
            cmd(4, value)
        for addr, word in enumerate(data["ram"]):
            cmd(0, addr)
            tt.ui_in.value = 0xAC
            pause()
            lo = int(tt.uo_out.value)
            tt.ui_in.value = 0xB4
            pause()
            hi = int(tt.uo_out.value)
            if (hi << 8 | lo) != word:
                raise ValueError("SRAM readback failed at word %d" % addr)
    finally:
        tt.uio_oe_pico.value = 0
    pause()
    tt.ui_in.value = idle
    pause()


def read_cut(tt, n):
    """Slow mode-3 BMP388 fixture. Report data without command/dummy bits."""
    if not 0 <= n <= 32:
        raise ValueError("invalid frame cut")
    def write(value):
        tt.ui_in.value = value
        time.sleep_us(20)
    write(0x26)
    write(0x22)
    result = 0
    for i in range(16+n):
        bit = (0x94 >> (7-i)) & 1 if i < 8 else 0
        write(0x20 | bit)
        if i >= 16:
            result = (result << 1) | (int(tt.uio_out.value) & 1)
        write(0x22 | bit)
    write(0x26)
    return result

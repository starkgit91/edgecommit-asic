"""Pin-level checks for every program, using only the public host interface."""
import sys
from pathlib import Path

from bus import cfg, cycles, load_program, reset, start

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sw.asm import assemble


async def launch(dut, example, ui=4, uio=0, od=0):
    await reset(dut)
    words = assemble((ROOT / "examples" / (example + ".asm")).read_text())
    await load_program(dut, words)
    await cfg(dut, 7, od)
    await start(dut, ui=ui, uio=uio)


def out(dut):
    return int(dut.uio_out.value)


def oe(dut):
    return int(dut.uio_oe.value)


async def uart(dut):
    await launch(dut, "uart_tx")
    await cycles(dut, 10)
    assert oe(dut) & 2 and out(dut) & 2
    for _ in range(550):
        if not out(dut) & 2:
            break
        await cycles(dut, 1)
    assert not out(dut) & 2
    await cycles(dut, 260)
    for bit in [0] + [(0x96 >> i) & 1 for i in range(8)] + [1]:
        assert (out(dut) >> 1) & 1 == bit
        await cycles(dut, 521)

    for stop in (0, 1):
        await launch(dut, "uart_rx", ui=12)
        await cycles(dut, 25)
        # Too-short start pulse must not become data.
        dut.ui_in.value = 4
        await cycles(dut, 90)
        dut.ui_in.value = 12
        await cycles(dut, 550)
        for bit in [0] + [(0x6D >> i) & 1 for i in range(8)] + [stop]:
            dut.ui_in.value = 4 | bit << 3
            await cycles(dut, 521)
        assert int(dut.uo_out.value) == (0x6D if stop else 0xFF)


async def spi(dut, mode):
    cpol, cpha = divmod(mode, 2)
    reply = 0x43
    await launch(dut, f"spi_mode{mode}", uio=reply & 128)
    await cycles(dut, 8)
    assert oe(dut) & 0xF0 == 0x70
    assert out(dut) & 0x30 == 0x10 | cpol << 5
    prev, edges, data = cpol, [], []
    for tick in range(650):
        await cycles(dut, 1)
        value = out(dut)
        if value & 16:
            if edges:
                break
            continue
        clk = (value >> 5) & 1
        if clk != prev:
            edges.append(tick)
            if clk == (1 ^ cpol ^ cpha):
                data.append((value >> 6) & 1)
            elif len(data) < 8:
                dut.uio_in.value = (reply << len(data)) & 128
            prev = clk
    assert len(edges) == 16 and out(dut) & 16
    assert all(b - a == 30 for a, b in zip(edges, edges[1:]))
    assert data == [(0x96 >> i) & 1 for i in reversed(range(8))]
    await cycles(dut, 5)
    assert int(dut.uo_out.value) == reply


async def controller(dut, speed, ack):
    # Resolve both wired-AND lines using OE, external pull-ups and a
    # peripheral that ACKs on the ninth clock. Optionally stretch bit 3.
    await launch(dut, f"i2c_{speed}", uio=12, od=12)
    scl, sda, falls, rises, bits = 1, 1, 0, [], []
    stretch = 23 if ack else 0
    started = stopped = False
    for tick in range(8000):
        await cycles(dut, 1)
        enable = oe(dut) & 12
        assert not out(dut) & enable
        hold = falls == 3 and not enable & 8 and stretch > 0
        if hold:
            stretch -= 1
        line = (~enable & 12) & ~(8 if hold else 0) & ~(4 if ack and falls == 9 else 0)
        dut.uio_in.value = line
        new_scl, new_sda = line >> 3, (line >> 2) & 1
        if scl and new_scl and new_sda != sda:
            if new_sda:
                stopped = True
                break
            assert not started
            started = True
        if scl and not new_scl:
            falls += 1
        if not scl and new_scl:
            rises.append(tick)
            bits.append(new_sda)
        scl, sda = new_scl, new_sda
    assert started and stopped and falls == 10 and stretch == 0
    assert bits == [1, 0, 1, 0, 0, 0, 0, 0, int(not ack), 0]
    # The initial eight SCL periods include any synchronizer and stretch time.
    nominal = 60000 // speed
    for i in range(8):
        period = rises[i + 1] - rises[i]
        expected = nominal + (23 if ack and i == 1 else 0)
        assert expected - 1 <= period <= expected + 3, (speed, i, period)
    await cycles(dut, 6)
    assert int(dut.uo_out.value) == int(not ack)


async def target(dut, address):
    await launch(dut, "i2c_target", uio=12, od=12)
    await cycles(dut, 15)
    dut.uio_in.value = 8
    await cycles(dut, 50)
    for i in reversed(range(8)):
        bit = ((address >> i) & 1) << 2
        dut.uio_in.value = bit
        await cycles(dut, 82)
        dut.uio_in.value = 8 | bit
        await cycles(dut, 68)
        assert not oe(dut) & 12
    dut.uio_in.value = 4
    await cycles(dut, 82)
    ack = address == 0xA0
    assert oe(dut) & 12 == (4 if ack else 0)
    assert int(dut.uo_out.value) == address
    dut.uio_in.value = 8 if ack else 12
    await cycles(dut, 68)
    assert oe(dut) & 12 == (4 if ack else 0)
    dut.uio_in.value = 0
    await cycles(dut, 30)
    assert not oe(dut) & 12


async def jtag(dut):
    await launch(dut, "jtag_reset")
    prev, tms = 0, []
    for _ in range(450):
        await cycles(dut, 1)
        clk = out(dut) & 32
        if clk and not prev:
            assert oe(dut) & 0x70 == 0x70
            tms.append((out(dut) >> 6) & 1)
        prev = clk
    assert tms == [1, 1, 1, 1, 1, 0]


async def run_pio(dut):
    await uart(dut)
    for mode in range(4):
        await spi(dut, mode)
    for speed in (100, 400):
        for ack in (True, False):
            await controller(dut, speed, ack)
    for address in (0xA0, 0xA2, 0xA1):
        await target(dut, address)
    await jtag(dut)

"""Capture two real, independent retry traces over the chip interface."""
import json
from pathlib import Path
from cocotb.triggers import Timer
from cocotb.utils import get_sim_time
from bus import cycles, config_mode
from spi_cases import configure, idle, miso, PROFILES, Target
from sw.edgecommit import bits


async def trace(dut, cut, offset):
    profile = PROFILES["bmp388"]
    await configure(dut, profile)
    oracle = Target(profile)
    history = []
    base = get_sim_time(unit="ps")
    async def drive(pins, ticks):
        dut.ui_in.value = pins
        await Timer(1,unit="ps")
        history.append([int(get_sim_time(unit="ps") - base), pins & 7,
                        miso(dut), int(dut.uo_out.value)])
        await Timer(ticks * 16666 - 1,unit="ps")
    await Timer(offset, unit="ps")
    for n in (cut, 32):
        await drive(0x22, 6)
        samples = []
        for bit in bits(b"\x94") + (0,)*(8+n):
            await drive(0x20 | bit, 6)
            samples.append(miso(dut))
            await drive(0x22 | bit, 6)
        await drive(idle(3), 610)
        assert tuple(samples) == oracle.transact(b"\x94", n+16)
        assert ((int(dut.uo_out.value) >> 5) & 3) == oracle.consumed
        assert miso(dut) is None
    await drive(idle(3), 6)
    await cycles(dut, 2)
    return {"cut":cut, "offset_ps":offset,
            "retry":"".join(map(str,samples[16:])), "edges":history}


async def run_evidence(dut):
    # Vary phase relative to a 16,666 ps clock. Avoid driving exactly on its edge.
    rows = [await trace(dut, cut, offset)
            for offset in (100, 4000, 8200, 8500, 12100, 16500)
            for cut in (25,26)]
    dest = Path("output")
    dest.mkdir(exist_ok=True)
    (dest / "edges.json").write_text(json.dumps(rows, separators=(",",":")))
    dut._log.info("Captured %d interrupted reads with retry across six input phases",len(rows))
    await config_mode(dut)

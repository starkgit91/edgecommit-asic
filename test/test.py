import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cocotb
from cocotb.clock import Clock
from bus import reset, write_mem, read_mem

def clock(dut):
    cocotb.start_soon(Clock(dut.clk,16666,unit="ps").start())

@cocotb.test()
async def loader(dut):
    clock(dut)
    await reset(dut)
    for addr in [0,1,63,64,127,128,254,255]:
        await write_mem(dut,addr,addr*257 ^ 0x5ac3)
    for addr in reversed([0,1,63,64,127,128,254,255]):
        assert await read_mem(dut,addr)==(addr*257 ^ 0x5ac3)

@cocotb.test()
async def protocols(dut):
    from pio_cases import run_pio
    clock(dut)
    await run_pio(dut)

@cocotb.test()
async def transactions(dut):
    from spi_cases import run_spi
    clock(dut)
    await run_spi(dut)

@cocotb.test()
async def board_image(dut):
    from board_cases import loader_replay
    clock(dut)
    await loader_replay(dut)

@cocotb.test()
async def input_phase(dut):
    from evidence import run_evidence
    clock(dut)
    await run_evidence(dut)

@cocotb.test()
async def address_and_write(dut):
    from write_case import run_write
    clock(dut)
    await run_write(dut)

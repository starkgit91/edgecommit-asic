"""Host-driven memory exercise. Destructive to the simulated SRAM contents."""
import cocotb
from cocotb.clock import Clock
from bus import reset, write_mem, read_mem


@cocotb.test()
async def memory_sweep(dut):
    cocotb.start_soon(Clock(dut.clk, 16666, unit="ps").start())
    await reset(dut)
    for address in range(256):
        await write_mem(dut, address, 0)
    for expected, replacement, addresses in [
        (0, 65535, range(256)),
        (65535, 0, reversed(range(256))),
        (0, None, range(256)),
    ]:
        for address in addresses:
            word = await read_mem(dut, address)
            assert word == expected, f"address {address:02X}, expected {expected:04X}, got {word:04X}, XOR {word^expected:04X}"
            if replacement is not None:
                await write_mem(dut, address, replacement)
    dut._log.info("256 words, 768 host reads and 768 host writes passed")

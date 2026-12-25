"""SPI wire tests. Observe only public pins, host readback and the monitor bus."""
from dataclasses import replace
from random import Random

from bus import cfg, config_mode, cycles, read_mem, reset, start, write_mem
from sw.edgecommit import EXAMPLE, PROFILES, Target, bits, compile_profile, vectors


def miso(dut):
    if int(dut.uio_oe.value) & 1:
        return int(dut.uio_out.value) & 1
    return None


def idle(mode):
    return 0x24 | (mode & 2)  # monitor status, CS high, SCLK at CPOL


async def configure(dut, profile, table=EXAMPLE, load=False, **options):
    image = compile_profile(profile, table, **options)
    await reset(dut)
    if load:
        for addr, word in enumerate(image["ram"]):
            await write_mem(dut, addr, word)
    for index, value in image["cfg"].items():
        await cfg(dut, index, value)
    await start(dut, ui=idle(profile.mode))
    await cycles(dut, 6)
    assert miso(dut) is None


async def exchange(dut, mode, request, samples, half=6):
    """One CS-low interval, counting sample edges including the command."""
    low = idle(mode) ^ 4
    drive = low ^ ((mode & 1) << 1)
    dut.ui_in.value = low
    await cycles(dut, half)
    before = (int(dut.uo_out.value) >> 5) & 3
    result = []
    tx = bits(request)
    for i in range(samples):
        pins = drive | (tx[i] if i < len(tx) else 0)
        dut.ui_in.value = pins
        await cycles(dut, half)
        result.append(miso(dut))  # controller samples just before changing SCLK
        dut.ui_in.value = pins ^ 2
        await cycles(dut, half)
    dut.ui_in.value = low
    await cycles(dut, half)
    # The queue is reserved even if we have already passed the threshold.
    assert (int(dut.uo_out.value) >> 5) & 3 == before, "early commit"
    dut.ui_in.value = idle(mode)
    await cycles(dut, half)
    assert miso(dut) is None, "MISO still driven while deselected"
    return tuple(result)


async def checked(dut, target, request, samples, half=6):
    expected = target.transact(request, samples)
    actual = await exchange(dut, target.profile.mode, request, samples, half)
    note = (target.profile.name, target.profile.mode, request.hex(), samples)
    assert actual == expected, (note, actual, expected)
    status = int(dut.uo_out.value)
    assert (status >> 5) & 3 == target.consumed, (note, hex(status))
    assert not status & 0x80, ("unexpected underrun", note, hex(status))
    return actual


async def bmp_boundary(dut):
    for mode in (3, 0):
        profile = replace(PROFILES["bmp388"], mode=mode)
        await configure(dut, profile)
        target = Target(profile)
        for cut in (25, 26, 32, 32):
            await checked(dut, target, b"\x94", 16 + cut)


async def rewind(dut, mode):
    # A stop/run cycle resets FIFO state without reloading the image.
    await config_mode(dut)
    await start(dut, ui=idle(mode))
    await cycles(dut, 6)


async def original_traces(dut):
    rows = vectors()
    assert len(rows) == 90
    previous = None
    for row in rows:
        p = PROFILES[row["profile"].lower()]
        if previous == p:
            await rewind(dut, p.mode)
        else:
            await configure(dut, p)
        previous = p
        target = Target(p)
        n = int(row["frame_bits_sampled"])
        overhead = 8 + int(row["dummy_bits_per_read"])
        cmd = bytes([int(row["first_cmd"], 16)])
        first = await checked(dut, target, cmd, overhead + n)
        assert first[overhead:] == tuple(map(int, row["first_frame_prefix"][5:]))
        assert target.consumed == int(row["consume_at_end"])
        await cycles(dut, 60 * int(row["test_gap_us"]))
        retry = bytes([int(row["retry_cmd"], 16)])
        second = await checked(dut, target, retry, overhead + p.length)
        assert second[overhead:] == bits(bytes.fromhex(row["expected_retry_hex"][2:]))
    dut._log.info("Replayed %d original mode-3 traces and their retry bytes", len(rows))


async def profile_cuts(dut):
    # Extend beyond the data sheet scope to test our configured cut policy.
    for name in ("adxl346", "bmi160", "bmp388"):
        p = PROFILES[name]
        await configure(dut, p)
        cmd = bytes([p.commands[0]])
        total = 8 + p.dummy + p.length
        for samples in range(total+2):
            await rewind(dut, p.mode)
            target = Target(p)
            await checked(dut, target, cmd, samples)
            await checked(dut, target, cmd, total)
        dut._log.info("%s checked CS cuts 0..%d and retries", name, total+1)


async def random_modes(dut):
    rng = Random(0xE6E)
    for mode in range(4):
        p = replace(PROFILES["bmp388"], mode=mode, commands=(0x94, 0x91, 0x90, 0x95))
        table = bytes(rng.randrange(256) for _ in range(256))
        await configure(dut, p, table, load=True, layout=("pair", "split")[mode % 2])
        target = Target(p, table)
        for _ in range(32):
            if target.consumed == 2:
                await rewind(dut, mode)
                target = Target(p, table)
            command = rng.choice((*p.commands, rng.randrange(256), rng.randrange(256)))
            n = rng.randrange(52) if command in p.commands else 16
            await cycles(dut, rng.randrange(10))
            await checked(dut, target, bytes([command]), n, half=rng.randint(6, 9))
        dut._log.info("SPI mode %d randomized FIFO/table transactions passed", mode)


async def table_and_window(dut):
    p = PROFILES["table"]
    await configure(dut, p, load=True, layout="split", slots=24)
    target = Target(p)
    for key in range(256):
        await checked(dut, target, bytes([key]), 16)
    p = PROFILES["window"]
    await configure(dut, p, load=True, layout="split", slots=24)
    target = Target(p)
    for request in ("03000000", "03000034", "030000ff", "03000100",
                    "03010034", "03ffffff", "02000034", "03000036"):
        await checked(dut, target, bytes.fromhex(request), 41)
    # Abort during prefetch, before the first reply sample and mid-reply.
    for n in (30, 31, 32, 35):
        await checked(dut, target, bytes.fromhex("03000035"), n)
        await checked(dut, target, bytes.fromhex("03000037"), 40)


async def suffix_selection(dut):
    # The prefix cannot distinguish D0 (FIFO) from D1 (table). A seven-bit
    # request or the table suffix must leave the reserved first frame intact.
    p = replace(PROFILES["bmi160"], commands=(0xD0,))
    await configure(dut, p, load=True, layout="split", slots=24)
    target = Target(p)
    for cmd, clocks in ((0xD0, 7), (0xD1, 16), (0xD0, 63), (0xD1, 16),
                        (0xD0, 64), (0xD0, 64), (0xD0, 64), (0xD1, 16)):
        await checked(dut, target, bytes([cmd]), clocks)


async def phase_sweep(dut):
    # Each exchange takes 16*12 + 18 cycles. Seven extra cycles shift the next
    # request by one modulo 24. Do not reset or reload between trials.
    p = PROFILES["table"]
    for layout, priority, expected in (("pair", False, 16), ("split", False, 24),
                                       ("direct", False, 4), ("pair", True, 24)):
        await configure(dut, p, load=True, layout=layout, capture=True,
                        priority=priority, slots=24, unsafe=True)
        successes = 0
        for trial in range(24):
            request = bytes([0x34 + trial % 4])
            actual = await exchange(dut, p.mode, request, 16)
            if actual == Target(p).transact(request, 16):
                successes += 1
            else:
                assert actual == (None,) * 16, (layout, trial, actual)
                assert int(dut.uo_out.value) & 0x80, (layout, trial, "no underrun")
            await cycles(dut, 7)
        dut._log.info("layout=%s priority=%s on time %d/24", layout, priority, successes)
        assert successes == expected, (layout, successes, expected)


async def capture_ring(dut):
    p = PROFILES["table"]
    await configure(dut, p, load=True, layout="split", capture=True, slots=24)
    dut.ui_in.value = 0x44  # monitor next capture address, keep CS high
    await cycles(dut, 160)
    first = int(dut.uo_out.value)
    await cycles(dut, 137)
    assert int(dut.uo_out.value) == (first+137) % 128
    await checked(dut, Target(p), b"\x36", 16)
    dut.ui_in.value = 0x44
    await cycles(dut, 160)
    # Two reads occupy the port during the 210-tick transaction.
    assert int(dut.uo_out.value) == (first+137+210-2+160) % 128
    await config_mode(dut)
    ring = [await read_mem(dut, i) for i in range(128, 256)]
    assert all((word >> 1) & 127 == 0x44 for word in ring)
    # At any rotation a full idle ring contains 127 consecutive timestamp
    # increments. Only the transition from the newest entry to the oldest wraps.
    stamps = [word >> 8 for word in ring]
    assert sum((x-y) % 256 == 1 for x, y in zip(stamps, stamps[-1:]+stamps[:-1])) == 127


async def run_spi(dut):
    await bmp_boundary(dut)
    await launched_only(dut)
    await original_traces(dut)
    await profile_cuts(dut)
    await random_modes(dut)
    await table_and_window(dut)
    await suffix_selection(dut)
    await phase_sweep(dut)
    await capture_ring(dut)


async def launched_only(dut):
    """A deselect between the 26th launch and sample must keep frame A."""
    profile = PROFILES["bmp388"]
    await configure(dut, profile)
    dut.ui_in.value = 0x22
    await cycles(dut, 6)
    for b in bits(b"\x94") + (0,) * (8+25):
        dut.ui_in.value = 0x20 | b
        await cycles(dut, 6)
        dut.ui_in.value = 0x22 | b
        await cycles(dut, 6)
    dut.ui_in.value = 0x20
    await cycles(dut, 6)
    assert miso(dut) == bits(bytes.fromhex("84112233"))[25]
    dut.ui_in.value = 0x24  # deselect while SCLK is still low
    await cycles(dut, 6)
    assert miso(dut) is None
    assert int(dut.uo_out.value) & 0x60 == 0
    dut.ui_in.value = idle(3)
    await cycles(dut, 6)
    reply = await exchange(dut, 3, b"\x94", 48)
    assert reply[16:] == bits(bytes.fromhex("84112233"))

"""I2C write tested through chip pins, including both NACK exit paths."""
from bus import cycles
from pio_cases import launch, oe, out


async def run_write(dut):
    for acks, expected in [([0], 3), ([1, 1], 5), ([1, 0], 7)]:
        await launch(dut, "i2c_write", ui=4, uio=12, od=12)
        bus, target_low, started = 12, False, False
        falls, last_fall, last_rise = 0, None, None
        stream = []
        for tick in range(13500):
            await cycles(dut, 1)
            enable = oe(dut)
            assert enable & ~12 == 0 and not out(dut) & enable
            if last_fall is not None and tick - last_fall == 24:
                target_low = falls in (9, 18) and acks[falls // 9 - 1]
            now = 12 & ~enable & ~(4 if target_low else 0)
            dut.uio_in.value = now
            if now & bus & 8 and (now ^ bus) & 4:
                if now & 4:
                    assert started and last_rise is not None and tick - last_rise >= 240
                    break
                assert not started
                started = True
            if bus & 8 and not now & 8:
                falls += 1
                last_fall = tick
            if now & 8 and not bus & 8:
                assert started and tick - last_fall >= 282
                assert last_rise is None or tick - last_rise >= 600
                last_rise = tick
                if falls in (9, 18):
                    assert not enable & 4
                stream.append((now >> 2) & 1)
            bus = now
        else:
            raise AssertionError(f"missing STOP for ACK pattern {acks}")
        reference = []
        for byte, ack in zip([0xA0, 0x96], acks):
            reference += [(byte >> i) & 1 for i in reversed(range(8))] + [1 - ack]
        assert stream == reference + [0]  # final SCL release precedes STOP
        await cycles(dut, 10)
        assert oe(dut) == 0 and int(dut.uo_out.value) == expected

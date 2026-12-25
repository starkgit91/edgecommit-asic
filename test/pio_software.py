"""Standalone firmware regression. Run with python3 test/pio_software.py."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sw.asm import assemble
from sw.pio_model import Engine


def load(name):
    return Engine(assemble((ROOT / "examples" / (name + ".asm")).read_text()))


class Assembler(unittest.TestCase):
    def test_encoding(self):
        words = assemble("""start: WAIT UIO7 1
                          IN UI3 LSB
                          SEND 0x04 MSB OD
                          DELAY 4096
                          BR UI3 0 start
                          HALT""")
        self.assertEqual(words, [0x83E0, 0x9260, 0xA204, 0x5FFF, 0xD060, 0])

    def test_bad_source(self):
        for source in ["", "OUT 0", "JMP 1", "JMP missing", "DELAY 0\nHALT",
                       "TX 256\nHALT", "COUNT 0\nHALT", "WAIT UI8 0\nHALT",
                       "SEND 4 MSB IN\nHALT", "HALT\n" * 33, "a: HALT\na: HALT"]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                assemble(source)


class Firmware(unittest.TestCase):
    def test_looping_waveform(self):
        engine = Engine(assemble("start: OUT 2\nOE 2\nOUT 0\nJMP start"))
        self.assertEqual([engine.step()[0] for _ in range(8)], [2, 2, 0, 0] * 2)

    def test_uart_tx(self):
        engine = load("uart_tx")
        samples = [engine.step()[0] for _ in range(6000)]
        first = samples.index(0, 10)
        self.assertEqual(samples[first:first+5210:521], [0, 0, 2, 2, 0, 2, 0, 0, 2, 2])


    def test_uart_rx(self):
        for stop, expected in [(1, 0x53), (0, 0xFF)]:
            engine = load("uart_rx")
            for bit in [1, 0, 1, 1, 0, 0, 1, 0, 1, 0, stop]:
                for _ in range(520):
                    _, _, mailbox = engine.step(ui=bit << 3)
            self.assertEqual(mailbox, expected)


    def test_spi_controller(self):
        for mode in range(4):
            engine = load(f"spi_mode{mode}")
            prev, edges, samples = mode >> 1, [], []
            for t in range(700):
                value, oe, mailbox = engine.step(uio=128)
                if oe == 0x70 and not value & 16:
                    level = (value >> 5) & 1
                    if level != prev:
                        if len(edges) % 2 == mode % 2:
                            samples.append((value >> 6) & 1)
                        edges.append(t)
                        prev = level
            self.assertEqual(samples, [1, 0, 0, 1, 0, 1, 1, 0])
            self.assertEqual(edges, list(range(edges[0], edges[0] + 480, 30)))
            self.assertEqual(mailbox, 0xff)
            self.assertEqual(value & 0x30, 16 | (mode >> 1) << 5)

    def test_jtag(self):
        engine = load("jtag_reset")
        prev, samples = 0, []
        for _ in range(450):
            value, _, _ = engine.step()
            if value & 32 and not prev:
                samples.append(value >> 6)
            prev = value & 32
        self.assertEqual(samples, [1, 1, 1, 1, 1, 0])


    def test_i2c_link(self):
        for speed in (100, 400):
            for connected in (True, False):
                controller, target = load(f"i2c_{speed}"), load("i2c_target")
                bus, edges = 12, []
                for t in range(7500):
                    cout, coe, ack = controller.step(uio=bus)
                    tout, toe, addr = target.step(uio=bus)
                    self.assertFalse((cout & coe) | (tout & toe))
                    new = 12 & ~(coe | (toe if connected else 0))
                    if new & 8 and not bus & 8:
                        edges.append(t)
                    bus = new
                self.assertEqual((bus, addr, ack), (12, 0xA0, int(not connected)))
                self.assertEqual(len(edges), 10)
                self.assertEqual(edges[8] - edges[0], 8 * (60000 // speed))


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Wire-level regression for the single-byte write firmware. No simulator needed."""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sw.asm import assemble
from sw.pio_model import Engine


class WriteFirmware(unittest.TestCase):
    def test_write(self):
        words = assemble((ROOT / "examples/i2c_write.asm").read_text())
        self.assertLessEqual(len(words), 32)
        for acks, code in [((False,), 3), ((True, True), 5), ((True, False), 7)]:
            with self.subTest(acks=acks):
                engine = Engine(words)
                bus, target_low = 12, False
                rises, falls, samples, events = [], [], [], []
                for tick in range(13500):
                    out, oe, mailbox = engine.step(ui=4, uio=bus)
                    self.assertFalse(out & oe)
                    if falls and tick == falls[-1] + 24:
                        target_low = len(falls) in (9, 18) and acks[len(falls) // 9 - 1]
                    now = 12 & ~oe & ~(4 if target_low else 0)
                    if bus & 8 and now & 8 and now != bus:
                        events.append(("stop" if now & 4 else "start", tick))
                    if bus & 8 and not now & 8:
                        falls.append(tick)
                    if not bus & 8 and now & 8:
                        rises.append(tick)
                        samples.append((now >> 2) & 1)
                        if len(rises) % 9 == 0:
                            self.assertFalse(oe & 4)
                    bus = now
                self.assertEqual([name for name, _ in events], ["start", "stop"])
                self.assertEqual((bus, oe, mailbox), (12, 0, code))
                self.assertEqual(len(samples), 9 * len(acks) + 1)
                self.assertEqual(samples[:8], [1, 0, 1, 0, 0, 0, 0, 0])
                if len(acks) == 2:
                    self.assertEqual(samples[9:17], [1, 0, 0, 1, 0, 1, 1, 0])
                self.assertEqual(samples[8::9], [int(not ack) for ack in acks])
                self.assertEqual(samples[-1], 0)
                self.assertEqual(len(falls), len(rises))
                self.assertGreaterEqual(falls[0] - events[0][1], 240)
                self.assertGreaterEqual(events[1][1] - rises[-1], 240)
                self.assertTrue(all(y - x >= 282 for x, y in zip(falls, rises)))
                self.assertTrue(all(y - x >= 240 for x, y in zip(rises, falls[1:])))
                periods = [b - a for a, b in zip(rises, rises[1:])]
                self.assertEqual(periods, [665 if i == 8 and len(acks) == 2 else 660
                                           for i in range(9 * len(acks))])


if __name__ == "__main__":
    unittest.main(verbosity=2)

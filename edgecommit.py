#!/usr/bin/env python3
"""EdgeCommit | executable research sketch, Python 3.9+, no packages.

Run: python3 edgecommit.py --csv vectors.csv
     python3 edgecommit.py --deadline 4 --spacing 12 --latency 18
No hardware, simulator or network required. This checks a *logical* read
interface, not SPI pad timing, synchronization, voltage or full device models.

Sources (selected behaviours only):
ADI ADXL346 Rev C pp.14,20   https://www.analog.com/media/en/technical-documentation/data-sheets/adxl346.pdf
Bosch BMI160 sec.2.5,3.2.2   https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi160-ds000.pdf
Bosch BMP388 sec.3.6,5.3    https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp388-ds001.pdf

Pre-seed two distinct frames A and B. Send a first read, release CS after n
sampled *frame* bits, then issue a new read. Count the frame header, exclude
command and dummy clocks. No overflow, special frames, producer activity,
overread or bursts across multiple frames. The ADXL subset checks exactly
the single-byte and full-sample transactions. Do not treat undefined cuts
as a data-sheet guarantee. Modes, commands and minimum test delays in the
CSV are stimulus hints, not an implementation of the physical SPI layer.
"""
import argparse
import csv
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    name: str
    frames: tuple
    command: int
    dummy_bits: int
    cuts: tuple
    min_gap_us: int = 10  # conservative test setting, not a device specification

    @property
    def width(self):
        return len(self.frames[0]) * 8

    def request(self, n):
        # 0x32 | R for single byte, add MB for a multibyte burst.
        return 0xB2 if self.name == "ADXL346" and n == 8 else self.command


def pair(a, b):
    return bytes.fromhex(a), bytes.fromhex(b)


PROFILES = (
    Profile("ADXL346", pair("11 22 33 44 55 66", "A1 B2 C3 D4 E5 F6"),
            0xF2, 0, (8, 48)),
    Profile("BMI160", pair("84 11 22 33 44 55 66", "84 A1 B2 C3 D4 E5 F6"),
            0xA4, 0, tuple(range(1, 57))),
    Profile("BMP388", pair("84 11 22 33", "84 A1 B2 C3"),
            0x94, 8, tuple(range(1, 33))),
)


def bits(data):
    return "".join(format(x, "08b") for x in data)


def reference_consumes(p, n):
    """Transaction-level oracle, independent of the incremental bit counter."""
    if n not in p.cuts:
        raise ValueError("outside the selected profile")
    if p.name == "ADXL346":
        return True  # CS ends one byte or the entire sample
    if p.name == "BMI160":
        return n == len(p.frames[0]) * 8
    if p.name == "BMP388":
        byte_count, tail = divmod(n, 8)
        return (byte_count == len(p.frames[0]) or
                (byte_count == len(p.frames[0]) - 1 and tail >= 2))
    raise ValueError(p.name)


def compile_threshold(p):
    """Choose the latest threshold fitting every specified cut. Ignore unspecified cuts."""
    legal = [t for t in range(1, p.width + 1)
             if all((n >= t) == reference_consumes(p, n) for n in p.cuts)]
    if not legal:
        raise ValueError("nonmonotone read policy needs a richer event table")
    return max(legal), len(legal)


class Endpoint:
    """One active read, one reserved head. No pop at speculative launch."""
    def __init__(self, p, threshold):
        self.p, self.threshold, self.head = p, threshold, 0
        self.active, self.count = False, 0

    def begin(self):
        if self.active or self.head == len(self.p.frames):
            raise ValueError("busy or empty")
        self.pinned = bits(self.p.frames[self.head])
        self.count, self.active = 0, True

    def launch(self):
        if not self.active or self.count >= len(self.pinned):
            raise ValueError("no next bit")
        return self.pinned[self.count]  # read-only, cannot advance head

    def sample(self):
        if not self.active or self.count >= len(self.pinned):
            raise ValueError("invalid sample")
        self.count += 1

    def end(self):
        if not self.active:
            return False
        take = self.count >= self.threshold
        self.head += int(take)
        self.active = False
        return take


def check(test, message):
    if not test:
        raise AssertionError(message)


def trial(p, threshold, n):
    dut = Endpoint(p, threshold)
    dut.begin()
    got = ""
    for _ in range(n):
        got += dut.launch()
        dut.sample()
    check(dut.head == 0, "premature pop")
    consumed = dut.end()
    check(not dut.end(), "double commit")
    dut.begin()
    retry = ""
    for _ in range(p.width):
        retry += dut.launch()
        dut.sample()
    dut.end()
    ref = int(reference_consumes(p, n))
    check(got == bits(p.frames[0])[:n] and retry == bits(p.frames[ref]),
          (p.name, n, got, retry))
    check(consumed == bool(ref) and dut.head == ref + 1, "incorrect head")
    return dict(profile=p.name, spi_mode=3, first_cmd=f"0x{p.request(n):02X}",
                dummy_bits_per_read=p.dummy_bits, frame_bits_sampled=n,
                first_frame_prefix="bits_" + got, consume_at_end=ref,
                test_gap_us=p.min_gap_us, retry_cmd=f"0x{p.command:02X}",
                retry_frame="AB"[ref], expected_retry_hex="0x"+p.frames[ref].hex().upper(),
                initial_a_hex="0x"+p.frames[0].hex().upper(),
                initial_b_hex="0x"+p.frames[1].hex().upper())


def discriminators(p, t):
    """Exact minimum set of cuts exposing a finite family of wrong thresholds."""
    mutants = {0, 1, 8, p.width, p.width+1, t-1, t+1, t-p.dummy_bits} - {t}
    failures = {m: {n for n in p.cuts if (n >= m) != reference_consumes(p, n)}
                for m in mutants}
    detectable = [v for v in failures.values() if v]
    for size in range(len(p.cuts)+1):
        for selected in combinations(p.cuts, size):
            if all(not wrong.isdisjoint(selected) for wrong in detectable):
                return selected, len(detectable), len(mutants)
    raise AssertionError("no distinguishing subset")


def resident_bits(deadline, spacing, latency, width):
    """One bounded fetch, then whole remainder is valid. Cycle 0 = accepted command.
    First and following bit-ready deadlines are D, D+B, ... . Equality allowed.
    This ignores the cost of preparing local prefixes, which must be checked separately.
    """
    if deadline < 0 or latency < 0 or spacing <= 0 or width <= 0:
        raise ValueError("nonnegative D,L and positive B,width required")
    return min(width, max(0, (latency - deadline + spacing - 1) // spacing))


def timing_checks():
    cases = 0
    for d in range(1, 9):
        for b in (4, 8, 12, 16):
            for latency in range(65):
                for width in (1, 8, 32, 56):
                    k = resident_bits(d, b, latency, width)
                    # Brute force all bit deadlines, independent of the closed form.
                    missed = [i for i in range(width) if latency > d+i*b]
                    check(missed == list(range(k)), (d, b, latency, width))
                    cases += 1
    return cases


def decode_checks():
    """Synthetic no-dummy stress test. D0 and D1 differ only at the last bit."""
    commands = {0xD0: 0x55, 0xD1: 0xAA}
    for cmd in range(256):
        live = list(commands)
        for bit in range(7, 0, -1):
            live = [x for x in live if ((cmd ^ x) >> bit) & 1 == 0]
        staged = [next((commands[x] for x in live if x & 1 == b), None)
                  for b in (0, 1)]
        check(staged[cmd & 1] == commands.get(cmd), ("decode", cmd))
    return 256


def main():
    parser = argparse.ArgumentParser(description="EdgeCommit read/retry reference model")
    parser.add_argument("--csv", type=Path, help="write new RTL stimulus/expected vectors")
    for option, default in (("deadline", 4), ("spacing", 12), ("latency", 18), ("width", 32)):
        parser.add_argument("--"+option, type=int, default=default)
    a = parser.parse_args()
    try:
        k = resident_bits(a.deadline, a.spacing, a.latency, a.width)
    except ValueError as e:
        parser.error(str(e))
    rows = []
    for p in PROFILES:
        t, nfit = compile_threshold(p)
        selected, detected, total = discriminators(p, t)
        rows.extend(trial(p, t, n) for n in p.cuts)
        print(f"{p.name}: {len(p.cuts)} cuts, threshold {t}/{p.width}, "
              f"{nfit} fitting threshold(s), test {selected} detects "
              f"{detected}/{total} mutant thresholds")
    print("Undetected thresholds agree on all specified cuts. They are not ruled out.")
    print(f"PASS: {len(rows)} read/retry traces, {decode_checks()} synthetic commands, "
          f"{timing_checks()} timing tuples")
    print(f"Assumed D={a.deadline}, B={a.spacing}, L={a.latency} cycles, width={a.width} bits")
    print(f"Minimum local prefix for this model: {k} bit(s) per candidate.")
    print("Model only. No measured RTL, pin timing or sensor result.")
    if a.csv:
        with a.csv.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print("Wrote", a.csv)


if __name__ == "__main__":
    main()

"""Compile EdgeCommit target profiles, model transactions and check reply deadlines."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

if __package__:
    from . import schedule
else:
    import schedule


LAYOUTS = {"pair": (8,), "split": (4, 4), "direct": (8,)}
VECTORS = Path(__file__).resolve().parents[1] / "test" / "original_vectors.csv"


def timing(layout: str, period: int, slots: int) -> dict:
    """Report one-reply timing. Phase 0 is a grant on the final input sample."""
    if period < 12 or period % 2:
        raise ValueError("choose an even SPI bit period of at least 12 core cycles")
    if not 1 <= slots <= 256:
        raise ValueError("grant spacing must be between 1 and 256 core cycles")
    plan = LAYOUTS[layout]
    limit = schedule.bound(plan, period, direct=layout == "direct")
    failures = []
    for phase in range(slots):
        rows = schedule.schedule(plan, period, slots, phase, direct=layout == "direct")
        if not schedule.passes(rows):
            failures.append(phase)
    return dict(layout=layout, reads=len(plan), period=period, slots=slots,
                max_service=limit, slack=limit - slots, failing_phases=failures)


def choose_layout(period: int, slots: int) -> str:
    """Choose the fewest reads meeting the worst-case service bound."""
    for layout in ("pair", "split"):
        if timing(layout, period, slots)["slack"] >= 0:
            return layout
    raise ValueError("no supported reply layout meets this bound, lower SCLK")


def pack_table(table: bytes, layout: str) -> list[int]:
    if len(table) != 256:
        raise ValueError("load exactly 256 reply bytes")
    ram, meta = schedule.pack(table, LAYOUTS[layout])
    assert bytes(schedule.decode(ram, meta, x) for x in range(256)) == table
    return ram


def local_prefix(latency: int, first_deadline: int, bit_period: int, width: int = 32) -> int:
    """Minimum locally resident bits while a body read is in flight, all times in ticks."""
    if latency < 0 or first_deadline < 0 or bit_period <= 0 or width <= 0:
        raise ValueError("invalid time")
    return min(width, max(0, (latency - first_deadline + bit_period - 1) // bit_period))


@dataclass(frozen=True)
class Profile:
    name: str
    commands: tuple[int, ...]
    length: int
    threshold: int
    dummy: int
    frames: tuple[bytes, ...]
    mode: int = 0

    def __post_init__(self):
        if not 1 <= self.threshold <= self.length <= 56:
            raise ValueError("expect 1 <= threshold <= frame bits <= 56")
        if not 0 <= self.dummy <= 15 or self.mode not in range(4):
            raise ValueError("dummy must be 0..15 and SPI mode 0..3")
        if len(self.commands) > 4 or len(set(self.commands)) != len(self.commands):
            raise ValueError("at most four distinct FIFO commands")
        if any(x not in range(256) for x in self.commands):
            raise ValueError("command must be a byte")
        if len(self.frames) > 2 or any(len(x) != (self.length+7)//8 for x in self.frames):
            raise ValueError("provide up to two frames, MSB first, padded to whole bytes")


PROFILES = {
    p.name: p for p in (
        Profile("adxl346", (0xF2, 0xB2), 48, 8, 0,
                (bytes.fromhex("112233445566"), bytes.fromhex("a1b2c3d4e5f6")), 3),
        Profile("bmi160", (0xA4,), 56, 56, 0,
                (bytes.fromhex("84112233445566"), bytes.fromhex("84a1b2c3d4e5f6")), 3),
        Profile("bmp388", (0x94,), 32, 26, 8,
                (bytes.fromhex("84112233"), bytes.fromhex("84a1b2c3")), 3),
        Profile("table", (), 8, 8, 0, ()),
        Profile("window", (), 8, 8, 0, ()),
    )
}

# Small reproducible fixture. Pass a binary file to replace all 256 bytes.
_example = bytearray(range(256))
_example[0x34:0x38] = bytes.fromhex("a731cf58")
_example[0xD0:0xD2] = bytes.fromhex("55aa")
EXAMPLE = bytes(_example)


def compile_profile(profile: Profile, table: bytes = EXAMPLE, *, layout="auto",
                    period=12, slots=1, capture=False, priority=False,
                    unsafe=False) -> dict:
    """Build a complete stopped-mode image. unsafe=True is for negative RTL tests."""
    if not 1 <= slots <= 64:
        raise ValueError("the slot counter accepts 1..64 cycles")
    service = 1 if priority else slots
    if layout == "auto":
        layout = choose_layout(period, service)
    report = timing(layout, period, service)
    if report["slack"] < 0 and not unsafe:
        raise ValueError(f"{layout} may underrun. Try another layout or lower SCLK")
    window = profile.name == "window"
    flags = (1 | (profile.mode << 1) | (int(layout == "split") << 3)
             | (int(capture) << 4) | (int(priority) << 5) | (int(window) << 6)
             | (int(layout == "direct") << 7))
    cfg = {0: flags, 1: slots-1, 3: profile.length, 4: profile.threshold,
           5: profile.dummy, 6: len(profile.frames), 26: (1 << len(profile.commands))-1}
    for i, index in enumerate((2, 22, 23, 24)):
        cfg[index] = profile.commands[i] if i < len(profile.commands) else 0
    for i in range(2):
        data = profile.frames[i] if i < len(profile.frames) else b""
        cfg.update(enumerate(data.ljust(7, b"\0"), 8+7*i))
    return dict(profile=profile.name, timing=report, cfg=dict(sorted(cfg.items())),
                ram=pack_table(table, layout))


def bits(data: bytes) -> tuple[int, ...]:
    return tuple((b >> i) & 1 for b in data for i in reversed(range(8)))


class Target:
    """Independent wire-level oracle. None means the MISO driver is disabled."""
    def __init__(self, profile: Profile, table: bytes = EXAMPLE):
        self.profile = profile
        self.table = table
        self.consumed = 0

    def transact(self, request: bytes, samples: int) -> tuple[int | None, ...]:
        """Return levels at sample edges, then apply one deselect."""
        p = self.profile
        window = p.name == "window"
        first = 32 if window else 8
        if samples < first:
            return (None,) * samples
        if len(request) != first // 8:
            raise ValueError("expected command or complete 03h request")
        data = ()
        if window:
            if request[:3] == b"\x03\x00\x00":
                data = bits(bytes([self.table[request[-1]]]))
        elif request[0] in p.commands:
            if self.consumed < len(p.frames):
                payload = bits(p.frames[self.consumed])[:p.length]
                data = (0,) * p.dummy + payload
                if samples - first - p.dummy >= p.threshold:
                    self.consumed += 1
        else:
            data = bits(bytes([self.table[request[0]]]))
        return ((None,) * first + data)[:samples] + (None,) * max(0, samples-first-len(data))


def vectors():
    """Return the original mode-3 read/retry vectors as independent test fixtures."""
    with VECTORS.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def infer_threshold(width: int, observations: dict[int, bool]) -> int:
    """Choose the latest threshold consistent with the specified sample cuts."""
    for threshold in reversed(range(1, width+1)):
        if all((cut >= threshold) == take for cut, take in observations.items()):
            return threshold
    raise ValueError("the observed policies cannot be expressed by one threshold")


def check_vectors():
    rows = vectors()
    assert len(rows) == 90
    for name in ("adxl346", "bmi160", "bmp388"):
        p = PROFILES[name]
        cuts = {}
        for row in rows:
            if row["profile"].lower() != name:
                continue
            assert p.mode == int(row["spi_mode"])
            assert p.dummy == int(row["dummy_bits_per_read"])
            cmd = bytes([int(row["first_cmd"], 16)])
            retry = bytes([int(row["retry_cmd"], 16)])
            n = int(row["frame_bits_sampled"])
            cuts[n] = bool(int(row["consume_at_end"]))
            target = Target(p)
            actual = target.transact(cmd, 8+p.dummy+n)
            prefix = tuple(map(int, row["first_frame_prefix"].removeprefix("bits_")))
            assert actual[8+p.dummy:] == prefix and target.consumed == int(cuts[n])
            reply = target.transact(retry, 8+p.dummy+p.length)
            assert reply[-p.length:] == bits(bytes.fromhex(row["expected_retry_hex"][2:]))
        assert cuts and infer_threshold(p.length, cuts) == p.threshold


def selftest():
    check_vectors()
    count = 0
    for first in range(1, 9):
        for spacing in (4, 8, 12, 16):
            for latency in range(65):
                for width in (1, 8, 32, 56):
                    k = local_prefix(latency, first, spacing, width)
                    late = [i for i in range(width) if first + spacing*i < latency]
                    assert late == list(range(k))
                    count += 1
    assert count == 8320
    # Sparse decoder stress example. Only these two keys have live candidates.
    oracle = {0xD0: 0x55, 0xD1: 0xAA}
    for key in range(256):
        prefix = key >> 1
        staged = [EXAMPLE[x] if x in oracle else None for x in (2*prefix, 2*prefix+1)]
        assert staged[key % 2] == oracle.get(key)
    for layout in LAYOUTS:
        image = compile_profile(PROFILES["table"], layout=layout)
        for command in range(256):
            ram = image["ram"]
            if layout != "split":
                byte = ram[command // 2] >> (8 * (command % 2)) & 255
            else:
                row, lane = divmod(command, 4)
                hi = ram[row] >> (4 * lane) & 15
                lo = ram[64 + row] >> (4 * lane) & 15
                byte = 16 * hi + lo
            assert byte == EXAMPLE[command]
    assert EXAMPLE[0xD0:0xD2] == b"\x55\xaa"
    assert local_prefix(18, 4, 12) == 2
    assert choose_layout(12, 16) == "pair"
    assert choose_layout(12, 24) == "split"
    assert choose_layout(12, 28) == "split"
    assert len(timing("pair", 12, 24)["failing_phases"]) == 8
    assert not timing("split", 12, 24)["failing_phases"]
    assert pack_table(EXAMPLE, "split")[13::64] == [0x5C3A, 0x8F17]
    for p in PROFILES.values():
        compile_profile(p)
        if p.commands:
            cmd = bytes([p.commands[0]])
            for cut in range(p.length + 1):
                model = Target(p)
                model.transact(cmd, 8+p.dummy+cut)
                next_data = model.transact(cmd, 8+p.dummy+p.length)
                assert next_data[-p.length:] == bits(p.frames[int(cut >= p.threshold)])
    print("PASS 90 original read/retry vectors, 8320 timing cases, 256 commands, layout checks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=tuple(PROFILES), nargs="?", default="bmp388")
    parser.add_argument("--table", type=Path, help="binary table of 256 bytes")
    parser.add_argument("--layout", choices=("auto", *LAYOUTS), default="auto")
    parser.add_argument("--period", type=int, default=12, help="core cycles per SPI bit")
    parser.add_argument("--slots", type=int, default=1, help="core cycles per grant")
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--priority", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest()
        return
    try:
        table = args.table.read_bytes() if args.table else EXAMPLE
        image = compile_profile(PROFILES[args.profile], table, layout=args.layout,
                                period=args.period, slots=args.slots, capture=args.capture,
                                priority=args.priority)
    except (ValueError, OSError) as e:
        parser.error(str(e))
    print(json.dumps(image, indent=2))


if __name__ == "__main__":
    main()

"""Read only sampled external pins, independently decode mode 3 and check two reads."""
import json
from pathlib import Path
from sys import argv

def decode(row):
    packets = []
    previous = 6
    for ps, pins, miso, monitor in row["edges"]:
        if previous & 4 and not pins & 4:
            packets.append([])
        if not previous & 2 and pins & 2 and not pins & 4:
            packets[-1].append((pins&1,miso))
        previous = pins
    assert len(packets) == 2
    result = []
    for transfer in packets:
        assert int("".join(str(p[0]) for p in transfer[:8]),2) == 0x94
        assert [p[1] for p in transfer[:8]] == [None]*8
        assert [p[1] for p in transfer[8:16]] == [0]*8
        result.append("".join(str(p[1]) for p in transfer[16:]))
    return result

if __name__ == "__main__":
    rows = json.loads(Path(argv[1]).read_text())
    assert len(rows)==12
    assert len({(r["offset_ps"],r["cut"]) for r in rows}) == 12
    for row in rows:
        first, retry = decode(row)
        assert len(first) == row["cut"] and len(first) in (25,26)
        assert first == format(0x84112233,"032b")[:len(first)]
        expected = 0x84112233 if len(first)==25 else 0x84a1b2c3
        assert int(retry,2) == expected and len(retry)==32
        print(f"{row['offset_ps']:5} ps   {len(first)} samples   retry {expected:08X}")

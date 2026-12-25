"""Compare EdgeCommit public pins through complete RTL and GL interrupted reads."""
import json
from pathlib import Path
import sys
from validate_edges import decode

def load(path):
    runs = json.loads(Path(path).read_text())
    indexed = {(r['offset_ps'], r['cut']): r for r in runs}
    required = {(offset, cut) for offset in (100,4000,8200,8500,12100,16500) for cut in (25,26)}
    if set(indexed) != required or len(runs) != len(required):
        raise ValueError(f"{path} has missing or duplicate cases")
    return indexed

def main(rtl, gates):
    reference, candidate = load(rtl), load(gates)
    total = 0
    for key in sorted(reference):
        left, right = reference[key], candidate[key]
        for row in (left, right):
            first, retry = decode(row)
            expected = 0x84112233 if key[1] == 25 else 0x84A1B2C3
            if first != f"{0x84112233:032b}"[:key[1]] or retry != f"{expected:032b}":
                raise ValueError(f"Wrong wire data at {key}")
        for i, pair in enumerate(zip(left['edges'], right['edges'], strict=True)):
            if pair[0] != pair[1]:
                raise ValueError(f"offset, cut = {key}, row {i}: RTL {pair[0]} vs gates {pair[1]}")
            total += 1
    print(f"Matched {total} pin observations in {len(reference)} transactions with retries.")

if __name__ == '__main__':
    main(*sys.argv[1:])

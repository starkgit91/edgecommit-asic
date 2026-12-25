"""SliceAhead exploration tool. Python 3.10+, no packages. One command, one reply.
Run python3 schedule.py or python3 schedule.py --period 16 --slots 28.
Time zero is the final synchronized address-bit observation. Negative times are earlier.
Each 16-bit word packs the same consecutive slice of several adjacent responses.
All words in a group share an address prefix. Each slice has its own RAM region.
"""
from argparse import ArgumentParser
from random import Random

def layouts(bits=8, budget=4):
    if not bits:
        yield ()
    elif budget:
        for width in (8, 4, 2, 1):
            if width <= bits:
                for suffix in layouts(bits-width, budget-1):
                    yield (width,) + suffix

def pack(table, plan):
    assert len(table) == 256 and sum(plan) == 8
    ram, meta = [], []
    shift = 8
    for width in plan:
        shift -= width
        group = 16 // width
        meta.append((len(ram), group, width))
        for base in range(0, len(table), group):
            word = 0
            for i, val in enumerate(table[base:base+group]):
                word |= ((val >> shift) & ((1 << width) - 1)) << (i * width)
            ram.append(word)
    assert len(ram) == 128 and max(ram) < 65536
    return ram, meta

def decode(ram, meta, address):
    out = 0
    for offset, group, width in meta:
        row, lane = divmod(address, group)
        field = (ram[offset + row] >> (lane * width)) & ((1 << width)-1)
        out = (out << width) | field
    return out

def schedule(plan, period, service, phase=None, direct=False):
    # One cycle to form request, one reserved before launch. Single outstanding read.
    # Next request may issue on the same edge the previous word returns.
    # phase=None models each read taking exactly its worst allowed service.
    # Otherwise a single-cycle memory accepts only at t == phase mod service.
    result = []
    for width in plan:
        unknown = 0 if direct else (16 // width).bit_length()-1
        earliest = 1 - unknown * period
        due = period//2 - 1 + sum(plan[:len(result)]) * period
        request = max(earliest, result[-1][2]) if result else earliest
        grant = request if phase is None else request + (phase-request) % service
        done = request + service if phase is None else grant + 1
        result.append((request, grant if phase is not None else None, done, due))
    return result

def passes(rows):
    return all(done <= due for _, _, done, due in rows)

def bound(plan, period, direct=False):
    return next(s-1 for s in range(1, 10*period)
                if not passes(schedule(plan, period, s, direct=direct)))

def guess_pair(period, gap, phase, seventh):
    """Start at six bits. If bit 7 is not known at issue, try pair zero.
    If the guess fails read the other pair at the next feasible slot.
    """
    ready6, ready7 = 1-2*period, 1-period
    first = ready6 + (phase-ready6) % gap
    if first >= ready7 or seventh == 0:
        return first + 1
    retry = max(first+1, ready7)
    return retry + (phase-retry) % gap + 1

def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--period', type=int, default=12, help='even core cycles per SPI bit')
    parser.add_argument('--slots', type=int, default=24, help='cycles between read grants')
    parser.add_argument('--reads', type=int, default=4, choices=range(1,9))
    args = parser.parse_args()
    p, g = args.period, args.slots
    if p < 6 or p%2 or g < 1:
        parser.error('use an even period >=6 and slots >=1')
    candidates = list(layouts(8, args.reads))
    rng = Random(13)
    tables = [list(range(256)), list(reversed(range(256)))]
    tables += [[rng.randrange(256) for _ in range(256)] for _ in range(8)]
    for table in tables:
        for plan in candidates:
            ram, meta = pack(table, plan)
            assert [decode(ram, meta, addr) for addr in range(256)] == table
    print(f'Round-trip verified: {len(candidates)} layouts x {len(tables)} tables x 256 addresses.')
    print(f'Bit period {p} ticks. One read grant every {g} ticks. Ready by tick {p//2-1}.')
    print('Layout           reads   max service   passing grant phases')
    choices, witness = [], None
    best = {}
    for plan in candidates:
        best[len(plan)] = max(best.get(len(plan), 0), bound(plan, p))
    for plan, direct in [((8,), True)] + [(x, False) for x in candidates]:
        name = 'wait for byte' if direct else '+'.join(map(str, plan))
        cap = bound(plan, p, direct)
        rows = [schedule(plan, p, g, phase, direct) for phase in range(g)]
        success = sum(map(passes, rows))
        # Report the best service bound for each read count, including ties.
        if direct or cap == best[len(plan)]:
            print(f'{name:16} {len(plan):4} {cap:12} {success:14}/{g}')
        if not direct and cap >= g:
            choices.append((len(plan), -cap, name))
        if plan == (8,) and not direct and success < g:
            phase = next(i for i,r in enumerate(rows) if not passes(r))
            witness = (phase, rows[phase])
    guaranteed = sum(max(guess_pair(p,g,i,b) for b in (0,1)) <= p//2-1
                     for i in range(g))
    print(f'Early pair guess + retry (up to 2 reads): {guaranteed}/{g} phases safe for both choices.')
    if choices:
        print('Fewest reads meeting service bound, breaking ties by margin:',min(choices)[2])
    else:
        print('No layout meets bound in the searched family.')
    if witness:
        print('Pair failure: grant phase',witness[0], '[(request, grant, return, due)]', witness[1])
        if (4,4) in candidates:
            print('4+4 same phase:',schedule((4,4),p,g,witness[0]))
    if (p,g)==(12,24) and args.reads>=3:
        assert guaranteed == 16
        assert [bound(x,p) for x in [(8,), (4,4), (2,4,2)]] == [16,28,32]
        assert [sum(passes(schedule(x,p,g,i)) for i in range(g))
                for x in [(8,), (4,4), (2,4,2)]] == [16,24,24]
if __name__ == '__main__':
    main()

#!/bin/sh
# Invoke from anywhere. Generated artifacts stay in a git-ignored build directory.
set -eu
cd "$(dirname "$0")/../.."
out=scripts/lec/build
mkdir -p "$out"
yosys -V
yosys -Q -q -l "$out/retire.log" -s scripts/lec/retire.ys
grep 'Induction step proven: SUCCESS' "$out/retire.log"
if [ "${1:-}" = retire ]; then exit 0; fi

# This is specific to the declaration style of the Hardcaml Verilog emitter.
python3 - <<'PY'
from pathlib import Path
import re
names = re.findall(r'^\s*reg .*?(_\d+);', Path('src/project.v').read_text(), re.M)
if not names:
    raise SystemExit("No candidate state names found. Check the generator format.")
Path('scripts/lec/build/names.ys').write_text(
    'select -set candidate ' + ' '.join('w:' + n for n in sorted(set(names))) + '\n')
PY
yosys -Q -q -l "$out/chip.log" -s scripts/lec/chip.ys
grep 'SAT proof finished - no model found: SUCCESS' "$out/chip.log"
python3 - <<'PY'
import json
from pathlib import Path
modules = json.loads(Path('scripts/lec/build/boundaries.json').read_text())['modules']
for name in ('gold', 'gate'):
    ports = modules[name]['ports']
    cut = sum(len(p['bits']) for n,p in ports.items()
              if p['direction'] == 'input' and n.endswith('.i'))
    if not cut or len(ports['sram.A_DOUT']['bits']) != 16:
        raise SystemExit("Unexpected state or memory boundary")
    print(f'{name}: {cut} matched state bits, {len(ports)} total ports after cuts')
PY

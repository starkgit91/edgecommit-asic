"""Negative control. The induction harness should reject one late commit."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

source = Path(__file__).resolve().parents[1] / 'formal'
with tempfile.TemporaryDirectory() as root:
    work = Path(root)
    for filename in ('properties.sv', 'prove.ys'):
        shutil.copy(source / filename, work / filename)
    text = (source / 'retire.v').read_text()
    altered, count = re.subn(r'(assign _\d+ = _\d+) < threshold;', r'\1 <= threshold;', text)
    if count != 1:
        raise SystemExit('Retirement comparator changed. Review the mutation before rerunning.')
    (work / 'retire.v').write_text(altered)
    run = subprocess.run(['yosys','-s','prove.ys'], cwd=work, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if not run.returncode or 'model found for base case: FAIL' not in run.stdout:
        print(run.stdout[-1800:])
        raise SystemExit('Expected a base case counterexample for a one-sample-late queue commit')
    print('The queue proof rejected the one-sample-late comparator as expected.')

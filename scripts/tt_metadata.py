"""Let Git read a SHA-256 project HEAD for TT support tools' build metadata."""
from pathlib import Path
import os
import subprocess
import sys

path = Path(sys.argv[1]) / 'project.py'
before = 'return Repo(self.local_dir).commit().hexsha'
after = 'return Repo(self.local_dir).git.rev_parse("HEAD")'
source = path.read_text()
if source.count(before) != 1:
    raise SystemExit('Upstream metadata code changed. Review the compatibility patch.')
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
if os.environ.get('GITHUB_SHA', head) != head:
    raise SystemExit('Unexpected checkout')
if len(head) == 64:
    path.write_text(source.replace(before, after))
    print('Using native git rev-parse for project commit', head)

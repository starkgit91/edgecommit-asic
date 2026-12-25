"""Run the original unmodified model and check its vectors byte for byte."""
from pathlib import Path
from subprocess import run
from sys import executable
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
with TemporaryDirectory() as directory:
    csv = Path(directory) / "vectors.csv"
    run([executable, root / "edgecommit.py", "--csv", csv], check=True)
    if csv.read_bytes() != (root / "test/original_vectors.csv").read_bytes():
        raise SystemExit("vector drift from edgecommit.py")

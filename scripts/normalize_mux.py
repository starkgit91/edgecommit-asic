"""Emit blocking assignments only for Hardcaml v0.16 combinational case muxes."""
from pathlib import Path
import sys
for name in sys.argv[1:]:
    path = Path(name)
    lines = path.read_text().splitlines(keepends=True)
    active = False
    for index, line in enumerate(lines):
        if line.strip() == "always @* begin":
            active = True
        elif active and line.strip() == "endcase":
            active = False
        elif active and ":" in line and " <= " in line:
            lines[index] = line.replace(" <= ", " = ", 1)
    if active:
        raise ValueError("Unexpected combinational mux syntax")
    path.write_text("".join(lines))

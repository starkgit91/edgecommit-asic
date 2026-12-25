"""Regenerate EdgeCommit's local SRAM LEF from verified IHP views, in integer nm."""
from pathlib import Path
from decimal import Decimal
from hashlib import sha256
import os
import klayout.db as kdb

name = 'RM_IHPSG13_1P_256x16_c2_bm_bist'
lib = Path(os.environ['PDK_ROOT'])/'ihp-sg13cmos5l/libs.ref/sg13cmos5l_sram'
lef = lib/'lef'/f'{name}.lef'
gds = lib/'gds'/f'{name}.gds'
for path, digest in [
    (lef,'bea0d602296a03ea2020420501767ff321f53186d7444ea0faefa4d49dac047b'),
    (gds,'763ddd53d812e0400c2cb89af192a0000d7b3f27e049de93aef41a2be9b547c6')]:
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'{path} differs from the reviewed e73adb40 views')

layout = kdb.Layout()
layout.read(str(gds))
if layout.dbu != .001 or layout.top_cell().name != name:
    raise ValueError('Unexpected SRAM geometry units or cell')
m4 = kdb.Region(layout.top_cell().begin_shapes_rec(layout.layer(50,0)))
if m4.is_empty():
    raise ValueError('No Metal4 geometry')
# Only allow the nine columns which carry a stripe in the 8x4 floorplan.
columns = {4260, 26740, 49220, 71700, 151050, 173530, 184770, 196010, 229730}
header, obs = lef.read_text().split('  OBS\n')
prefix, metal = obs.split('    LAYER Metal4 SPACING 0.21 ;\n')
result = ['# Modified by CircuitalSociety for EdgeCommit. See scripts/sram_abstract.py.',
          '# Nine empty Metal4 gaps between adjacent VPWR pin segments opened in OBS.',
          header+'  OBS\n'+prefix+'    LAYER Metal4 SPACING 0.21 ;']
opened = set()
for line in metal.splitlines():
    words = line.split()
    if words and words[0] == 'RECT':
        x0,y0,x1,y1 = [int(Decimal(v)*1000) for v in words[1:5]]
        if (y0,y1) == (39085,45205):
            matches = [x for x in columns if x0 < x and x+2810 < x1]
            if len(matches) == 1:
                x = matches[0]
                gap = kdb.Box(x,y0,x+2810,y1)
                if not (m4 & kdb.Region(gap.enlarged(255))).is_empty():
                    raise ValueError(f'Found real metal near gap {gap}')
                for lo,hi in [(x0,x),(x+2810,x1)]:
                    result.append(f'      RECT {lo/1000:.3f} 39.085 {hi/1000:.3f} 45.205 ;')
                opened.add(x)
                print('Verified empty Metal4 gap (nm)',gap)
                continue
    result.append(line)
if opened != columns:
    raise ValueError('Unexpected OBS partition')
target = Path(__file__).resolve().parents[1]/'src'/f'{name}.lef'
target.write_text('\n'.join(s.rstrip() for s in '\n'.join(result).splitlines())+'\n')

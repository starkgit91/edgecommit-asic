"""Make an annotated, silent video from an actual EdgeCommit pin capture.
Usage: python3 scripts/demo.py test/output/edges.json build/edgecommit.mp4
Needs Pillow, DejaVu fonts and FFmpeg with libx264. No network dependencies.
"""
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from validate_edges import decode

W, H, FPS = 1280, 720, 20
BG, FG, MUTED = "#091729", "#f1f5fb", "#a8bdd6"
TEAL, GOLD, LINE = "#58e4c1", "#ffcb78", "#314459"
@lru_cache(None)
def font(size, style):
    return ImageFont.truetype("DejaVuSans"+style+".ttf", size)


def paint(rows, time):
    canvas = Image.new("RGB",(W,H),BG)
    d = ImageDraw.Draw(canvas)
    def text(x,y,string,size,color=FG,style="",anchor="la"):
        d.text((x,y),string,font=font(size,style),fill=color,anchor=anchor)
    def mono(x,y,string,size,color=MUTED):
        text(x,y,string,size,color,"Mono")
    def line(x,y,x1,y1,color=LINE,width=1):
        d.line((x,y,x1,y1),fill=color,width=width)
    mono(58,39,"EDGECOMMIT  /  RTL PIN CAPTURE",18,TEAL)
    mono(922,39,"CIRCUITALSOCIETY   •   SPI 3",18)
    line(58,80,1222,80)
    text(55,104,"One clock changes the next read",48,FG,"-Bold")
    text(58,179,"BMP388 pressure-frame policy   /   0x94 command   /   8 dummy clocks   /   32 frame bits",22)
    step = min(26, max(0, int((time-1)*3)))
    retry = min(32,max(0,int((time-11.5)*5)))
    for lane, (cut, frame, data, color) in enumerate(rows):
        y = 246+lane*166
        text(58,y,f"{cut} bits",31,color,"-Bold")
        mono(58,y+54,"SCLK",17)
        mono(58,y+92,"MISO",17)
        x0, pitch = 193, 22
        n = min(step,cut)
        for i in range(32):
            x = x0+pitch*i
            if i%8==0:
                line(x-2,y,x-2,y+116)
            if i==25:
                d.rectangle((x,y-1,x+pitch-2,y+116), fill="#334253")
            if i%8==0 or i in (25,31):
                mono(x,y+3,str(i+1),14,FG if i==25 else MUTED)
            c = color if i<n else LINE
            if i<n:
                line(x,y+50,x,y+68,c,2)
                line(x,y+68,x+10,y+68,c,2)
                line(x+10,y+68,x+10,y+50,c,2)
                line(x+10,y+50,x+pitch,y+50,c,2)
                mono(x+4,y+88,frame[i],18,c)
            else:
                line(x,y+50,x+pitch,y+50,LINE,1)
                mono(x+4,y+88,"·",18,LINE)
        x = 928
        if step>=cut:
            mono(x,y+3,"CS RELEASED",16)
            text(x,y+34,"Repeat A" if cut==25 else "Advance to B",27,color,"-Bold")
            reply = [f"{int(data[i:i+8],2):02X}" if retry>=i+8 else "··" for i in range(0,32,8)]
            mono(x,y+88," ".join(reply),26,color)
        else:
            mono(x,y+36,f"{n:02d} / 32 sampled",21)
    line(58,584,1222,584)
    note = ("The first read stops early. Only sampled frame bits count." if time<9.67 else
            "Bit 26 crosses the threshold. The FIFO advances when CS rises." if time<11.5 else
            "Read again. The same command now returns two different payloads." if retry<32 else
            "Both replies start with 84. The following pressure bytes identify A or B.")
    text(58,606,note,24)
    mono(58,660,"DIGITAL SIMULATION    /    SLOWED REPLAY    /    NO PHYSICAL BOARD MEASUREMENT",16)
    line(0,717,int(W*time/21),717,TEAL,5)
    return canvas


def main():
    captures=json.loads(Path(sys.argv[1]).read_text())
    rows=[]
    for cut,color in [(25,TEAL),(26,GOLD)]:
        trace=next(r for r in captures if r["cut"]==cut and r["offset_ps"]==4000)
        first, retry=decode(trace)
        assert first==format(0x84112233,"032b")[:cut]
        assert int(retry,2)==(0x84112233 if cut==25 else 0x84a1b2c3)
        rows.append((cut,first,retry,color))
    out=Path(sys.argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    paint(rows,20).save(out.with_suffix(".png"))
    cmd=["ffmpeg","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24",
         "-s","1280x720","-r",str(FPS),"-i","pipe:0","-an","-pix_fmt","yuv420p",
         "-c:v","libx264","-threads","2","-preset","veryfast","-crf","17",
         "-movflags","+faststart",str(out)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
        for i in range(21*FPS):
            encoder.stdin.write(paint(rows,i/FPS).tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise SystemExit("FFmpeg could not encode the video")

if __name__=="__main__":
    main()

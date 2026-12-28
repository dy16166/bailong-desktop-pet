"""Encode a multi-DPI Windows icon from the supplied transparent idle clip."""
from pathlib import Path
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SIZES=(16,20,24,32,40,48,64,96,128,256)


def build_icon():
    source=ROOT/'outputs/白龙桌宠素材/透明WebM/idle.webm'
    payloads=[]
    for size in SIZES:
        args=[str(ROOT/'tools/ffmpeg.exe'),'-v','error','-c:v','libvpx-vp9','-i',str(source),
              '-frames:v','1','-vf',f'crop=446:446:136:26,scale={size}:{size}:flags=lanczos',
              '-pix_fmt','rgba','-c:v','png','-f','image2pipe','pipe:1']
        png=subprocess.check_output(args)
        if png[:8]!=b'\x89PNG\r\n\x1a\n':raise RuntimeError('Icon conversion failed')
        payloads.append(png)
    output=ROOT/'app/white-dragon.ico'
    offset=6+16*len(payloads)
    with output.open('wb') as dest:
        dest.write(struct.pack('<HHH',0,1,len(payloads)))
        for size,png in zip(SIZES,payloads):
            dest.write(struct.pack('<BBBBHHII',size%256,size%256,0,0,1,32,len(png),offset))
            offset+=len(png)
        for png in payloads:dest.write(png)
    print(output.name,len(payloads),'sizes')
    return output


if __name__=='__main__':build_icon()

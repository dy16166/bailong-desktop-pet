"""Create reproducible provenance, without machine or account identifiers."""
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
from version import VERSION
from frame_cache import frame_count,source_hash,FORMAT,HOT_FRAMES
from prepare_assets import ASSETS,animations

PRODUCT='BailongPetCodexLowMemory'
BUILD=ROOT/'发布包-CodexLowMemory'/f'build-v{VERSION}'/PRODUCT
EXE=BUILD/f'{PRODUCT}.exe'


def metadata():
    manifest=json.loads((ASSETS/'素材清单.json').read_text(encoding='utf8'))
    items=list(animations(manifest))
    return {
        'version':VERSION,'basedOn':'bailong-desktop-pet-v0.5.1-low-memory-source',
        'product':PRODUCT,'architecture':'Windows x64','animationCount':len(items),
        'frameCount':sum(frame_count(i) for i in items),
        'animationSHA256':{i['id']:source_hash(ASSETS/i['playbackFile']) for i in items},
        'sourceSHA256':{p.name:source_hash(p) for p in sorted((ROOT/'app').glob('*.py'))},
        'manifestSHA256':source_hash(ASSETS/'素材清单.json'),
        'ffmpegSHA256':source_hash(ROOT/'tools/ffmpeg.exe'),
        'exeSHA256':source_hash(EXE) if EXE.is_file() else None,
        'buildEnvironment':{'python':platform.python_version(),
                            **{k:version(k) for k in ['PyInstaller','PySide6','Pillow','psutil','shiboken6']}},
        'codexIntegration':['local app-server chat and work','read-only desktop task observation','rate limits'],
        'movement':[{'id':v['id'],'startMs':v['moveStartMs'],'stopMs':v['moveStopMs'],'durationMs':v['durationMs'],
                     'frames':frame_count(v),'sourceFacing':v['sourceFacing'],'playbackFacing':v['playbackFacing'],
                     'mirrorLeft':v['mirrorHorizontal']} for v in manifest['movementAnimations']],
        'frameCache':{'format':FORMAT,'encoding':'indexed gzip RGBA','width':512,'height':512,
                      'maxClips':2,'framesPerClip':HOT_FRAMES,'pinnedFrames':1,'fallback':'stream VP9 alpha'},
    }


def main():
    info=metadata()
    if info['animationCount']!=32 or info['frameCount']!=3761:
        raise RuntimeError('白龙动画资源数量不匹配')
    (ROOT/'BUILD_INFO.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(VERSION,info['animationCount'],'animations,',info['frameCount'],'frames,',len(info['sourceSHA256']),'source files')


if __name__=='__main__':main()

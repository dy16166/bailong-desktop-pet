"""Produce a runnable folder, small portable Windows ZIP and reproducible source ZIP."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import shutil
import sys
import zipfile

from update_build_info import ROOT, BUILD, PRODUCT, EXE, VERSION, main as update_build_info
from prepare_assets import ASSETS, CACHE, animations
from frame_cache import cache_path, read_index, source_hash

RUNTIME_NAME='白龙桌宠-Codex'
ARCHIVE_NAME=f'BailongPet-Codex-v{VERSION}-Windows-x64.zip'
SOURCE_NAME=f'BailongPet-Codex-v{VERSION}-Source.zip'
DOCS=['README.md','ASSETS.md','RELEASE_NOTES.md','使用说明.txt','BUILD_INFO.json','VERSION.txt']
SCRIPTS=['adapt_dsh_movement.py','update_build_info.py','build_windows.py','package_windows.py',
         'make_icon.py','test_windows.py']
FORBIDDEN={'conversations.json','conversations.tmp','auth.json','preferences.ini','自启动状态.json',
           '运行状态.json','显示诊断.json','检查报告.json','额度查询日志.jsonl','桌宠窗口预览.png'}


def cmd_file(root,name,lines):
    text='@echo off\nchcp 65001 >nul\nsetlocal\ncd /d "%~dp0"\n'+lines.strip()+'\n'
    (root/name).write_bytes(text.replace('\n','\r\n').encode('utf8'))


def launchers(out):
    exe=f'start "" "%~dp0{PRODUCT}.exe"'
    cmd_file(out,'启动白龙桌宠.cmd',exe)
    cmd_file(out,'开启随Codex自动启动.cmd',exe+' --enable-autostart')
    cmd_file(out,'关闭随Codex自动启动.cmd',exe+' --disable-autostart')
    for filename,arg,before,ok,report in (
        ('检查桌宠.cmd','--self-test','正在离线检查 32 段动画和桌宠界面，请稍候。','离线自检通过。','检查报告.json'),
        ('生成动画缓存.cmd','--prepare-cache','请先退出本版桌宠。需要约 1.6 GiB 额外空间，生成时请勿关窗。','缓存已生成，可以启动桌宠了。','动画缓存检查.json')):
        cmd_file(out,filename,f'''echo {before}
start "" /wait "%~dp0{PRODUCT}.exe" {arg}
if errorlevel 1 (
    echo 未能完成，请检查磁盘空间、目录写入权限和报告。
) else (
    echo {ok}
)
echo 报告在 "%LOCALAPPDATA%\\{PRODUCT}\\检查\\{report}"
pause''')


def copy_list(paths,source,target):
    for relative in paths:
        path=target/relative
        path.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(source/relative,path)


def archive_file(z,path,relative):
    if path.name in FORBIDDEN or path.suffix.lower() in ('.sqlite','.jsonl','.pyc','.log','.bak','.vbs'):
        raise RuntimeError(f'Private or generated file: {relative}')
    if any(k in relative.parts for k in ('.codex','.dsh','__pycache__','.git')):
        raise ValueError(relative)
    ext=path.suffix.lower()
    z.write(path,relative.as_posix(),compress_type=zipfile.ZIP_STORED if ext in ('.webm','.gz') else zipfile.ZIP_DEFLATED,compresslevel=6)


def check_zip(path):
    with zipfile.ZipFile(path) as z:
        bad=z.testzip()
        if bad:raise ValueError(bad)
        if len(set(z.namelist()))!=len(z.namelist()):raise ValueError('Duplicate paths')
        if len([p for p in z.namelist() if p.endswith('.webm') and '透明WebM/' in p])!=32:
            raise RuntimeError('Some animations are missing')


def package(dest):
    dest.mkdir(exist_ok=True,parents=True)
    portable=dest/RUNTIME_NAME
    compact=dest/ARCHIVE_NAME
    source=dest/SOURCE_NAME
    for target in (portable,compact,source):
        if target.exists():raise FileExistsError(f'Choose an empty destination: {target}')
    if not EXE.is_file():raise FileNotFoundError('Build Windows EXE first')
    update_build_info()
    manifest=json.loads((ASSETS/'素材清单.json').read_text(encoding='utf8'))
    items=list(animations(manifest))
    asset_files=[(ASSETS/'素材清单.json').relative_to(ROOT)]
    cache_files=[]
    for item in items:
        video=ASSETS/item['playbackFile']
        index=read_index(CACHE,video,item)
        if not index:raise ValueError('Missing or invalid frame index: '+video.name)
        packet=cache_path(CACHE,item).relative_to(ROOT)
        cache_files.extend([packet,packet.with_suffix('.json')])
        asset_files.append(video.relative_to(ROOT))
    common=[Path(p) for p in DOCS]+[Path('app/white-dragon.ico'),Path('tools/ffmpeg.exe')]+asset_files
    for folder in ('app/sounds','licenses'):
        common+=[f.relative_to(ROOT) for f in sorted((ROOT/folder).rglob('*')) if f.is_file()]
    shutil.copytree(BUILD,portable)
    copy_list(common,ROOT,portable)
    launchers(portable)
    # A transfer only needs the WebMs. It can play immediately, or regenerate
    # the exact same cache without installing Python, using --prepare-cache.
    with zipfile.ZipFile(compact,'x') as z:
        for path in sorted(portable.rglob('*')):
            if path.is_file():archive_file(z,path,Path(PRODUCT)/path.relative_to(portable))
    check_zip(compact)
    copy_list(cache_files,ROOT,portable)
    src=common+[Path(p) for p in ('DEVELOPMENT.md','requirements.txt','requirements-build.txt','.gitignore')]
    src+=[p.relative_to(ROOT) for p in sorted((ROOT/'app').glob('*.py'))]
    src+=[Path('work')/p for p in SCRIPTS]
    src+=[p.relative_to(ROOT) for p in sorted((ROOT/'work/movement-source').glob('*.webm'))]
    with zipfile.ZipFile(source,'x') as z:
        for relative in src:archive_file(z,ROOT/relative,Path('BailongPet-Codex-Source')/relative)
    check_zip(source)
    (dest/'SHA256SUMS.txt').write_text(''.join(
        source_hash(p)+'  '+p.relative_to(dest).as_posix()+'\n' for p in
        (portable/f'{PRODUCT}.exe',compact,source)),encoding='utf8')
    for path in [portable,compact,source]:
        print(path.name,path.stat().st_size if path.is_file() else sum(p.stat().st_size for p in path.rglob('*') if p.is_file()))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--dest',type=Path,default=ROOT/'发布包-CodexLowMemory'/f'release-v{VERSION}')
    package(parser.parse_args().dest.resolve())

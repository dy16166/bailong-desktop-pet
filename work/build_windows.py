"""Build the standalone Windows x64 GUI using an isolated Python environment."""
from pathlib import Path
import os,sys
import struct

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'.build-tools'),str(ROOT/'app')]
from version import VERSION
from make_icon import build_icon
import PyInstaller.__main__

PRODUCT='BailongPetCodexLowMemory'


def main():
    if sys.platform!='win32' or struct.calcsize('P')!=8:raise SystemExit('请使用 64 位 Windows Python')
    os.chdir(ROOT)
    icon=build_icon()
    dest=ROOT/'发布包-CodexLowMemory'/f'build-v{VERSION}'
    work=ROOT/'.build-codex-lowmem'
    work.mkdir(exist_ok=True)
    version_file=work/'windows-version.txt'
    version_file.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=(0,5,1,2), prodvers=(0,5,1,2), mask=0x3f, flags=0,
    OS=0x40004, fileType=1, subtype=0, date=(0,0)),
  kids=[StringFileInfo([StringTable('080404B0',[
    StringStruct('FileDescription','白龙娘 · Codex 低内存独立版'),
    StringStruct('FileVersion','{VERSION}'),
    StringStruct('InternalName','{PRODUCT}'),
    StringStruct('OriginalFilename','{PRODUCT}.exe'),
    StringStruct('ProductName','白龙桌宠 · Codex'),
    StringStruct('ProductVersion','{VERSION}')])]),
    VarFileInfo([VarStruct('Translation',[2052,1200])])])""",encoding='utf-8')
    args=['--noconfirm','--clean','--onedir','--windowed','--noupx','--name',PRODUCT,
          '--icon',str(icon),'--version-file',str(version_file),
          '--distpath',str(dest),'--workpath',str(work/f'work-v{VERSION}'),
          '--specpath',str(work),'--paths',str(ROOT/'app')]
    for module in ('numpy','scipy','matplotlib','tkinter','PyQt5','PyQt6','PySide6.QtMultimedia',
                   'PySide6.QtQml','PySide6.QtQuick','PySide6.QtTest','unittest','pytest','mac_autostart'):
        args.extend(['--exclude-module',module])
    for module in ('autostart','selftest','motion_check','frame_cache','video_frames','prepare_assets',
                   'chat_backend','chat_ui','quota','desktop_task_sync','version','psutil','winsound'):
        args.extend(['--hidden-import',module])
    PyInstaller.__main__.run(args+[str(ROOT/'app/pet.py')])
    print(dest/PRODUCT/(PRODUCT+'.exe'))


if __name__=='__main__':main()

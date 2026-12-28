"""Build, check and index the portable 512px alpha cache one frame at a time."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import gzip
import json
from pathlib import Path
import os
from frame_cache import (FORMAT, SIDE, STRIDE, cache_path, decode_source, frame_count,
                         read_index, read_member, source_hash)
from platform_support import resource_root

ROOT = resource_root()
ASSETS = ROOT / 'outputs/白龙桌宠素材'
CACHE = ROOT / 'app/cache'


def animations(manifest):
    yield manifest['idle']
    for key in ('additionalIdleAnimations','variants','workAnimations','movementAnimations'):
        yield from filter(None, manifest.get(key, ()))
    for key in ('quotaAnimation','dragAnimation','landingAnimation'):
        if manifest.get(key):
            yield manifest[key]


def prepare(item, check=False):
    path = ASSETS / (item.get('playbackFile') or item['file'].replace('.webm','.webp'))
    target = cache_path(CACHE,item)
    meta = target.with_suffix('.json')
    index = read_index(CACHE, path, item)
    if check:
        if index is None:
            raise ValueError(f'Missing or invalid index: {target}')
        with target.open('rb') as stream:
            for i in range(len(index)-1):
                read_member(stream,index,i)
        return 'Verified', item['id'], len(index)-1, target.stat().st_size
    if index:
        return 'Ready', item['id'], len(index)-1, target.stat().st_size
    part = target.with_suffix('.part')
    info = meta.with_suffix('.meta.tmp')
    offsets = [0]
    try:
        with part.open('wb') as stream:
            for raw in decode_source(path):
                if len(raw) != STRIDE:
                    raise ValueError(f'Bad frame: {path}')
                stream.write(gzip.compress(raw,compresslevel=1,mtime=0))
                offsets.append(stream.tell())
        count = len(offsets)-1
        if count != frame_count(item):
            raise ValueError(f'{path}: expected {frame_count(item)} frames, decoded {count}')
        data = {'format':FORMAT, 'size':SIDE, 'sourceSize':path.stat().st_size,
                'sourceSHA256':source_hash(path), 'frames':count, 'offsets':offsets}
        info.write_text(json.dumps(data,separators=(',',':')),encoding='utf-8')
        os.replace(part,target)
        os.replace(info,meta)
    finally:
        part.unlink(missing_ok=True)
        info.unlink(missing_ok=True)
    return 'Prepared',item['id'],count,offsets[-1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true',help='Read and verify every gzip member')
    parser.add_argument('--jobs',type=int,default=min(4,max(1,(os.cpu_count() or 4)//3)))
    args = parser.parse_args()
    manifest = json.loads((ASSETS/'素材清单.json').read_text(encoding='utf-8'))
    items = list(animations(manifest))
    if len({item['id'] for item in items}) != len(items):
        raise ValueError('Duplicate animation ID')
    CACHE.mkdir(exist_ok=True)
    frames = size = 0
    with ThreadPoolExecutor(max_workers=max(1,args.jobs)) as pool:
        for status,name,n,s in pool.map(lambda item: prepare(item,args.verify),items):
            print(f'{status} {name:12s} {n} frames, {s/1048576:.1f} MiB',flush=True)
            frames += n
            size += s
    print(f'{len(items)} clips, {frames} frames, {size/1048576:.1f} MiB')


def prepare_portable(report_dir):
    """Generate optional cached frames from the compressed Windows package."""
    from PySide6.QtCore import QLockFile
    report_dir.mkdir(parents=True,exist_ok=True)
    report=report_dir/'动画缓存检查.json'
    result={'passed':False,'clips':0,'frames':0,'bytes':0}
    lock=QLockFile(str(CACHE/'.build.lock'))
    try:
        CACHE.mkdir(exist_ok=True)
        if not lock.tryLock(0):return 2
        items=list(animations(json.loads((ASSETS/'素材清单.json').read_text(encoding='utf-8'))))
        with ThreadPoolExecutor(max_workers=min(3,max(1,(os.cpu_count() or 3)//3))) as pool:
            for _,name,count,size in pool.map(prepare,items):
                result['clips']+=1;result['frames']+=count;result['bytes']+=size
                report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        result['passed']=result['clips']==len(items)
    except Exception as error:
        result['error']=str(error)
    finally:
        if lock.isLocked():lock.unlock()
    report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return 0 if result['passed'] else 1


if __name__=='__main__':
    main()

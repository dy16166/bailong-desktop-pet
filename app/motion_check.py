"""Opt-in native Windows playback test. Uses no real preferences or Codex data."""
from __future__ import annotations
from pathlib import Path
import json
import os
import random
import sys
import tempfile
import time
import traceback

import psutil
from PySide6.QtCore import QTimer,Qt
from PySide6.QtWidgets import QApplication
from version import VERSION


def run(folder: Path):
    from pet import Pet
    folder.mkdir(parents=True,exist_ok=True)
    app=QApplication([])
    app.setQuitOnLastWindowClosed(False)
    proc=psutil.Process()
    start=time.monotonic()
    report={'passed':False,'version':VERSION,'frozen':bool(getattr(sys,'frozen',False)),
            'platform':app.platformName(),'displayScale':app.primaryScreen().devicePixelRatio(),
            'runs':[]}
    trial=tempfile.TemporaryDirectory(prefix='white-dragon-')
    pet=Pet(services=False,settings_root=trial.name)
    pet.sound_disabled=True
    pet.show()
    app.processEvents()
    screen=app.primaryScreen().availableGeometry()
    queue=[(item,d) for item in pet.movement_slots for d in (1,-1)]
    current={}
    seen=set()
    memory=[]
    random.seed(416)
    def sample():
        info=proc.memory_info()
        memory.append((getattr(info,'private',info.vms),info.rss))
    def save():
        path=folder/'移动实测.json'
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    def finish(error=None):
        if 'elapsedSec' in report:return
        if error:report['error']=error
        report['elapsedSec']=round(time.monotonic()-start,3)
        if memory:
            report['peakSampledPrivateBytes']=max(m[0] for m in memory)
            report['peakSampledWorkingSet']=max(m[1] for m in memory)
        report['passed']=not error and len(report['runs'])==6 and all(r['passed'] for r in report['runs'])
        save()
        pet.close()
        app.quit()
    def next_motion():
        try:
            if not queue:
                finish()
                return
            item,d=queue.pop(0)
            x=screen.left()+52 if d>0 else screen.right()+1-52-pet.width()
            y=screen.top()+max(0,(screen.height()-pet.height())//2)
            pet.move(x,y)
            if not pet.start_movement(item,manual=True) or pet.movement_plan is None:
                raise ValueError('未能规划移动路径')
            a,b=pet.movement_plan
            current.clear();seen.clear()
            current.update(name=item['name'],id=item['id'],direction='left' if d<0 else 'right',
                origin=[a.x(),a.y()],target=[b.x(),b.y()],mirrored=pet.movement_mirrored,
                startMs=item['moveStartMs'],stopMs=item['moveStopMs'],durationMs=item['durationMs'],
                plannedFrames=len(pet.frames),cached=pet.frames.using_cache,
                firstDisplacementMs=None,lastDisplacementMs=None,preRollStill=True,
                tailStill=True,insideScreen=True,monotonic=True,visible=True,
                maxCachedFrames=0,previous=[a.x(),a.y()],capture=False)
        except Exception:finish(traceback.format_exc())
    def observe():
        try:
            sample()
            if not current:return
            r=current
            a,b=r['origin'],r['target']
            pos=[pet.x(),pet.y()]
            if pet.mode!='movement':
                r['end']=pos
                r['framesSelected']=len(seen)
                r['passed']=(r['preRollStill'] and r['tailStill'] and r['visible'] and
                    r['monotonic'] and r['insideScreen'] and r['capture'] and
                    r['end']==b and a[0]!=b[0] and r['firstDisplacementMs'] is not None and
                    r['firstDisplacementMs']>=r['startMs'] and r['lastDisplacementMs']<=r['stopMs']+100 and
                    r['mirrored']==(b[0]<a[0])==(r['direction']=='left') and
                    r['maxCachedFrames']<=8 and r['framesSelected']>=r['plannedFrames']*.85)
                r.pop('previous')
                report['runs'].append(r.copy());save()
                current.clear()
                QTimer.singleShot(150,next_motion)
                return
            seen.add(pet.index)
            elapsed=(time.monotonic()-pet.started)*1000
            r['maxCachedFrames']=max(r['maxCachedFrames'],sum(len(c.resident) for c in pet.cache.values()))
            if not screen.contains(pet.frameGeometry()):r['insideScreen']=False
            if not pet.isVisible():r['visible']=False
            if elapsed<=r['startMs'] and pos!=a:r['preRollStill']=False
            if elapsed>=r['stopMs']+75 and pos!=b:r['tailStill']=False
            if r['previous']!=pos:
                if any((u-v)*(w-z)<0 for u,v,w,z in zip(pos,r['previous'],b,a)):
                    r['monotonic']=False
                if r['firstDisplacementMs'] is None:r['firstDisplacementMs']=round(elapsed)
                r['lastDisplacementMs']=round(elapsed);r['previous']=pos
            if not r['capture'] and elapsed>=(r['startMs']+r['stopMs'])/2:
                r['capture']=pet.grab().save(str(folder/(r['id']+'-'+r['direction']+'.png')))
        except Exception:finish(traceback.format_exc())
    def begin():
        sample()
        report.update(initialPrivateBytes=memory[-1][0],initialWorkingSet=memory[-1][1],
                      frameSize=pet.frame_size,visible=pet.isVisible())
        pet.grab().save(str(folder/'待机实测.png'))
        next_motion()
    pet.tick.timeout.connect(observe)
    QTimer.singleShot(1200,begin)
    QTimer.singleShot(75000,lambda:finish('移动实测超时'))
    app.exec()
    trial.cleanup()
    return 0 if report['passed'] else 1

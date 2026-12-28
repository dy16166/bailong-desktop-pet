"""Regression cases for running next to the original pet and the desktop client."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from PySide6.QtWidgets import QApplication,QPushButton
from PySide6.QtTest import QTest
from pet import Pet
from chat_ui import ChatController
from chat_backend import CodexSession
from platform_support import user_data,state_root

app=QApplication.instance() or QApplication([])


class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.override=patch.dict(os.environ,{'BAILONG_CODEX_LOWMEM_DATA_DIR':self.temp.name})
        self.override.start()
        with patch('pet.STATE_ROOT',Path(self.temp.name)):
            self.p=Pet()
        self.p.tick.stop()
        self.p.sound_disabled=True
        self.c=ChatController(self.p,self.temp.name)
        self.p.chat=self.c

    def tearDown(self):
        self.p.close()
        self.override.stop()
        app.processEvents()
        self.temp.cleanup()

    def test_do_not_inherit_old_data_directory(self):
        with patch.dict(os.environ,{'BAILONG_DATA_DIR':'X:/original-pet'}):
            self.assertEqual(user_data(),Path(self.temp.name))
            self.assertEqual(state_root(),user_data())
            self.assertEqual(Path(self.p.settings.fileName()).parent,user_data())
        with patch.dict(os.environ,{'BAILONG_CODEX_LOWMEM_DATA_DIR':''}):
            self.assertEqual(user_data().name,'BailongPetCodexLowMemory')

    def test_readonly_snapshot_never_resumed_or_used_as_workdir(self):
        c=self.c
        folder=Path(self.temp.name)/'desktop-project'
        synced=c.store.new(folder)
        synced.update(desktopSync=True,threadId='original-desktop-thread')
        c.active=synced
        with patch('quota.find_codex',return_value='codex'),patch.object(
                CodexSession,'run',return_value={'threadId':'pet-thread','text':'收到','transcript':'收到'}):
            c.submit('只发给桌宠的新任务')
            for _ in range(40):
                QTest.qWait(20)
                if not c.busy:break
        self.assertFalse(c.busy)
        self.assertEqual(synced['turns'],[])
        self.assertIsNone(c.worker.thread_id)
        self.assertFalse(folder.exists())
        self.assertEqual(Path(c.active['cwd']),c.default_cwd)
        self.assertEqual(c.active['threadId'],'pet-thread')

    def test_pause_sync_does_not_stop_my_own_task_or_replay(self):
        sync=self.p.desktop_sync
        self.p.task_active=True
        self.c.running_turn={'status':'running'}
        sync.running={'desktop:1'}
        sync.known={'desktop:1':{'thread':'desktop'}}
        self.p.set_task_sync(False)
        self.assertEqual(sync.running,set())
        self.assertTrue(self.p.task_active)
        self.assertFalse(sync.timer.isActive())
        self.assertFalse(self.p.settings.value('syncCodexTasks',True,type=bool))
        self.c.running_turn=None
        with patch.object(sync,'schedule_poll'):
            self.p.set_task_sync(True)
        self.assertTrue(sync.bootstrap)
        self.assertTrue(sync.timer.isActive())
        sync.stop()

    def test_local_finish_preserves_desktop_working_status(self):
        self.p.task_active=True
        self.p.desktop_sync.running={'another-task'}
        self.c.running_turn={'status':'completed'}
        self.c.finish()
        self.assertTrue(self.p.task_active)
        self.p.set_task_sync(False)
        self.assertFalse(self.p.task_active)

    def test_progress_details_follow_most_recent_task(self):
        ids=[]
        self.p.task_progress('任务甲','消息甲',lambda:ids.append(1))
        self.p.task_progress('任务乙','消息乙',lambda:ids.append(2))
        button=next(b for b in self.p.bubble.findChildren(QPushButton) if b.text()=='详情')
        button.click()
        self.assertEqual(ids,[2])

    def test_mode_switch_preserves_draft_and_separates_threads(self):
        c=self.c
        original=c.store.new(self.temp.name)
        original.update(threadId='work-thread',turns=[{'status':'completed','created':'now','prompt':'ok','result':'ok'}])
        c.active=original
        c.composer.editor.setPlainText('草稿')
        c.composer.modes.chat.click()
        self.assertEqual(c.mode,'chat')
        self.assertTrue(c.window.modes.chat.isChecked())
        self.assertEqual(c.composer.editor.toPlainText(),'草稿')
        self.assertIsNone(c.active['threadId'])
        self.assertEqual(original['threadId'],'work-thread')
        self.assertEqual(c.active['mode'],'chat')
        c.select(original['id'])
        self.assertEqual(c.mode,'work')
        self.assertTrue(c.composer.modes.work.isChecked())
        self.assertFalse(c.composer.modes.chat.isChecked())

    def test_background_sync_defers_chat_windows_until_opened(self):
        self.c.shutdown()
        self.p.chat=None
        sync=self.p.desktop_sync
        snap=dict(key='sync:1',thread='sync',actual='sync',turn='1',title='测试',cwd=self.temp.name,
            status='inProgress',error=None,started=sync.born,messages=[],final='',alerts=[],step='')
        sync.poll([snap])
        self.assertIsNone(self.p.chat)
        self.assertEqual(len(sync.running),1)
        self.assertTrue(self.p.bubble.isVisible())
        snap.update(status='completed',final='完成测试')
        sync.poll([snap])
        self.assertIsNone(self.p.chat)
        self.assertEqual(len(sync.running),0)
        self.assertTrue(self.p.bubble.isVisible())
        cid=sync.known[snap['key']]['chat_id']
        ctrl=self.p.chat_controller()
        self.assertIs(ctrl.store,sync.store)
        self.assertIsNone(ctrl.active)
        ctrl.select(cid)
        self.assertEqual(ctrl.active['turns'][0]['result'],'完成测试')
        self.assertIsNone(ctrl.active.get('threadId'))
        self.assertIn('只读',ctrl.window.path_label.text())

    def test_history_renders_literally(self):
        c=self.c
        chat=c.store.new(self.temp.name)
        chat['turns'].append({'prompt':'<html> & {{}}','created':'现在','events':[],
                              'status':'completed','result':'<b>完成</b>','output':'<b>完成</b>'})
        c.active=chat
        c.render()
        self.assertIn('<html> & {{}}',c.window.view.toPlainText())
        self.assertEqual(c.window.view.toPlainText().count('<b>完成</b>'),1)


if __name__=='__main__':unittest.main()

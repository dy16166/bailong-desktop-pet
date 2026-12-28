"""Pet composer, local transcript window and a background Codex worker."""
import html
import json
from pathlib import Path
import queue
import threading

from PySide6.QtCore import Qt, QThread, Signal, QObject, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QPlainTextEdit, QTextBrowser, QListWidget, QSplitter, QFileDialog, QMessageBox,
    QInputDialog, QDialog, QDialogButtonBox)

from chat_backend import HistoryStore, CodexSession, TaskCancelled

FLAGS = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
STYLE = '''
QWidget {font-family:"Microsoft YaHei UI","Segoe UI";font-size:12px;color:#372e4b;background:#faf9fe;}
QLabel {background:transparent;}
QPushButton {background:#f3effb;border:1px solid #e4ddf2;border-radius:7px;padding:6px 11px;color:#534470;}
QPushButton:hover {background:#eae2fb;border-color:#cfc2e9;}
QPushButton:pressed {background:#ddd1f5;}
QPushButton:disabled {color:#a198af;background:#f1eff5;}
QPushButton#primary {background:#7051a0;color:white;border:1px solid #7051a0;font-weight:600;}
QPushButton#primary:hover {background:#60418f;}
QPushButton#primary:disabled {background:#b3a5c9;border-color:#b3a5c9;}
QPushButton#close {background:transparent;border:0;color:#7f7393;font-size:17px;padding:0;}
QPushButton#close:hover {background:#eee7f7;}
QPushButton#mode {font-size:11px;padding:2px 4px;border:0;background:transparent;color:#7a6a91;}
QPushButton#mode:hover {background:#eee8f9;}
QPushButton#mode:checked {background:#e5daf8;color:#503381;font-weight:600;}
QLabel#status {color:#493667;font-weight:600;}
QLabel#path {color:#726585;font-size:12px;}
QPlainTextEdit,QTextBrowser,QListWidget {background:#ffffff;border:1px solid #e2dced;border-radius:10px;padding:9px;selection-background-color:#e7dafa;selection-color:#332447;}
QPlainTextEdit:focus {border-color:#a68bcc;}
QListWidget {outline:none;padding:6px;color:#514364;}
QListWidget::item {padding:9px 6px;border-radius:6px;}
QListWidget::item:hover {background:#f6f2fc;}
QListWidget::item:selected {background:#eee7fb;color:#513976;}
QSplitter::handle {background:transparent;width:8px;}
QToolTip {color:#392d4c;background:#fffeff;border:1px solid #dbd1e8;padding:5px;}
'''


class ModeSwitch(QWidget):
    changed=Signal(str)

    def __init__(self):
        super().__init__()
        row=QHBoxLayout(self);row.setContentsMargins(0,0,0,0);row.setSpacing(1)
        self.chat=QPushButton('聊天');self.work=QPushButton('工作')
        self.chat.setToolTip('只读聊天。切换模式会分开会话，保留输入草稿。')
        self.work.setToolTip('在任务文件夹中工作。切换模式会分开会话，保留输入草稿。')
        for button,mode in ((self.chat,'chat'),(self.work,'work')):
            button.setObjectName('mode');button.setFixedSize(38,22)
            button.setCheckable(True);button.setAutoExclusive(True)
            button.clicked.connect(lambda checked=False,value=mode:self.changed.emit(value))
            row.addWidget(button)
        self.setFixedSize(77,22)
        self.set_mode('work')

    def set_mode(self,mode):
        (self.chat if mode=='chat' else self.work).setChecked(True)


class Composer(QWidget):
    send = Signal(str)
    closed = Signal()
    history = Signal()
    stop = Signal()
    folder = Signal()
    new_chat = Signal()

    def __init__(self):
        super().__init__(None, FLAGS)
        self.setWindowTitle('白龙娘 · 对话模式')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(280, 152)
        self.setStyleSheet(STYLE+'''
            QPushButton {padding:5px 4px;font-size:11px;}
            QPlainTextEdit {padding:5px 7px;border-radius:8px;}
        ''')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 7, 9, 9)
        layout.setSpacing(5)
        head = QHBoxLayout()
        head.setSpacing(4)
        self.avatar=QLabel();self.avatar.setFixedSize(24,24)
        head.addWidget(self.avatar)
        self.status=QLabel('白龙娘')
        self.status.setObjectName('status');self.status.setMinimumWidth(0)
        head.addWidget(self.status,1)
        self.modes=ModeSwitch();head.addWidget(self.modes)
        close=QPushButton('×');close.setObjectName('close');close.setFixedSize(22,22)
        close.setAccessibleName('收起对话框');close.setToolTip('收起对话框')
        close.clicked.connect(self.close);head.addWidget(close);layout.addLayout(head)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText('把想做的事告诉我吧…\nCtrl+Enter 发送，Enter 换行')
        layout.addWidget(self.editor, 1)
        row = QHBoxLayout()
        row.setSpacing(3)
        self.folder_button = QPushButton('文件夹'); self.folder_button.clicked.connect(self.folder)
        history = QPushButton('历史'); history.clicked.connect(self.history)
        self.stop_button = QPushButton('停止'); self.stop_button.clicked.connect(self.stop);self.stop_button.hide()
        self.new_button=QPushButton('新对话');self.new_button.clicked.connect(self.new_chat)
        self.send_button = QPushButton('发送');self.send_button.clicked.connect(lambda:self.stop.emit() if self.send_button.text()=='停止' else self.submit())
        self.send_button.setObjectName('primary')
        self.send_button.setMinimumWidth(60)
        for button in (self.folder_button, history, self.new_button, self.send_button):row.addWidget(button)
        layout.addLayout(row)
        from PySide6.QtGui import QShortcut, QKeySequence
        self.shortcut = QShortcut(QKeySequence('Ctrl+Return'), self)
        self.shortcut.activated.connect(self.submit)

    def paintEvent(self,event):
        painter=QPainter(self);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor('#fbf9ff'));painter.setPen(QPen(QColor('#d9cfe9'),1))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(.6,.6,-.6,-.6),14,14)

    def submit(self):
        text = self.editor.toPlainText().strip()
        if text and self.send_button.isEnabled() and self.send_button.text()!='停止':
            self.send.emit(text)

    def busy(self, value):
        self.send_button.setText('停止' if value else '发送')
        self.folder_button.setEnabled(not value)
        self.new_button.setEnabled(not value)
        self.modes.setEnabled(not value)
        self.status.setText('正在处理…' if value else '白龙娘')

    def closeEvent(self, event):
        self.hide(); self.closed.emit(); event.ignore()


class ChatWindow(QWidget):
    selected = Signal(str)
    new_chat = Signal()
    send = Signal(str)
    stop = Signal()
    folder = Signal()

    def __init__(self):
        super().__init__(None, Qt.WindowType.Window)
        self.setWindowTitle('白龙娘 · Codex低内存独立版 · 历史对话')
        self.resize(940, 680)
        self.setMinimumSize(580, 440)
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16,14,16,14);layout.setSpacing(10)
        toolbar = QHBoxLayout()
        self.avatar=QLabel();self.avatar.setFixedSize(34,34)
        toolbar.addWidget(self.avatar)
        brand=QLabel('白龙娘  ·  对话');brand.setObjectName('status');brand.setStyleSheet('font-size:15px;')
        toolbar.addWidget(brand);toolbar.addSpacing(12)
        new = QPushButton('新对话'); new.clicked.connect(self.new_chat)
        self.folder_button = QPushButton('选择任务文件夹'); self.folder_button.clicked.connect(self.folder)
        self.status = QLabel('历史保存在本机');self.status.setObjectName('path');self.status.setMinimumWidth(0)
        toolbar.addWidget(self.status,1)
        self.modes=ModeSwitch();toolbar.addWidget(self.modes);toolbar.addSpacing(10)
        toolbar.addWidget(self.folder_button);toolbar.addWidget(new)
        layout.addLayout(toolbar)
        split = QSplitter()
        self.list = QListWidget(); self.list.setMaximumWidth(250)
        self.list.currentItemChanged.connect(lambda item, old: self.selected.emit(item.data(Qt.ItemDataRole.UserRole)) if item else None)
        self.view = QTextBrowser(); self.view.setOpenExternalLinks(False);self.view.setOpenLinks(False)
        split.addWidget(self.list);split.addWidget(self.view);split.setSizes([210, 700]);layout.addWidget(split, 1)
        self.editor = QPlainTextEdit();self.editor.setMaximumHeight(90)
        self.editor.setPlaceholderText('主人，我们接着聊吧… Ctrl+Enter 发送')
        layout.addWidget(self.editor)
        row = QHBoxLayout();self.path_label = QLabel();self.path_label.setObjectName('path')
        self.path_label.setTextFormat(Qt.TextFormat.PlainText)
        self.path_label.setWordWrap(True);row.addWidget(self.path_label, 1)
        self.stop_button = QPushButton('停止任务');self.stop_button.clicked.connect(self.stop);self.stop_button.hide()
        self.send_button = QPushButton('发送');self.send_button.clicked.connect(self.submit)
        self.send_button.setObjectName('primary');self.send_button.setMinimumWidth(92)
        row.addWidget(self.stop_button);row.addWidget(self.send_button);layout.addLayout(row)
        from PySide6.QtGui import QShortcut, QKeySequence
        self.shortcut = QShortcut(QKeySequence('Ctrl+Return'), self); self.shortcut.activated.connect(self.submit)

    def submit(self):
        text=self.editor.toPlainText().strip()
        if text and self.send_button.isEnabled():self.send.emit(text)

    def busy(self, value):
        self.send_button.setEnabled(not value);self.folder_button.setEnabled(not value)
        self.stop_button.setVisible(value)
        self.modes.setEnabled(not value)
        self.status.setText('正在处理…' if value else '历史保存在本机')

    def closeEvent(self, event):
        # Closing this primary window must not quit the Tool-type desktop pet.
        self.hide();event.ignore()


class TaskWorker(QThread):
    event = Signal(str, object)
    ready = Signal(object)
    failed = Signal(str, bool)
    request = Signal(str, object)

    def __init__(self, cwd, thread_id, prompt, parent=None, mode='work', session=None):
        super().__init__(parent)
        self.cancel = threading.Event();self.responses=queue.Queue()
        self.cwd, self.thread_id, self.prompt = cwd, thread_id, prompt
        self.mode=mode;self.session=session

    def ask(self, method, params):
        self.request.emit(method, params)
        while not self.cancel.is_set():
            try:return self.responses.get(timeout=.1)
            except queue.Empty:continue
        raise TaskCancelled('主人，我先停下来啦。')

    def run(self):
        session=self.session or CodexSession(self.cwd,self.thread_id,self.cancel,self.event.emit,self.ask,mode=self.mode)
        self.session=session
        session.cancel=self.cancel;session.emit=self.event.emit;session.ask=self.ask
        try:self.ready.emit(session.run(self.prompt))
        except TaskCancelled as error:session.close();self.failed.emit(str(error), True)
        except Exception as error:session.close();self.failed.emit(str(error), False)


class ChatController(QObject):
    def __init__(self, pet, directory=None, store=None):
        super().__init__(pet)
        self.pet=pet;self.store=store if store is not None else HistoryStore(directory)
        self.composer=Composer();self.window=ChatWindow()
        self.mode='work'
        for widget in (self.composer,self.window):
            widget.avatar.setPixmap(pet.windowIcon().pixmap(widget.avatar.size()))
            widget.modes.changed.connect(self.choose_mode)
            widget.setWindowIcon(pet.windowIcon())
        self.active=None;self.running_chat=None;self.running_turn=None;self.worker=None
        self.approval_dialog=None;self.enabled=False;self.closing=False
        self.dirty=False;self.save_error_shown=False
        self.default_cwd=self.store.directory/'任务文件'
        self.save_timer=QTimer(self);self.save_timer.setInterval(1000);self.save_timer.timeout.connect(self.flush);self.save_timer.start()
        self.render_timer=QTimer(self);self.render_timer.setSingleShot(True);self.render_timer.setInterval(80);self.render_timer.timeout.connect(self.render)
        self.composer.send.connect(self.submit);self.window.send.connect(self.submit)
        self.composer.closed.connect(self.hide)
        self.composer.history.connect(self.open_history)
        self.composer.new_chat.connect(self.new_chat)
        self.preview_timer=QTimer(self);self.preview_timer.setInterval(180);self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self.preview_reply)
        self.latest_preview_kind='output'
        self.window.selected.connect(self.select)
        self.window.new_chat.connect(self.new_chat)
        for source in (self.composer,self.window):
            source.stop.connect(self.stop);source.folder.connect(self.choose_folder)
        # A synced desktop task is a read-only snapshot. Never resume its thread.
        self.active=next((c for c in reversed(self.store.conversations) if not c.get('desktopSync')),None)
        self.update_mode((self.active or {}).get('mode','work'))
        self.release_timer=QTimer(self);self.release_timer.setSingleShot(True)
        self.release_timer.setInterval(60000);self.release_timer.timeout.connect(self.release_idle_session)
        self.refresh_list()

    @property
    def busy(self):return self.running_turn is not None

    def update_mode(self,mode):
        self.mode='chat' if mode=='chat' else 'work'
        for widget in (self.composer,self.window):
            widget.modes.set_mode(self.mode)
        self.composer.editor.setPlaceholderText(
            ('想和我聊些什么？' if self.mode=='chat' else '把想做的事告诉我吧…')+
            '\nCtrl+Enter 发送，Enter 换行')

    def choose_mode(self,mode):
        if self.busy or mode==self.mode:return
        # Keep unsent text, but never carry privileges or a thread across modes.
        if self.active and not self.active.get('desktopSync'):
            if self.active.get('turns') or self.active.get('threadId'):
                self.active=self.store.new(self.own_folder(),mode=mode)
            else:
                self.active['mode']=mode
                self.dirty=True
        self.update_mode(mode);self.refresh_list()
        self.composer.status.setText('只读聊天' if mode=='chat' else '文件夹工作')

    def release_idle_session(self):
        if self.busy or not self.worker:return
        if self.worker.isRunning():
            self.release_timer.start(1000)
            return
        session=getattr(self.worker,'session',None)
        if session:session.close()

    def own_folder(self):
        if self.active and not self.active.get('desktopSync'):
            return self.active['cwd']
        return self.default_cwd

    def toggle(self):
        if self.enabled:self.hide()
        else:
            self.enabled=True;self.composer.show();self.pet.ensure_on_screen();self.position()
            self.composer.activateWindow();self.composer.editor.setFocus()
            self.pet.sync_dialogue_visibility()

    def hide(self):
        self.enabled=False;self.composer.hide()

    def position(self):
        if self.enabled:
            self.composer.move(self.pet.x()+(self.pet.width()-self.composer.width())//2,self.pet.y()+self.pet.height()+8)

    def flush(self):
        if not self.dirty:return
        try:self.store.save();self.dirty=False
        except OSError as error:
            self.composer.status.setText('主人，记忆暂时存不下啦，请看看磁盘空间')
            if not self.save_error_shown:
                self.save_error_shown=True
                QMessageBox.warning(self.window,'历史保存失败','主人，这段话我还记得，但暂时没能存进电脑里：'+str(error))

    def refresh_list(self):
        from PySide6.QtWidgets import QListWidgetItem
        self.window.list.blockSignals(True);self.window.list.clear()
        for chat in reversed(self.store.conversations):
            item=QListWidgetItem(chat['title']);item.setData(Qt.ItemDataRole.UserRole,chat['id']);self.window.list.addItem(item)
            if self.active and chat['id']==self.active['id']:self.window.list.setCurrentItem(item)
        self.window.list.blockSignals(False);self.render()

    def select(self, chat_id):
        self.active=next((c for c in self.store.conversations if c['id']==chat_id),None)
        if self.active and not self.active.get('desktopSync'):
            self.update_mode(self.active.get('mode','work'))
            self.composer.status.setText('白龙娘' if not self.busy else '正在处理…')
        self.render()

    def new_chat(self):
        if self.busy:
            self.pet.say('主人，手头这件事还没忙完呢，完成或停止后，我们再开一段新对话好不好？');return
        self.active=self.store.new(self.own_folder(),mode=self.mode)
        self.refresh_list();self.window.editor.clear();self.composer.editor.clear()
        self.composer.status.setText('新对话')

    def choose_folder(self):
        if self.busy:return
        folder=QFileDialog.getExistingDirectory(self.window if self.window.isVisible() else self.composer,'选择任务文件夹',str(self.own_folder()))
        if folder:
            # A different project gets its own Codex context.
            self.update_mode('work');self.active=self.store.new(folder,mode=self.mode);self.refresh_list()
            self.composer.status.setText('文件夹工作')
            self.composer.folder_button.setToolTip(folder)

    def submit(self, prompt):
        if self.busy or self.closing:return
        from quota import find_codex
        try:
            find_codex()
            if self.active is None or self.active.get('desktopSync'):
                self.active=self.store.new(self.default_cwd,mode=self.mode)
            directory=Path(self.active['cwd'])
            if directory==self.default_cwd or self.active.get('mode','work')=='work':
                directory.mkdir(parents=True,exist_ok=True)
            elif not directory.is_dir():
                raise FileNotFoundError('原对话目录不存在，请开新对话或重新选择文件夹。')
        except Exception as error:
            self.pet.say('唔，主人，我暂时没能连上Codex：'+str(error),10000);return
        if self.worker and self.worker.isRunning():return
        self.release_timer.stop()
        turn={'prompt':prompt,'created':HistoryStore.now(),'status':'running','output':'','result':'','events':[]}
        self.active['turns'].append(turn)
        if len(self.active['turns'])==1:self.active['title']=prompt.replace('\n',' ')[:28]
        self.running_chat=self.active;self.running_turn=turn
        self.dirty=True;self.flush();self.refresh_list()
        self.composer.editor.clear();self.window.editor.clear()
        self.composer.busy(True);self.window.busy(True)
        self.pet.task_started()
        if not self.pet.task_bubbles_disabled:
            self.pet.say('主人，我收到啦！这就认真帮你处理。',4000)
            self.pet.bubble.is_task_bubble=True
        previous=getattr(self.worker,'session',None) if self.worker else None
        if self.worker:
            self.worker.session=None
            self.worker.deleteLater()
        mode=self.active.get('mode','work')
        if previous and (previous.thread_id!=self.active.get('threadId') or previous.mode!=mode):previous.close();previous=None
        self.worker=TaskWorker(self.active['cwd'],self.active.get('threadId'),prompt,self,mode=mode,session=previous)
        self.worker.event.connect(self.receive);self.worker.ready.connect(self.completed);self.worker.failed.connect(self.failed)
        self.worker.request.connect(self.request);self.worker.start()

    def receive(self, kind, value):
        if not self.running_turn:return
        if kind=='thread':self.running_chat['threadId']=value
        elif kind=='output':
            self.running_turn['output']=value
            self.latest_preview_kind='output'
            if not self.preview_timer.isActive():self.preview_timer.start()
        elif kind in ('summary','summary_update'):
            self.running_turn['summary']=str(value) if kind=='summary_update' else self.running_turn.get('summary','')+str(value)
            self.latest_preview_kind='summary'
            if not self.preview_timer.isActive():self.preview_timer.start()
        elif kind=='progress':
            events=self.running_turn['events'];events.append(str(value));self.running_turn['events']=events[-250:]
            self.latest_preview_kind='progress'
            if not self.preview_timer.isActive():self.preview_timer.start()
        self.dirty=True
        if not self.render_timer.isActive():self.render_timer.start()

    def preview_reply(self):
        if not self.running_turn:return
        kind=self.latest_preview_kind
        if kind=='summary':
            text=self.running_turn.get('summary','');title='主人，我正在理清思路…（公开摘要）'
        elif kind=='progress':
            text='\n\n'.join(self.running_turn.get('events',[])[-2:]);title='主人，我忙到这一步啦…'
        else:
            text=self.running_turn.get('output','');title='主人，我正在回复你…'
        if text:
            chat_id=self.running_chat['id']
            self.pet.task_progress(title,text,lambda:self.open_history(chat_id))

    def finish(self):
        self.preview_timer.stop()
        if not self.pet.desktop_sync.running:self.pet.task_finished()
        self.running_turn=None;self.running_chat=None
        if self.worker and not self.closing:self.release_timer.start(60000)
        self.composer.busy(False);self.window.busy(False)
        self.dirty=True;self.flush();self.render()

    def completed(self, result):
        if not self.running_turn:return
        chat=self.running_chat
        self.running_turn.update(status='completed',result=result['text'],output=result['transcript'])
        self.running_chat['threadId']=result['threadId']
        self.finish()
        self.pet.task_completed(result['text'],lambda:self.open_history(chat['id']))

    def failed(self, error, cancelled):
        if not self.running_turn:return
        chat=self.running_chat
        self.running_turn.update(status='interrupted' if cancelled else 'failed',error=error)
        self.finish()
        self.pet.task_result('主人，我先停下来啦。' if cancelled else '唔，主人，这次遇到一点困难，还没有完成。',error,lambda:self.open_history(chat['id']))

    def stop(self):
        if self.worker and self.worker.isRunning():
            self.worker.cancel.set();self.composer.status.setText('主人，我正在收好手头的工作…')
            if self.approval_dialog:self.approval_dialog.reject()

    def request(self, method, params):
        worker=self.worker
        if not worker or worker.cancel.is_set():
            if worker:worker.responses.put(None)
            return
        if method in ('item/commandExecution/requestApproval','item/fileChange/requestApproval'):
            box=QMessageBox(self.window if self.window.isVisible() else self.composer)
            self.approval_dialog=box;box.setWindowTitle('主人，这一步想请你点点头')
            box.setText('主人，我需要执行下面这一步操作。' if 'commandExecution' in method else '主人，我需要修改这些文件。')
            box.setInformativeText(str(params.get('reason') or '请主人看看具体内容，再决定要不要让我继续哦。'))
            box.setDetailedText(json.dumps(params,ensure_ascii=False,indent=2))
            allow=box.addButton('允许这一次',QMessageBox.ButtonRole.AcceptRole)
            reject=box.addButton('拒绝',QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(reject);box.setEscapeButton(reject);box.exec()
            result={'decision':'accept' if box.clickedButton()==allow and not worker.cancel.is_set() else 'decline'}
            self.approval_dialog=None;worker.responses.put(result)
        elif method=='item/tool/requestUserInput':
            answers={}
            for question in params.get('questions',[]):
                options=[o['label'] for o in question.get('options') or []]
                dialog=QInputDialog(self.window if self.window.isVisible() else self.composer)
                self.approval_dialog=dialog;dialog.setWindowTitle(question.get('header','主人，我想再问清楚一点'))
                dialog.setLabelText(question['question'])
                if options:dialog.setComboBoxItems(options);dialog.setComboBoxEditable(True)
                if question.get('isSecret'):
                    from PySide6.QtWidgets import QLineEdit
                    dialog.setTextEchoMode(QLineEdit.EchoMode.Password)
                accepted=dialog.exec()==QDialog.DialogCode.Accepted
                if options:
                    from PySide6.QtWidgets import QComboBox
                    text=dialog.findChild(QComboBox).currentText()
                else:text=dialog.textValue()
                if not accepted:self.stop();break
                answers[question['id']]={'answers':[text]}
            self.approval_dialog=None;worker.responses.put({'answers':answers})
        elif method=='item/permissions/requestApproval':
            # Permission-profile expansion is not implemented by this client.
            self.receive('progress','主人，这一步需要更大的访问权限，我现在还不能处理，所以没有放行哦。')
            worker.responses.put({'permissions':{},'scope':'turn'})
        else:
            self.receive('progress','主人，这种操作我还没学会呢：'+method)
            worker.responses.put(None)

    def open_history(self, chat_id=None):
        if isinstance(chat_id,str):self.select(chat_id)
        self.refresh_list();self.window.show();self.window.raise_();self.window.activateWindow()

    def render(self):
        chat=self.active
        if not chat:
            self.window.view.setPlainText('主人，我在这里等你呀。把想做的事写在下方，我们就可以开始啦。')
            self.window.path_label.setText('我会把任务文件放在这里：'+str(self.default_cwd));return
        if chat.get('desktopSync'):
            self.window.path_label.setText('Codex 同步记录 · 只读。发送消息会另开桌宠对话。')
        else:
            self.window.path_label.setText('任务文件夹：'+chat['cwd'])
        def block(title,text,color='#38294d'):
            return ('<p style="margin-top:14px;margin-bottom:5px;font-weight:600;color:'+color+'">'+
                    html.escape(str(title))+'</p><p style="margin-top:0px;margin-bottom:10px;white-space:pre-wrap;color:#433a56">'+
                    html.escape(str(text))+'</p>')
        content=[]
        for turn in chat['turns']:
            content.append(block('主人 · '+turn['created'],turn['prompt'],'#6f4697'))
            if turn.get('summary'):content.append(block('思考摘要（公开）',turn['summary']))
            if turn.get('events'):content.append(block('执行记录','\n\n'.join(turn['events'])))
            output=turn.get('output','')
            result=turn.get('result','')
            if turn['status']=='completed' and result and output.endswith(result):
                output=output[:-len(result)].rstrip()
            if output:content.append(block('白龙娘 · 给主人的进展',output))
            if turn['status']=='completed':
                content.append(block('主人，完成啦！',turn.get('result','')))
            elif turn['status']=='running':content.append(block('主人，我正在努力处理呢…','进展都会写在这里哦。如果主人想让我先停一停，点击“停止任务”就好。'))
            else:content.append(block('主人，我先停下来啦' if turn['status']=='interrupted' else '主人，这件事还没做完呢',turn.get('error','')))
        bar=self.window.view.verticalScrollBar();at_bottom=bar.value()>=bar.maximum()-20;old=bar.value()
        self.window.view.setHtml(''.join(content) or '<p>主人，把想做的事写在下面吧，我准备好啦。</p>')
        bar.setValue(bar.maximum() if at_bottom else min(old,bar.maximum()))

    def shutdown(self):
        self.closing=True;self.stop();self.save_timer.stop();self.render_timer.stop()
        self.release_timer.stop()
        if self.worker and self.worker.isRunning():self.worker.wait(5000)
        if self.worker and not self.worker.isRunning() and getattr(self.worker,'session',None):self.worker.session.close()
        self.preview_timer.stop()
        self.flush();self.composer.hide();self.window.hide()
        return not self.worker or not self.worker.isRunning()

"""Run a quiet, offline, isolated suite. No user's pet or Codex data is modified."""
import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def main():
    os.chdir(ROOT)
    with tempfile.TemporaryDirectory(prefix='bailong-offline-tests-') as temp:
        os.environ.update(QT_QPA_PLATFORM='offscreen',
            QT_QPA_FONTDIR=str(Path(os.environ.get('SystemRoot','C:/Windows'))/'Fonts'),
            QT_LOGGING_RULES='qt.qpa.*=false',
            BAILONG_CODEX_LOWMEM_DATA_DIR=str(Path(temp)/'pet'),
            CODEX_HOME=str(Path(temp)/'empty-codex'))
        from PySide6.QtCore import qInstallMessageHandler
        def handler(kind,context,message):
            if not message.startswith('This plugin does not support'):
                print(message,file=sys.stderr)
        qInstallMessageHandler(handler)
        with patch("winsound.PlaySound"):
            suite=unittest.defaultTestLoader.discover(str(ROOT/'app'))
            result=unittest.TextTestRunner(verbosity=2 if '-v' in sys.argv else 1).run(suite)
            return 0 if result.wasSuccessful() else 1

if __name__=='__main__':sys.exit(main())

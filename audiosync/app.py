import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox
from .settings import SettingsManager
from .ui import MainWindow
from .tray import SystemTrayManager


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('AudioSync')
    app.setQuitOnLastWindowClosed(False)
    directory = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'AudioSync'
    directory.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(directory / 'instance.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None, 'AudioSync', 'AudioSync jest już uruchomiony / already running. Sprawdź zasobnik / check the tray.')
        return
    handler = RotatingFileHandler(directory / 'audiosync.log', maxBytes=2_000_000, backupCount=3, encoding='utf-8')
    logging.basicConfig(level=logging.INFO, handlers=[handler], format='%(asctime)s %(levelname)s %(threadName)s %(message)s')
    window = MainWindow(SettingsManager())
    window.tray = SystemTrayManager(window)
    window.show()
    try:
        app.exec()
    finally:
        window.engine.stop()
        if window.engine.thread:
            window.engine.thread.join(10)
        window.pool.shutdown(wait=True, cancel_futures=True)
        lock.unlock()

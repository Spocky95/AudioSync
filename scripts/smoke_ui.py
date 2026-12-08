"""Offscreen render and interaction smoke test, without changing endpoint volume."""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from pathlib import Path
import tempfile
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFontDatabase
from audiosync.settings import SettingsManager
from audiosync.ui import MainWindow

app = QApplication([])
QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
with tempfile.TemporaryDirectory() as directory:
    window = MainWindow(SettingsManager(Path(directory) / 'settings.json'))
    window.show()
    def finish():
        print('scan complete', flush=True)
        assert window.devices, window.error.text()
        window.grab().save('ui-preview.png')
        print('render complete', flush=True)
        window.theme.setCurrentIndex(1)
        app.processEvents()
        Path('build').mkdir(exist_ok=True)
        window.grab().save('build/light-preview.png')
        window.advanced.show()
        window.resize(1060, 1150)
        app.processEvents()
        window.grab().save('build/light-advanced-preview.png')
        window.mode.setCurrentIndex(1)
        window.language.setCurrentIndex(1)
        window.theme.setCurrentIndex(1)
        window.store_profile()
        print('profile saved', flush=True)
        assert window.settings.data['profiles']
        window.pool.shutdown(wait=True)
        window.quitting = True
        app.quit()
    QTimer.singleShot(2500, finish)
    app.exec()

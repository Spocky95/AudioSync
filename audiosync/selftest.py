"""Explicit packaged smoke test; isolated settings, no sound or registry writes."""
def run(report_path: str) -> None:
    import os
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    import json
    import tempfile
    from pathlib import Path
    import numpy as np
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFontDatabase
    from .ui import MainWindow
    from .settings import SettingsManager
    from .dsp import AudioResampler
    report = Path(report_path)
    app = QApplication([])
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    with tempfile.TemporaryDirectory(dir=report.parent) as directory:
        window = MainWindow(SettingsManager(Path(directory) / 'settings.json'))
        window.show()
        attempts = 0
        def finish():
            nonlocal attempts
            attempts += 1
            if window.scan_future is not None and attempts < 100:
                QTimer.singleShot(100, finish)
                return
            try:
                resampler = AudioResampler(44100, 48000, 2)
                result = resampler.process(np.zeros((4410, 2), dtype='float32'), 1.)
                window.grab().save(str(report.with_suffix('.png')))
                report.write_text(json.dumps({'devices': [d.name for d in window.devices],
                    'error': window.error.text(), 'resampled_frames': len(result),
                    'ui': 'rendered'}, indent=2), encoding='utf-8')
            finally:
                window.quitting = True
                window.pool.shutdown(wait=True)
                app.quit()
        QTimer.singleShot(100, finish)
        app.exec()

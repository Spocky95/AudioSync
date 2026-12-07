from PySide6.QtWidgets import QSystemTrayIcon, QMenu


class SystemTrayManager:
    def __init__(self, window):
        self.window = window
        self.icon = QSystemTrayIcon(window.windowIcon(), window)
        self.icon.setToolTip('AudioSync')
        self.menu = QMenu(window)
        self.open_action = self.menu.addAction('AudioSync')
        self.open_action.triggered.connect(self.show)
        self.stop_action = self.menu.addAction('Stop')
        self.stop_action.triggered.connect(window.engine.stop)
        self.exit_action = self.menu.addAction(window.tr2('Zakończ', 'Quit'))
        self.exit_action.triggered.connect(window.quit_app)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(lambda reason: self.show() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.icon.show()

    def show(self):
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def available(self):
        return QSystemTrayIcon.isSystemTrayAvailable()

    def notify(self, message):
        self.icon.showMessage('AudioSync', message, QSystemTrayIcon.MessageIcon.Warning, 5000)

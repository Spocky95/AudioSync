from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation
from PySide6.QtGui import QIcon, QPalette, QColor
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QSlider, QSpinBox, QProgressBar, QGroupBox,
    QFormLayout, QCheckBox, QMessageBox, QScrollArea, QGraphicsOpacityEffect)
from .devices import DeviceManager
from .engine import AudioEngine, RouteConfig


def asset(name: str) -> str:
    return str(Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent)) / 'assets' / name)


class DeviceCard(QGroupBox):
    def __init__(self, title: str):
        super().__init__(title)
        layout = QVBoxLayout(self)
        self.device = QComboBox()
        self.device.setMinimumContentsLength(22)
        self.device.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        layout.addWidget(self.device)
        self.connection = QLabel('—')
        layout.addWidget(self.connection)
        self.meter = QProgressBar()
        self.meter.setRange(0, 1000)
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(7)
        layout.addWidget(self.meter)
        self.volume_label = QLabel()
        layout.addWidget(self.volume_label)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(100)
        layout.addWidget(self.volume)
        self.mute = QCheckBox()
        layout.addWidget(self.mute)
        row = QHBoxLayout()
        self.delay_label = QLabel()
        row.addWidget(self.delay_label)
        self.delay = QSpinBox()
        self.delay.setRange(0, 1000)
        self.delay.setSuffix(' ms')
        row.addWidget(self.delay)
        self.quick_buttons = []
        for step in (-10, -1, 1, 10):
            button = QPushButton(f'{step:+}')
            button.setMaximumWidth(45)
            button.clicked.connect(lambda checked=False, s=step: self.delay.setValue(self.delay.value() + s))
            row.addWidget(button)
            self.quick_buttons.append(button)
        layout.addLayout(row)
        self.detail = QLabel('—')
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)


class MainWindow(QMainWindow):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.engine = AudioEngine()
        self.manager = DeviceManager()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='DeviceScan')
        self.scan_future = None
        self.devices = []
        self.last_state = ''
        self.quitting = False
        self.setWindowTitle('AudioSync')
        self.setWindowIcon(QIcon(asset('logo.ico')))
        self.resize(1060, 850)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)
        root = QWidget()
        scroll.setWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(18)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(46, 46))
        header.addWidget(logo)
        title = QLabel('AudioSync')
        title.setObjectName('brand')
        header.addWidget(title)
        header.addStretch()
        self.status = QLabel()
        header.addWidget(self.status)
        self.preferences = QPushButton()
        self.preferences.setIcon(QIcon(asset('settings.svg')))
        self.preferences.setAccessibleName('Settings')
        header.addWidget(self.preferences)
        layout.addLayout(header)
        self.subtitle = QLabel()
        layout.addWidget(self.subtitle)
        options = QHBoxLayout()
        self.mode = QComboBox()
        options.addWidget(self.mode)
        self.profile = QComboBox()
        self.profile.addItems(['Gaming', 'Movies', 'Music'])
        options.addWidget(self.profile)
        self.save_profile = QPushButton()
        options.addWidget(self.save_profile)
        self.language = QComboBox()
        self.language.addItems(['Polski', 'English'])
        options.addWidget(self.language)
        self.theme = QComboBox()
        options.addWidget(self.theme)
        layout.addLayout(options)
        self.source = QComboBox()
        layout.addWidget(self.source)
        cards = QHBoxLayout()
        self.primary = DeviceCard('')
        self.secondary = DeviceCard('')
        cards.addWidget(self.primary)
        cards.addWidget(self.secondary)
        layout.addLayout(cards)
        self.limits = QLabel()
        self.limits.setWordWrap(True)
        self.limits.setObjectName('notice')
        layout.addWidget(self.limits)
        controls = QHBoxLayout()
        self.start_button = QPushButton('Start')
        self.start_button.setObjectName('start')
        self.start_button.setMinimumHeight(52)
        self.test_button = QPushButton()
        self.refresh_button = QPushButton()
        for item in (self.start_button, self.test_button, self.refresh_button):
            controls.addWidget(item)
        layout.addLayout(controls)
        self.global_label = QLabel()
        layout.addWidget(self.global_label)
        self.global_volume = QSlider(Qt.Orientation.Horizontal)
        self.global_volume.setRange(0, 100)
        self.global_volume.setValue(100)
        layout.addWidget(self.global_volume)
        self.statistics = QLabel('—')
        self.statistics.setWordWrap(True)
        layout.addWidget(self.statistics)
        self.advanced = QGroupBox()
        form = QFormLayout(self.advanced)
        self.buffer = QSpinBox()
        self.buffer.setRange(20, 300)
        self.buffer.setValue(80)
        self.buffer.setSuffix(' ms')
        self.block = QComboBox()
        self.block.addItems(['240', '480', '960', '1920'])
        self.block.setCurrentText('480')
        self.rate = QComboBox()
        self.rate.addItems(['Auto', '44100', '48000', '96000'])
        self.preset = QComboBox()
        self.preset.addItems(['Low latency · 30 ms', 'Balanced · 80 ms', 'Stable · 160 ms'])
        self.preset.setCurrentIndex(1)
        self.autostart = QCheckBox()
        self.resume = QCheckBox()
        self.diagnostic = QPushButton()
        self.form_labels = []
        for widget in (self.buffer, self.block, self.rate, self.preset):
            label = QLabel()
            self.form_labels.append(label)
            form.addRow(label, widget)
        form.addRow(self.autostart)
        form.addRow(self.resume)
        form.addRow(self.diagnostic)
        layout.addWidget(self.advanced)
        self.advanced.hide()
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet('color: #ec9b85')
        layout.addWidget(self.error)
        layout.addStretch()
        self.primary.volume.valueChanged.connect(self.volume_changed)
        self.secondary.volume.valueChanged.connect(self.volume_changed)
        self.primary.mute.toggled.connect(self.volume_changed)
        self.secondary.mute.toggled.connect(self.volume_changed)
        self.global_volume.valueChanged.connect(self.volume_changed)
        self.start_button.clicked.connect(self.toggle)
        self.refresh_button.clicked.connect(self.refresh)
        self.test_button.clicked.connect(self.engine.test_requested.set)
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.language.currentIndexChanged.connect(self.translate)
        self.theme.currentIndexChanged.connect(self.apply_theme)
        self.preferences.clicked.connect(lambda: self.advanced.setVisible(not self.advanced.isVisible()))
        self.preset.currentIndexChanged.connect(lambda i: self.buffer.setValue([30, 80, 160][i]))
        self.save_profile.clicked.connect(self.store_profile)
        self.profile.currentTextChanged.connect(self.load_profile)
        self.diagnostic.clicked.connect(self.diagnostics)
        self.autostart.toggled.connect(self.set_autostart)
        self.primary.device.currentIndexChanged.connect(self.read_primary_volume)
        self.translate()
        self.restore(settings.data.get('last', {}))
        self.language.setCurrentIndex(settings.data.get('language', 0))
        self.theme.setCurrentIndex(settings.data.get('theme', 0))
        self.resume.setChecked(settings.data.get('resume', False))
        self.autostart.blockSignals(True)
        self.autostart.setChecked(settings.startup_enabled())
        self.autostart.blockSignals(False)
        self.apply_theme()
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(100)
        effect = QGraphicsOpacityEffect(root)
        root.setGraphicsEffect(effect)
        self.animation = QPropertyAnimation(effect, b'opacity', self)
        self.animation.setDuration(300)
        self.animation.setStartValue(.2)
        self.animation.setEndValue(1.)
        self.animation.start()

    def tr2(self, pl, en):
        return en if self.language.currentIndex() else pl

    def translate(self):
        t = self.tr2
        for combo, texts in ((self.mode, [t('Kopia systemowa', 'System mirror'), t('Wirtualne źródło · dwa wyjścia', 'Virtual source · two outputs')]),
                             (self.theme, [t('Ciemny', 'Dark'), t('Jasny', 'Light')])):
            index = max(0, combo.currentIndex())
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(texts)
            combo.setCurrentIndex(index)
            combo.blockSignals(False)
        self.subtitle.setText(t('Twój dźwięk. Dwie pary słuchawek.', 'Your sound. Two pairs of headphones.'))
        self.primary.setTitle(t('01   Urządzenie główne', '01   Primary device'))
        self.secondary.setTitle(t('02   Urządzenie dodatkowe', '02   Secondary device'))
        for card in (self.primary, self.secondary):
            card.volume_label.setText(t('Głośność', 'Volume'))
            card.delay_label.setText(t('Opóźnienie', 'Delay'))
            card.mute.setText(t('Wycisz', 'Mute'))
        self.save_profile.setText(t('Zapisz profil', 'Save profile'))
        self.test_button.setText(t('Test · 3 impulsy', 'Test · 3 pulses'))
        self.refresh_button.setText(t('Odśwież urządzenia', 'Refresh devices'))
        self.global_label.setText(t('Głośność obu kopii (tryb wirtualny)', 'Both outputs volume (virtual mode)'))
        self.advanced.setTitle(t('Zaawansowane i diagnostyka', 'Advanced & diagnostics'))
        for label, pl, en in zip(self.form_labels, ['Bufor bazowy', 'Próbki / blok', 'Przechwytywanie (Hz)', 'Tryb buforowania'], ['Base buffer', 'Frames / block', 'Capture rate (Hz)', 'Buffer preset']):
            label.setText(t(pl, en))
        self.autostart.setText(t('Uruchamiaj z Windows', 'Launch with Windows'))
        self.resume.setText(t('Automatycznie uruchom ostatnią trasę', 'Automatically start last route'))
        self.diagnostic.setText(t('Pokaż diagnostykę', 'Show diagnostics'))
        self.mode_changed()

    def mode_changed(self):
        virtual = self.mode.currentIndex() == 1
        self.source.setVisible(virtual)
        self.primary.delay.setEnabled(virtual)
        for button in self.primary.quick_buttons:
            button.setEnabled(virtual)
        self.primary.mute.setEnabled(virtual)
        self.global_volume.setEnabled(virtual)
        self.limits.setText(self.tr2(
            'Tryb wirtualny: ustaw w Windows osobne wirtualne wyjście jako źródło dźwięku aplikacji. Wybierz je nad kartami. Oba fizyczne wyjścia muszą być inne. Sterownik instalujesz samodzielnie.' if virtual else
            'Tryb podstawowy kopiuje dźwięk urządzenia głównego. Nie opóźnia go. Wolniejszych słuchawek Bluetooth nie da się przyspieszyć. Głośność główna zmienia głośność urządzenia Windows (wpływ na loopback zależy od sterownika).',
            'Virtual mode: manually route Windows applications to a separate virtual output and select it above. Both physical outputs must differ from the source. Install a virtual driver yourself.' if virtual else
            'Mirror mode copies the primary device without delaying it. Slow Bluetooth headphones cannot be accelerated. Primary volume controls the Windows endpoint (loopback volume behavior depends on its driver).'))
        self.read_primary_volume()

    def apply_theme(self):
        light = self.theme.currentIndex() == 1
        bg, panel, fg, border = ('#f4eedf', '#fffaf0', '#342f28', '#d8ccb8') if light else ('#101418', '#1b2229', '#ecf3f5', '#303c46')
        accent = '#0f766e' if light else '#52d8bc'
        muted = '#6e6252' if light else '#a7b9c9'
        inactive = '#ece4d5' if light else '#202930'
        inactive_text = '#8b7f6d' if light else '#73818b'
        hover = '#f2ead8' if light else '#253740'
        track = '#dfd4c1' if light else '#303c46'
        down = Path(asset('chevron-down.svg')).as_posix()
        up = Path(asset('chevron-up.svg')).as_posix()
        check = Path(asset('check.svg')).as_posix()
        # Native Windows styles may retain dark-system colors in light controls.
        # Fusion plus an explicit palette also covers popups and message boxes.
        app = QApplication.instance()
        if app.style().objectName().lower() != 'fusion':
            app.setStyle('Fusion')
        palette = QPalette()
        for role, color in ((QPalette.ColorRole.Window, bg), (QPalette.ColorRole.Base, panel),
                            (QPalette.ColorRole.AlternateBase, bg), (QPalette.ColorRole.Button, panel),
                            (QPalette.ColorRole.WindowText, fg), (QPalette.ColorRole.Text, fg),
                            (QPalette.ColorRole.ButtonText, fg), (QPalette.ColorRole.Highlight, accent),
                            (QPalette.ColorRole.HighlightedText, '#ffffff' if light else '#102323'),
                            (QPalette.ColorRole.ToolTipBase, panel), (QPalette.ColorRole.ToolTipText, fg)):
            palette.setColor(role, QColor(color))
        for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
            palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(inactive_text))
        app.setPalette(palette)
        self.setStyleSheet(f'''
            QWidget {{ color: {fg}; font-family: 'Segoe UI'; font-size: 13px; }}
            QMainWindow, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {bg}; }}
            QScrollArea {{ border: none; }}
            QLabel, QCheckBox, QSlider {{ background: transparent; }}
            QLabel#brand {{ font-size: 30px; font-weight: 700; }}
            QGroupBox {{ background: {panel}; border: 1px solid {border}; border-radius: 16px; margin-top: 16px; padding: 24px 16px 16px; font-weight: 600; }}
            QGroupBox::title {{ subcontrol-origin: margin; left: 18px; padding: 0 5px; color: {muted}; }}
            QComboBox, QSpinBox, QPushButton {{ background: {panel}; border: 1px solid {border}; border-radius: 8px; padding: 9px; min-height: 18px; }}
            QComboBox, QSpinBox {{ padding-right: 28px; selection-background-color: {accent}; }}
            QComboBox:hover, QSpinBox:hover, QPushButton:hover {{ border-color: {accent}; background: {hover}; }}
            QComboBox:focus, QSpinBox:focus, QPushButton:focus {{ border: 1px solid {accent}; }}
            QPushButton:pressed {{ background: {track}; }}
            QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: top right; width: 26px; border: none; }}
            QComboBox::down-arrow {{ image: url("{down}"); width: 12px; height: 12px; }}
            QComboBox QAbstractItemView {{ background: {panel}; color: {fg}; border: 1px solid {border}; selection-background-color: {accent}; selection-color: {'#ffffff' if light else '#102323'}; padding: 5px; outline: 0; }}
            QSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 24px; height: 19px; border: none; }}
            QSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 24px; height: 19px; border: none; }}
            QSpinBox::up-arrow {{ image: url("{up}"); width: 10px; height: 10px; }}
            QSpinBox::down-arrow {{ image: url("{down}"); width: 10px; height: 10px; }}
            QPushButton#start {{ background: {'#0f766e' if light else 'qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #52d8bc,stop:1 #62b9d8)'}; color: {'#ffffff' if light else '#102323'}; border: none; font-size: 17px; font-weight: 700; }}
            QPushButton#start:hover {{ background: {'#115e59' if light else '#70e6cc'}; }}
            QWidget:disabled {{ color: {inactive_text}; }}
            QComboBox:disabled, QSpinBox:disabled, QPushButton:disabled {{ background: {inactive}; border-color: {track}; color: {inactive_text}; }}
            QProgressBar {{ border: 0; background: {track}; border-radius: 3px; }}
            QProgressBar::chunk {{ background: {accent}; border-radius: 3px; }}
            QSlider::groove:horizontal {{ height: 5px; background: {track}; border-radius: 2px; }}
            QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 2px; }}
            QSlider::handle:horizontal {{ background: {accent}; border: 2px solid {panel}; width: 14px; margin: -6px 0; border-radius: 8px; }}
            QSlider::handle:horizontal:disabled {{ background: {'#ac9e88' if light else '#94a3b8'}; }}
            QSlider::sub-page:horizontal:disabled {{ background: {track}; }}
            QCheckBox {{ spacing: 8px; }}
            QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {'#9d8b72' if light else '#8193a5'}; border-radius: 4px; background: {panel}; }}
            QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; image: url("{check}"); }}
            QCheckBox::indicator:disabled {{ background: {inactive}; border-color: {track}; }}
            QLabel#notice {{ padding: 16px; background: {'#eee5d2' if light else panel}; border: 1px solid {'#d8cbb1' if light else border}; border-radius: 10px; color: {'#62543f' if light else muted}; }}
            QToolTip {{ color: {fg}; background: {panel}; border: 1px solid {border}; padding: 6px; }}
        ''')

    def refresh(self):
        if self.scan_future is None:
            def scan():
                import comtypes
                comtypes.CoInitialize()
                try:
                    return self.manager.scan()
                finally:
                    comtypes.CoUninitialize()
            self.scan_future = self.pool.submit(scan)
            self.refresh_button.setEnabled(False)

    def populate(self, devices):
        self.devices = devices
        desired = getattr(self, 'pending_devices', {})
        if not desired.get('primary') and self.primary.device.count() == 0:
            from pycaw.pycaw import AudioUtilities
            default = AudioUtilities.GetSpeakers()
            if default:
                desired['primary'] = default.id
        for key, combo in [('primary', self.primary.device), ('secondary', self.secondary.device), ('source', self.source)]:
            selected = desired.get(key) or combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for d in devices:
                warning = ' · Hands-free' if any(s in d.name.lower() for s in ('hands-free', 'handsfree', 'ag audio')) else ''
                combo.addItem(d.name + warning, d.id)
            if selected and combo.findData(selected) < 0:
                combo.addItem(self.tr2('Odłączone: ', 'Disconnected: ') + selected, selected)
            index = combo.findData(selected)
            if index >= 0:
                combo.setCurrentIndex(index)
            elif key == 'secondary' and combo.count() > 1:
                combo.setCurrentIndex(1)
            combo.blockSignals(False)
        self.pending_devices = {}
        self.read_primary_volume()

    def read_primary_volume(self):
        if self.mode.currentIndex() == 0 and self.primary.device.currentData():
            try:
                value = self.manager.volume(self.primary.device.currentData())
                self.primary.volume.blockSignals(True)
                self.primary.volume.setValue(round(value * 100))
                self.primary.volume.blockSignals(False)
            except Exception as exc:
                self.error.setText(str(exc))

    def volume_changed(self):
        virtual = self.mode.currentIndex() == 1
        if virtual:
            self.engine.gains = [0. if c.mute.isChecked() else c.volume.value() / 100 for c in (self.primary, self.secondary)]
        else:
            self.engine.gains = [0. if self.secondary.mute.isChecked() else self.secondary.volume.value() / 100, 1.]
            if self.sender() is self.primary.volume:
                try:
                    self.manager.volume(self.primary.device.currentData(), self.primary.volume.value() / 100)
                except Exception as exc:
                    self.error.setText(str(exc))
        self.engine.global_gain = self.global_volume.value() / 100 if virtual else 1.

    def toggle(self):
        if self.engine.thread and self.engine.thread.is_alive():
            self.engine.stop()
            return
        try:
            virtual = self.mode.currentIndex() == 1
            cards = (self.primary, self.secondary) if virtual else (self.secondary,)
            config = RouteConfig(source=self.source.currentData() if virtual else self.primary.device.currentData(),
                                 outputs=[c.device.currentData() for c in cards],
                                 delays=[c.delay.value() for c in cards],
                                 gains=[0. if c.mute.isChecked() else c.volume.value() / 100 for c in cards],
                                 buffer_ms=self.buffer.value(), block=int(self.block.currentText()),
                                 rate=0 if self.rate.currentIndex() == 0 else int(self.rate.currentText()))
            self.engine.start(config)
            self.volume_changed()
            self.persist()
        except Exception as exc:
            QMessageBox.warning(self, 'AudioSync', str(exc))

    def tick(self):
        if self.scan_future is not None and self.scan_future.done():
            try:
                self.populate(self.scan_future.result())
                if getattr(self, 'first_scan', True):
                    self.first_scan = False
                    if self.resume.isChecked():
                        self.toggle()
            except Exception as exc:
                self.error.setText(str(exc))
            self.scan_future = None
            self.refresh_button.setEnabled(True)
        state = self.engine.state
        active = bool(self.engine.thread and self.engine.thread.is_alive())
        self.status.setText(self.tr2({'stopped':'● Zatrzymany', 'starting':'● Uruchamianie', 'running':'● Odtwarzanie', 'stopping':'● Zatrzymywanie', 'reconnecting':'● Ponowne łączenie'}[state], '● ' + state.capitalize()))
        self.start_button.setText('Stop' if active else 'Start')
        self.test_button.setEnabled(state == 'running')
        for widget in (self.mode, self.source, self.primary.device, self.secondary.device, self.secondary.delay, self.buffer, self.block, self.rate, self.preset, self.profile):
            widget.setEnabled(not active)
        self.primary.delay.setEnabled(not active and self.mode.currentIndex() == 1)
        for card in (self.primary, self.secondary):
            for button in card.quick_buttons:
                button.setEnabled(card.delay.isEnabled())
        if state != self.last_state:
            if state == 'reconnecting' and hasattr(self, 'tray'):
                self.tray.notify(self.tr2('Utracono strumień. Próba ponownego połączenia.', 'Stream lost. Reconnecting.'))
            self.last_state = state
            if state in ('reconnecting', 'running'):
                self.refresh()
        if self.engine.error:
            self.error.setText(self.engine.error)
        elif state == 'running':
            self.error.clear()
        stats = self.engine.stats
        routes = stats.get('routes', [])
        cards = [self.primary, self.secondary] if self.mode.currentIndex() else [self.secondary]
        for card in (self.primary, self.secondary):
            present = card.device.currentData() in {d.id for d in self.devices}
            card.connection.setText(self.tr2('Dostępne' if present else 'Odłączone', 'Available' if present else 'Disconnected'))
            if not active:
                card.meter.setValue(0)
        for card, route in zip(cards, routes):
            card.meter.setValue(int(route['peak'] * 1000) if state == 'running' else 0)
            card.detail.setText(f"{route['rate']} Hz  ·  {route['buffer_ms']:.1f} ms " + self.tr2('w kolejce', 'queued') + f"  ·  {route['ppm']:+.0f} ppm")
        if self.mode.currentIndex() == 0:
            self.primary.meter.setValue(int(stats.get('source_peak', 0) * 1000) if state == 'running' else 0)
            self.primary.detail.setText(self.tr2('Bez opóźnienia programowego głównego wyjścia', 'Primary output has no software delay'))
        errors = sum(r['underruns'] + r['overflows'] + r['flags'] for r in routes) + stats.get('capture_drops', 0) + stats.get('capture_flags', 0)
        self.statistics.setText(self.tr2('Bufory to szacunek programowy, nie opóźnienie akustyczne.', 'Buffer estimates are software-only, not acoustic latency.') + f"\n{stats.get('rate', '—')} Hz  ·  " + self.tr2('Zdarzenia audio: ', 'Audio events: ') + str(errors) + '  ·  ' + self.tr2('Buforowanie' if any(not r['primed'] for r in routes) else 'Strumień aktywny' if state == 'running' else 'Brak strumienia', 'Buffering' if any(not r['primed'] for r in routes) else 'Stream active' if state == 'running' else 'No stream'))
        if self.quitting and not active:
            self.pool.shutdown(wait=False, cancel_futures=True)
            QApplication.instance().quit()

    def configuration(self):
        return {'primary': self.primary.device.currentData(), 'secondary': self.secondary.device.currentData(),
                'source': self.source.currentData(), 'mode': self.mode.currentIndex(),
                'delays': [self.primary.delay.value(), self.secondary.delay.value()],
                'volumes': [self.primary.volume.value(), self.secondary.volume.value()],
                'mutes': [self.primary.mute.isChecked(), self.secondary.mute.isChecked()],
                'global': self.global_volume.value(), 'buffer': self.buffer.value(),
                'block': self.block.currentText(), 'rate': self.rate.currentIndex()}

    def restore(self, data):
        self.pending_devices = {k: data.get(k) for k in ('primary', 'secondary', 'source')}
        self.mode.setCurrentIndex(data.get('mode', 0))
        for i, card in enumerate((self.primary, self.secondary)):
            card.delay.setValue(data.get('delays', [0, 0])[i])
            card.volume.blockSignals(True)
            card.volume.setValue(data.get('volumes', [100, 100])[i])
            card.volume.blockSignals(False)
            card.mute.setChecked(data.get('mutes', [False, False])[i])
        self.global_volume.setValue(data.get('global', 100))
        self.buffer.setValue(data.get('buffer', 80))
        self.block.setCurrentText(data.get('block', '480'))
        self.rate.setCurrentIndex(data.get('rate', 0))
        if self.devices:
            self.populate(self.devices)

    def persist(self):
        self.settings.data.update(last=self.configuration(), language=self.language.currentIndex(),
                                  theme=self.theme.currentIndex(), resume=self.resume.isChecked())
        self.settings.save()

    def store_profile(self):
        self.settings.data.setdefault('profiles', {})[self.profile.currentText()] = self.configuration()
        self.persist()

    def load_profile(self, name):
        data = self.settings.data.get('profiles', {}).get(name)
        if data:
            self.restore(data)
        else:
            self.buffer.setValue({'Gaming': 30, 'Movies': 120, 'Music': 80}[name])

    def set_autostart(self, enabled):
        try:
            self.settings.set_startup(enabled)
        except Exception as exc:
            self.autostart.blockSignals(True)
            self.autostart.setChecked(not enabled)
            self.autostart.blockSignals(False)
            QMessageBox.warning(self, 'AudioSync', str(exc))

    def diagnostics(self):
        QMessageBox.information(self, 'AudioSync', json.dumps({'state': self.engine.state, 'error': self.engine.error,
            'stats': self.engine.stats, 'devices': [d.name for d in self.devices], 'settings': str(self.settings.path)}, indent=2, ensure_ascii=False))

    def closeEvent(self, event):
        self.persist()
        if self.quitting and not (self.engine.thread and self.engine.thread.is_alive()):
            event.accept()
            return
        if hasattr(self, 'tray') and self.tray.available() and not self.quitting:
            self.hide()
            event.ignore()
        else:
            event.ignore()
            self.quit_app()

    def quit_app(self):
        self.persist()
        self.quitting = True
        self.engine.stop()

from __future__ import annotations
import json
import logging
import os
from pathlib import Path
import sys
import subprocess
import winreg


class SettingsManager:
    def __init__(self, path: Path | None = None):
        self.path = path or Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'AudioSync' / 'settings.json'
        self.data: dict = {}
        try:
            loaded = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(loaded, dict):
                raise ValueError('Settings must be an object')
            self.data = loaded
            last = self.data.get('last', {})
            if not isinstance(last, dict):
                self.data['last'] = {}
            else:
                for key, default in [('delays', [0, 0]), ('volumes', [100, 100]), ('mutes', [False, False])]:
                    value = last.get(key, default)
                    if not isinstance(value, list) or len(value) != 2 or not all(isinstance(v, (int, float)) for v in value):
                        last[key] = default
            if not isinstance(self.data.get('profiles', {}), dict):
                self.data['profiles'] = {}
        except FileNotFoundError:
            pass
        except (ValueError, OSError):
            logging.exception('Cannot load settings; keeping defaults')

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding='utf-8')
        os.replace(temporary, self.path)

    @staticmethod
    def startup_enabled() -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
                winreg.QueryValueEx(key, 'AudioSync')
            return True
        except OSError:
            return False

    @staticmethod
    def set_startup(enabled: bool):
        # Called only by the explicit user-facing checkbox, never at startup.
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
            if enabled:
                if getattr(sys, 'frozen', False):
                    args = [sys.executable]
                else:
                    args = [str(Path(sys.executable).with_name('pythonw.exe')), str(Path(__file__).resolve().parent.parent / 'main.py')]
                winreg.SetValueEx(key, 'AudioSync', 0, winreg.REG_SZ, subprocess.list2cmdline(args))
            else:
                try:
                    winreg.DeleteValue(key, 'AudioSync')
                except FileNotFoundError:
                    pass

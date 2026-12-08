# PyInstaller onedir: predictable startup and native DLL loading.
from PyInstaller.utils.hooks import collect_all

datas = [('assets', 'assets')]
binaries = []
hiddenimports = []
for package in ('pyaudiowpatch', 'soxr', 'pycaw'):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

a = Analysis(['main.py'], pathex=[], binaries=binaries, datas=datas,
             hiddenimports=hiddenimports, hookspath=[], hooksconfig={},
             runtime_hooks=[], excludes=['PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets', 'pytest'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='AudioSync',
          debug=False, bootloader_ignore_signals=False, strip=False, upx=False, console=False,
          icon='assets/logo.ico')
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='AudioSync')

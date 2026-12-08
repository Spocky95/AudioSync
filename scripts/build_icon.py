"""Render the SVG to a multi-resolution Windows ICO using Qt only."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import struct
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon
from PySide6.QtCore import QBuffer, QIODevice

def main():
    app = QApplication([])
    root = Path(__file__).resolve().parent.parent
    icon = QIcon(str(root / 'assets' / 'logo.svg'))
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = []
    for size in sizes:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        assert icon.pixmap(size, size).save(buffer, 'PNG')
        images.append(bytes(buffer.data()))
    offset = 6 + 16 * len(sizes)
    entries = []
    for size, data in zip(sizes, images):
        entries.append(struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    (root / 'assets' / 'logo.ico').write_bytes(struct.pack('<HHH', 0, 1, len(sizes)) + b''.join(entries) + b''.join(images))

if __name__ == '__main__':
    main()

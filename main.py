"""TaskIill — Gaming RAM Booster, Task Manager & Autoruns."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow, load_app_icon


def main() -> int:
    # Ensure Windows Taskbar displays our custom TaskIill icon instead of python.exe icon
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TaskIill.GamingTaskManager.1")
    except Exception:
        pass

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("TaskIill")
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)

    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

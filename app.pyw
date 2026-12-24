from __future__ import annotations

import ctypes
import io
import sys
import traceback
from pathlib import Path

# Ensure imports resolve when launched via shortcut from any working directory
THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

# Guard against None streams under pythonw.exe
if sys.stdout is None:
    sys.stdout = io.StringIO()
if sys.stderr is None:
    sys.stderr = io.StringIO()


def set_windows_app_id(app_id: str) -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass


def main() -> int:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from config import APP_ID, APP_NAME, ICON_PATH
    from ui_main import MainWindow
    from ytdlp_service import looks_like_url

    set_windows_app_id(APP_ID)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    if ICON_PATH.exists():
        app.setWindowIcon(QIcon(str(ICON_PATH)))

    win = MainWindow()
    win.show()

    if len(sys.argv) > 1 and looks_like_url(sys.argv[1]):
        win.url_input.setText(sys.argv[1].strip())

    return app.exec()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        err_text = traceback.format_exc()
        if sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(
                0,
                f"An error occurred while starting the application:\n\n{err_text}",
                "Error - yt-dlp Studio",
                0x10,
            )
        raise

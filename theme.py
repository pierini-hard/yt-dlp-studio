from __future__ import annotations

import ctypes
import ctypes.wintypes
import sys

from config import BASE_DIR

CHECK_SVG_URI = (BASE_DIR / "assets" / "check.svg").as_posix()
CHEVRON_SVG_URI = (BASE_DIR / "assets" / "chevron_down.svg").as_posix()

DARK_STYLESHEET = """
QMainWindow, QWidget#RootWidget {
    background-color: #0D0D10;
    color: #F4F4F5;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}

QLabel {
    color: #E4E4E7;
    background: transparent;
}

QLabel#VideoTitle {
    color: #FAFAFA;
    font-size: 13px;
    font-weight: 600;
}

QLabel#VideoMeta {
    color: #8E8E98;
    font-size: 12px;
}

QLabel#MutedLabel {
    color: #71717A;
    font-size: 12px;
}

QLabel#FooterLabel {
    color: #63636B;
    font-size: 11px;
}

QLabel#StageLabel {
    color: #E4E4E7;
    font-size: 12px;
    font-weight: 600;
}

QLabel#PercentLabel {
    color: #A1A1AA;
    font-size: 12px;
    font-weight: 600;
}

QFrame#PreviewSurface {
    background-color: #131317;
    border: 1px solid #222228;
    border-radius: 6px;
}

QFrame#Divider {
    background-color: #1E1E24;
    border: none;
    min-height: 1px;
    max-height: 1px;
}

QFrame#SegmentTrack {
    background-color: #141418;
    border: 1px solid #24242B;
    border-radius: 6px;
}

QLineEdit {
    background-color: #141418;
    color: #F4F4F5;
    border: 1px solid #25252C;
    border-radius: 6px;
    padding: 7px 11px;
    font-size: 13px;
    selection-background-color: #3F3F46;
}

QLineEdit:hover {
    border-color: #34343E;
}

QLineEdit:focus {
    border-color: #52525E;
    background-color: #16161B;
}

QComboBox {
    background-color: #141418;
    color: #E4E4E7;
    border: 1px solid #25252C;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 20px;
    font-size: 12px;
}

QComboBox:hover {
    border-color: #34343E;
    background-color: #18181D;
}

QComboBox:focus {
    border-color: #52525E;
}

QComboBox:disabled {
    color: #52525B;
    background-color: #111114;
    border-color: #1C1C21;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox::down-arrow {
    image: url("__CHEVRON_SVG__");
    width: 12px;
    height: 12px;
    margin-right: 6px;
}

QComboBox QAbstractItemView {
    background-color: #16161B;
    color: #E4E4E7;
    border: 1px solid #2C2C35;
    border-radius: 6px;
    padding: 3px;
    selection-background-color: #27272F;
    selection-color: #FAFAFA;
    outline: 0;
}

QPushButton {
    background-color: #16161B;
    color: #E4E4E7;
    border: 1px solid #27272F;
    border-radius: 6px;
    padding: 6px 13px;
    font-size: 12px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #1E1E24;
    border-color: #383842;
}

QPushButton:pressed {
    background-color: #131317;
}

QPushButton:disabled {
    background-color: #121215;
    color: #4D4D56;
    border-color: #1C1C21;
}

QPushButton#PrimaryButton {
    background-color: #F4F4F5;
    color: #09090B;
    border: 1px solid #F4F4F5;
    border-radius: 6px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #FFFFFF;
    border-color: #FFFFFF;
}

QPushButton#PrimaryButton:pressed {
    background-color: #D4D4D8;
    border-color: #D4D4D8;
}

QPushButton#PrimaryButton:disabled {
    background-color: #18181D;
    color: #52525B;
    border-color: #23232A;
}

QPushButton#DangerButton {
    background-color: #1C1315;
    color: #F87171;
    border: 1px solid #3F2024;
    border-radius: 6px;
    padding: 8px 16px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#DangerButton:hover {
    background-color: #28181B;
    border-color: #5C2B31;
}

QPushButton#GhostButton {
    background-color: transparent;
    color: #8E8E98;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 4px 8px;
    font-size: 12px;
}

QPushButton#GhostButton:hover {
    background-color: #17171C;
    color: #E4E4E7;
}

QPushButton#FooterButton {
    background-color: transparent;
    color: #71717A;
    border: none;
    padding: 2px 4px;
    font-size: 11px;
}

QPushButton#FooterButton:hover {
    color: #D4D4D8;
}

QPushButton#FooterButton:disabled {
    color: #4A4A52;
}

QPushButton#SegmentButton {
    background-color: transparent;
    color: #8E8E98;
    border: none;
    border-radius: 4px;
    padding: 4px 13px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#SegmentButton:hover {
    color: #D4D4D8;
}

QPushButton#SegmentButton:checked {
    background-color: #26262E;
    color: #FAFAFA;
}

QCheckBox {
    color: #D4D4D8;
    spacing: 7px;
    font-size: 12px;
}

QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #34343E;
    background-color: #141418;
}

QCheckBox::indicator:hover {
    border-color: #52525E;
}

QCheckBox::indicator:checked {
    background-color: #F4F4F5;
    border-color: #F4F4F5;
    image: url("__CHECK_SVG__");
}

QProgressBar {
    background-color: #1A1A20;
    border: none;
    border-radius: 2px;
    min-height: 4px;
    max-height: 4px;
    text-align: center;
    color: transparent;
}

QProgressBar::chunk {
    background-color: #E4E4E7;
    border-radius: 2px;
}

QTableWidget {
    background-color: #121216;
    alternate-background-color: #15151A;
    color: #D4D4D8;
    border: 1px solid #23232A;
    border-radius: 6px;
    gridline-color: #1C1C22;
    selection-background-color: #25252E;
    selection-color: #FAFAFA;
    font-size: 11px;
    outline: 0;
}

QHeaderView::section {
    background-color: #16161B;
    color: #8E8E98;
    border: none;
    border-bottom: 1px solid #24242C;
    padding: 5px 8px;
    font-size: 11px;
    font-weight: 600;
}

QScrollBar:vertical {
    background: #121216;
    width: 7px;
    margin: 2px;
    border-radius: 3px;
}

QScrollBar::handle:vertical {
    background: #2A2A33;
    min-height: 24px;
    border-radius: 3px;
}

QScrollBar::handle:vertical:hover {
    background: #3D3D4A;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
""".replace("__CHECK_SVG__", CHECK_SVG_URI).replace("__CHEVRON_SVG__", CHEVRON_SVG_URI)


def apply_windows_dark_titlebar(hwnd: int) -> None:
    """Enables immersive dark mode on the native Windows 10/11 title bar."""
    if sys.platform != "win32":
        return
    try:
        dwmapi = ctypes.windll.dwmapi
        dark_mode = ctypes.c_int(1)
        res = dwmapi.DwmSetWindowAttribute(
            ctypes.wintypes.HWND(hwnd),
            20,
            ctypes.byref(dark_mode),
            ctypes.sizeof(dark_mode),
        )
        if res != 0:
            dwmapi.DwmSetWindowAttribute(
                ctypes.wintypes.HWND(hwnd),
                19,
                ctypes.byref(dark_mode),
                ctypes.sizeof(dark_mode),
            )
    except Exception:
        pass

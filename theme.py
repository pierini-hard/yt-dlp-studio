from __future__ import annotations

import ctypes
import ctypes.wintypes
import sys

from config import APP_ID, APP_NAME, BASE_DIR, ICON_PATH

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


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class _PROPERTYKEY(ctypes.Structure):
    _fields_ = [
        ("fmtid", _GUID),
        ("pid", ctypes.c_uint32),
    ]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", ctypes.c_ushort),
        ("wReserved1", ctypes.c_ushort),
        ("wReserved2", ctypes.c_ushort),
        ("wReserved3", ctypes.c_ushort),
        ("pwszVal", ctypes.c_void_p),
        ("pad", ctypes.c_uint64),
    ]


def apply_windows_taskbar_identity(hwnd: int) -> None:
    """
    Configures Win32 IPropertyStore relaunch metadata and native HICON on the HWND
    so 'Pin to taskbar' pins yt-dlp Studio.exe with its custom icon instead of bare pythonw.exe.
    """
    if sys.platform != "win32":
        return

    # 1. Attach native Win32 HICON directly from app_icon.ico
    if ICON_PATH.exists():
        try:
            user32 = ctypes.windll.user32
            user32.LoadImageW.argtypes = [
                ctypes.wintypes.HINSTANCE,
                ctypes.wintypes.LPCWSTR,
                ctypes.wintypes.UINT,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.wintypes.UINT,
            ]
            user32.LoadImageW.restype = ctypes.wintypes.HANDLE
            LR_LOADFROMFILE = 0x0010
            IMAGE_ICON = 1
            WM_SETICON = 0x0080

            hicon_big = user32.LoadImageW(None, str(ICON_PATH), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
            hicon_small = user32.LoadImageW(None, str(ICON_PATH), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            if hicon_big:
                user32.SendMessageW(ctypes.wintypes.HWND(hwnd), WM_SETICON, 1, hicon_big)
            if hicon_small:
                user32.SendMessageW(ctypes.wintypes.HWND(hwnd), WM_SETICON, 0, hicon_small)
        except Exception:
            pass

    # 2. Populate HWND IPropertyStore relaunch command, icon, display name, and AppUserModelID
    try:
        shell32 = ctypes.windll.shell32
        ole32 = ctypes.windll.ole32

        shell32.SHGetPropertyStoreForWindow.argtypes = [
            ctypes.wintypes.HWND,
            ctypes.POINTER(_GUID),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        shell32.SHGetPropertyStoreForWindow.restype = ctypes.c_long

        ole32.CoTaskMemAlloc.argtypes = [ctypes.c_size_t]
        ole32.CoTaskMemAlloc.restype = ctypes.c_void_p
        ole32.PropVariantClear.argtypes = [ctypes.POINTER(_PROPVARIANT)]
        ole32.PropVariantClear.restype = ctypes.c_long

        iid_prop_store = _GUID(
            0x886D8EEB,
            0x8CF2,
            0x4446,
            (ctypes.c_ubyte * 8)(0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99),
        )
        fmtid_app_user_model = _GUID(
            0x9F4C2855,
            0x9F79,
            0x4B39,
            (ctypes.c_ubyte * 8)(0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3),
        )

        store_ptr = ctypes.c_void_p()
        hr = shell32.SHGetPropertyStoreForWindow(
            ctypes.wintypes.HWND(hwnd),
            ctypes.byref(iid_prop_store),
            ctypes.byref(store_ptr),
        )
        if hr != 0 or not store_ptr.value:
            return

        vtable = ctypes.cast(
            store_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))
        ).contents
        set_value_fn = ctypes.WINFUNCTYPE(
            ctypes.c_long,
            ctypes.c_void_p,
            ctypes.POINTER(_PROPERTYKEY),
            ctypes.POINTER(_PROPVARIANT),
        )(vtable[6])
        commit_fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtable[7])
        release_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])

        pyw = BASE_DIR / ".venv" / "Scripts" / "pythonw.exe"
        if not pyw.exists():
            pyw = Path(sys.executable)
        script = BASE_DIR / "app.pyw"
        relaunch_cmd = f'"{pyw}" "{script}"'
        icon_res = f"{ICON_PATH},0"

        props = [
            (5, APP_ID),            # PKEY_AppUserModel_ID
            (2, relaunch_cmd),      # PKEY_AppUserModel_RelaunchCommand
            (3, icon_res),          # PKEY_AppUserModel_RelaunchIconResource
            (4, APP_NAME),          # PKEY_AppUserModel_RelaunchDisplayNameResource
        ]

        try:
            for pid, val in props:
                pkey = _PROPERTYKEY(fmtid_app_user_model, pid)
                pv = _PROPVARIANT()
                raw = (val + "\x00").encode("utf-16-le")
                buf = ole32.CoTaskMemAlloc(len(raw))
                if not buf:
                    continue
                ctypes.memmove(buf, raw, len(raw))
                pv.vt = 31  # VT_LPWSTR
                pv.pwszVal = buf
                set_value_fn(store_ptr, ctypes.byref(pkey), ctypes.byref(pv))
                ole32.PropVariantClear(ctypes.byref(pv))
            commit_fn(store_ptr)
        finally:
            release_fn(store_ptr)
    except Exception:
        pass

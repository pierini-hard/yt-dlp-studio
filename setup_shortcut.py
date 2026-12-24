from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from config import APP_ID, APP_NAME, BASE_DIR, ICON_PATH

ASSETS_DIR = BASE_DIR / "assets"
CHECK_SVG_PATH = ASSETS_DIR / "check.svg"
CHEVRON_SVG_PATH = ASSETS_DIR / "chevron_down.svg"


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


def generate_ui_svgs() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    check_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="none">'
        '<path d="M3.5 8.3L6.6 11.4L12.6 4.8" stroke="#09090B" stroke-width="2.2" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>"
    )
    CHECK_SVG_PATH.write_text(check_svg, encoding="utf-8")

    chevron_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="none">'
        '<path d="M4.5 6.25L8 9.75L11.5 6.25" stroke="#8E8E98" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>"
    )
    CHEVRON_SVG_PATH.write_text(chevron_svg, encoding="utf-8")


def generate_app_icon() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = 28
    draw.rounded_rectangle(
        (pad, pad, size - pad, size - pad),
        radius=96,
        fill=(18, 18, 21, 255),
        outline=(52, 52, 60, 255),
        width=8,
    )

    cx = size // 2
    stroke = 36
    draw.rounded_rectangle(
        (cx - stroke // 2, 138, cx + stroke // 2, 310),
        radius=18,
        fill=(244, 244, 245, 255),
    )
    arm_pts_left = [(cx - 92, 248), (cx, 340)]
    arm_pts_right = [(cx + 92, 248), (cx, 340)]
    draw.line(arm_pts_left, fill=(244, 244, 245, 255), width=stroke, joint="curve")
    draw.line(arm_pts_right, fill=(244, 244, 245, 255), width=stroke, joint="curve")
    draw.ellipse(
        (cx - stroke // 2, 340 - stroke // 2, cx + stroke // 2, 340 + stroke // 2),
        fill=(244, 244, 245, 255),
    )
    draw.ellipse(
        (cx - 92 - stroke // 2, 248 - stroke // 2, cx - 92 + stroke // 2, 248 + stroke // 2),
        fill=(244, 244, 245, 255),
    )
    draw.ellipse(
        (cx + 92 - stroke // 2, 248 - stroke // 2, cx + 92 + stroke // 2, 248 + stroke // 2),
        fill=(244, 244, 245, 255),
    )

    draw.rounded_rectangle(
        (164, 384, size - 164, 412),
        radius=14,
        fill=(161, 161, 170, 255),
    )

    icon_256 = img.resize((256, 256), Image.Resampling.LANCZOS)
    icon_256.save(
        ICON_PATH,
        format="ICO",
        sizes=[(256, 256), (64, 64), (48, 48), (32, 32), (16, 16)],
    )


def _create_win32_shortcut_with_appid(
    lnk_path: Path,
    target_exe: Path,
    arguments: str,
    working_dir: Path,
    icon_file: Path,
    description: str,
    app_id: str,
) -> None:
    """
    Creates a Windows .lnk shortcut via COM IShellLinkW and stamps System.AppUserModel.ID
    and Relaunch properties via IPropertyStore so Windows 10/11 Taskbar pinning preserves
    arguments, icon, and app name instead of pinning bare pythonw.exe.
    """
    ole32 = ctypes.windll.ole32
    ole32.CoInitialize(None)

    ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(_GUID),
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    ole32.CoCreateInstance.restype = ctypes.c_long
    ole32.CoTaskMemAlloc.argtypes = [ctypes.c_size_t]
    ole32.CoTaskMemAlloc.restype = ctypes.c_void_p
    ole32.PropVariantClear.argtypes = [ctypes.POINTER(_PROPVARIANT)]
    ole32.PropVariantClear.restype = ctypes.c_long

    clsid_shell_link = _GUID(
        0x00021401,
        0x0000,
        0x0000,
        (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46),
    )
    iid_shell_link_w = _GUID(
        0x000214F9,
        0x0000,
        0x0000,
        (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46),
    )
    iid_property_store = _GUID(
        0x886D8EEB,
        0x8CF2,
        0x4446,
        (ctypes.c_ubyte * 8)(0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99),
    )
    iid_persist_file = _GUID(
        0x0000010B,
        0x0000,
        0x0000,
        (ctypes.c_ubyte * 8)(0xC0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x46),
    )
    fmtid_app_user_model = _GUID(
        0x9F4C2855,
        0x9F79,
        0x4B39,
        (ctypes.c_ubyte * 8)(0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3),
    )

    CLSCTX_INPROC_SERVER = 0x1
    shell_link_ptr = ctypes.c_void_p()
    hr = ole32.CoCreateInstance(
        ctypes.byref(clsid_shell_link),
        None,
        CLSCTX_INPROC_SERVER,
        ctypes.byref(iid_shell_link_w),
        ctypes.byref(shell_link_ptr),
    )
    if hr != 0 or not shell_link_ptr.value:
        raise RuntimeError(f"CoCreateInstance(IShellLinkW) failed: 0x{hr & 0xFFFFFFFF:08X}")

    sl_vtbl = ctypes.cast(
        shell_link_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))
    ).contents
    qi_fn = ctypes.WINFUNCTYPE(
        ctypes.c_long,
        ctypes.c_void_p,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    )(sl_vtbl[0])
    release_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(sl_vtbl[2])

    # IShellLinkW vtable indices:
    # 7: SetDescription, 9: SetWorkingDirectory, 11: SetArguments, 17: SetIconLocation, 20: SetPath
    set_desc_fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p)(sl_vtbl[7])
    set_workdir_fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p)(sl_vtbl[9])
    set_args_fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p)(sl_vtbl[11])
    set_icon_fn = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int
    )(sl_vtbl[17])
    set_path_fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p)(sl_vtbl[20])

    try:
        set_path_fn(shell_link_ptr, str(target_exe))
        set_args_fn(shell_link_ptr, arguments)
        set_workdir_fn(shell_link_ptr, str(working_dir))
        set_desc_fn(shell_link_ptr, description)
        set_icon_fn(shell_link_ptr, str(icon_file), 0)

        # Stamp AppUserModel properties via IPropertyStore
        store_ptr = ctypes.c_void_p()
        if qi_fn(shell_link_ptr, ctypes.byref(iid_property_store), ctypes.byref(store_ptr)) == 0 and store_ptr.value:
            ps_vtbl = ctypes.cast(
                store_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))
            ).contents
            ps_set_fn = ctypes.WINFUNCTYPE(
                ctypes.c_long,
                ctypes.c_void_p,
                ctypes.POINTER(_PROPERTYKEY),
                ctypes.POINTER(_PROPVARIANT),
            )(ps_vtbl[6])
            ps_commit_fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(ps_vtbl[7])
            ps_rel_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(ps_vtbl[2])

            relaunch_cmd = f'"{target_exe}" {arguments}'
            props = [
                (5, app_id),
                (2, relaunch_cmd),
                (3, f"{icon_file},0"),
                (4, APP_NAME),
            ]
            try:
                for pid, val in props:
                    pkey = _PROPERTYKEY(fmtid_app_user_model, pid)
                    pv = _PROPVARIANT()
                    raw = (val + "\x00").encode("utf-16-le")
                    buf = ole32.CoTaskMemAlloc(len(raw))
                    if buf:
                        ctypes.memmove(buf, raw, len(raw))
                        pv.vt = 31  # VT_LPWSTR
                        pv.pwszVal = buf
                        ps_set_fn(store_ptr, ctypes.byref(pkey), ctypes.byref(pv))
                        ole32.PropVariantClear(ctypes.byref(pv))
                ps_commit_fn(store_ptr)
            finally:
                ps_rel_fn(store_ptr)

        # Save .lnk to disk via IPersistFile
        pf_ptr = ctypes.c_void_p()
        hr_pf = qi_fn(shell_link_ptr, ctypes.byref(iid_persist_file), ctypes.byref(pf_ptr))
        if hr_pf != 0 or not pf_ptr.value:
            raise RuntimeError(f"QueryInterface(IPersistFile) failed: 0x{hr_pf & 0xFFFFFFFF:08X}")

        pf_vtbl = ctypes.cast(
            pf_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))
        ).contents
        pf_rel_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(pf_vtbl[2])
        # IPersistFile::Save is index 6 (IUnknown 0..2, GetClassID 3, IsDirty 4, Load 5, Save 6)
        pf_save_fn = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int
        )(pf_vtbl[6])

        try:
            lnk_path.parent.mkdir(parents=True, exist_ok=True)
            hr_save = pf_save_fn(pf_ptr, str(lnk_path), 1)
            if hr_save != 0:
                raise RuntimeError(f"IPersistFile::Save failed: 0x{hr_save & 0xFFFFFFFF:08X}")
        finally:
            pf_rel_fn(pf_ptr)
    finally:
        release_fn(shell_link_ptr)


def _resolve_desktop_dir() -> Path:
    if sys.platform == "win32":
        buf = ctypes.create_unicode_buffer(260)
        # CSIDL_DESKTOPDIRECTORY = 0x0010
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    return Path.home() / "Desktop"


def _resolve_start_menu_programs_dir() -> Path:
    if sys.platform == "win32":
        buf = ctypes.create_unicode_buffer(260)
        # CSIDL_PROGRAMS = 0x0002 (%APPDATA%\Microsoft\Windows\Start Menu\Programs)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x0002, None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


def create_shortcuts() -> tuple[Path, Path]:
    pythonw = BASE_DIR / ".venv" / "Scripts" / "pythonw.exe"
    if not pythonw.exists():
        pythonw = Path(sys.executable)
    app_script = BASE_DIR / "app.pyw"

    old_bat = BASE_DIR / "Abrir yt-dlp Studio.bat"
    if old_bat.exists():
        try:
            old_bat.unlink()
        except Exception:
            pass

    launcher_bat = BASE_DIR / "Launch yt-dlp Studio.bat"
    launcher_bat.write_text(
        '@echo off\r\nstart "" "%~dp0.venv\\Scripts\\pythonw.exe" "%~dp0app.pyw"\r\n',
        encoding="utf-8",
    )

    args = f'"{app_script}"'
    desc = "Minimalist desktop interface for yt-dlp"

    desktop_lnk = _resolve_desktop_dir() / f"{APP_NAME}.lnk"
    start_menu_lnk = _resolve_start_menu_programs_dir() / f"{APP_NAME}.lnk"

    _create_win32_shortcut_with_appid(
        desktop_lnk, pythonw, args, BASE_DIR, ICON_PATH, desc, APP_ID
    )
    _create_win32_shortcut_with_appid(
        start_menu_lnk, pythonw, args, BASE_DIR, ICON_PATH, desc, APP_ID
    )

    # Notify Windows Shell to refresh shortcut & icon associations immediately
    if sys.platform == "win32":
        try:
            # SHCNE_ASSOCCHANGED = 0x08000000, SHCNF_IDLIST = 0x0000
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
        except Exception:
            pass

    return desktop_lnk, start_menu_lnk


if __name__ == "__main__":
    generate_ui_svgs()
    generate_app_icon()
    d_lnk, sm_lnk = create_shortcuts()
    print(f"Icon: {ICON_PATH} ({ICON_PATH.exists()})")
    print(f"Desktop Shortcut: {d_lnk} ({d_lnk.exists()})")
    print(f"Start Menu Shortcut: {sm_lnk} ({sm_lnk.exists()})")

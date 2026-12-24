from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from config import APP_NAME, BASE_DIR, ICON_PATH

ASSETS_DIR = BASE_DIR / "assets"
CHECK_SVG_PATH = ASSETS_DIR / "check.svg"
CHEVRON_SVG_PATH = ASSETS_DIR / "chevron_down.svg"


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

    # Minimalist neutral obsidian squircle with understated hairline border
    pad = 28
    draw.rounded_rectangle(
        (pad, pad, size - pad, size - pad),
        radius=96,
        fill=(18, 18, 21, 255),
        outline=(52, 52, 60, 255),
        width=8,
    )

    # Crisp geometric monochrome download mark (#F4F4F5)
    cx = size // 2
    stroke = 36
    # Vertical stem
    draw.rounded_rectangle(
        (cx - stroke // 2, 138, cx + stroke // 2, 310),
        radius=18,
        fill=(244, 244, 245, 255),
    )
    # Clean chevron arms
    arm_pts_left = [(cx - 92, 248), (cx, 340)]
    arm_pts_right = [(cx + 92, 248), (cx, 340)]
    draw.line(arm_pts_left, fill=(244, 244, 245, 255), width=stroke, joint="curve")
    draw.line(arm_pts_right, fill=(244, 244, 245, 255), width=stroke, joint="curve")
    draw.ellipse((cx - stroke // 2, 340 - stroke // 2, cx + stroke // 2, 340 + stroke // 2), fill=(244, 244, 245, 255))
    draw.ellipse((cx - 92 - stroke // 2, 248 - stroke // 2, cx - 92 + stroke // 2, 248 + stroke // 2), fill=(244, 244, 245, 255))
    draw.ellipse((cx + 92 - stroke // 2, 248 - stroke // 2, cx + 92 + stroke // 2, 248 + stroke // 2), fill=(244, 244, 245, 255))

    # Minimal base line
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


def create_desktop_shortcut() -> Path:
    pythonw = BASE_DIR / ".venv" / "Scripts" / "pythonw.exe"
    app_script = BASE_DIR / "app.pyw"

    launcher_bat = BASE_DIR / "Abrir yt-dlp Studio.bat"
    launcher_bat.write_text(
        '@echo off\r\nstart "" "%~dp0.venv\\Scripts\\pythonw.exe" "%~dp0app.pyw"\r\n',
        encoding="utf-8",
    )

    ps_script = f"""
$desktop = [Environment]::GetFolderPath('Desktop')
$lnkPath = Join-Path $desktop '{APP_NAME}.lnk'
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut($lnkPath)
$sc.TargetPath = '{pythonw}'
$sc.Arguments = '"{app_script}"'
$sc.WorkingDirectory = '{BASE_DIR}'
$sc.IconLocation = '{ICON_PATH},0'
$sc.Description = 'Interface minimalista para yt-dlp'
$sc.Save()
Write-Output $lnkPath
"""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        check=True,
    )
    return Path(res.stdout.strip().splitlines()[-1])


if __name__ == "__main__":
    generate_ui_svgs()
    generate_app_icon()
    lnk = create_desktop_shortcut()
    print(f"Icon: {ICON_PATH} ({ICON_PATH.exists()})")
    print(f"Check SVG: {CHECK_SVG_PATH} ({CHECK_SVG_PATH.exists()})")
    print(f"Shortcut: {lnk} ({lnk.exists()})")

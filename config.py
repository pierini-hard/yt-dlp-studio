from __future__ import annotations

import glob
import json
import os
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

APP_NAME = "yt-dlp Studio"
APP_ID = "ytdlp.studio.desktop.1"
BASE_DIR = Path(__file__).resolve().parent
SETTINGS_PATH = BASE_DIR / "settings.json"
ICON_PATH = BASE_DIR / "assets" / "app_icon.ico"


def detect_default_ytdlp_path() -> str:
    """Resolves yt-dlp.exe from project bin/, project root, user home, or system PATH."""
    candidates = [
        BASE_DIR / "bin" / "yt-dlp.exe",
        BASE_DIR / "yt-dlp.exe",
        Path.home() / "yt-dlp.exe",
    ]
    for cand in candidates:
        if cand.exists():
            return str(cand.resolve())

    which_ytdlp = shutil.which("yt-dlp")
    if which_ytdlp and Path(which_ytdlp).exists():
        return str(Path(which_ytdlp).resolve())

    return str(Path.home() / "yt-dlp.exe")


def detect_default_downloads_dir() -> str:
    user_profile = os.environ.get("USERPROFILE") or str(Path.home())
    downloads = Path(user_profile) / "Downloads"
    if downloads.exists():
        return str(downloads)
    return str(Path.home())


def detect_js_runtime() -> tuple[str, str] | None:
    """Finds bundled portable deno.exe or system deno/node/bun for YouTube EJS challenges."""
    bundled_deno = BASE_DIR / "bin" / "deno.exe"
    if bundled_deno.exists():
        return ("deno", str(bundled_deno.resolve()))

    for runtime in ("deno", "node", "bun"):
        found = shutil.which(runtime)
        if found and Path(found).exists():
            return (runtime, str(Path(found).resolve()))
    return None


def detect_ffmpeg_location() -> str:
    """Finds ffmpeg executable in project bin/, PATH, or WinGet packages directory."""
    bundled_ffmpeg = BASE_DIR / "bin" / "ffmpeg.exe"
    if bundled_ffmpeg.exists():
        return str(bundled_ffmpeg.resolve())

    which_ffmpeg = shutil.which("ffmpeg")
    if which_ffmpeg and Path(which_ffmpeg).exists():
        return str(Path(which_ffmpeg).resolve())

    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        pattern = os.path.join(
            local_app_data,
            "Microsoft",
            "WinGet",
            "Packages",
            "*FFmpeg*",
            "**",
            "bin",
            "ffmpeg.exe",
        )
        matches = glob.glob(pattern, recursive=True)
        if matches:
            return matches[0]
    return ""


@dataclass
class AppSettings:
    ytdlp_path: str = ""
    last_save_dir: str = ""
    media_mode: str = "video"          # "video" | "audio"
    video_resolution: str = "best"     # "best" | "2160" | "1440" | "1080" | "720" | "480" | "360"
    video_container: str = "mp4"       # "mp4" | "mkv"
    audio_format: str = "mp3"          # "mp3" | "m4a"
    cookies_source: str = "none"       # "none" | "edge" | "chrome" | "firefox" | "brave" | "file"
    cookies_file: str = ""
    subtitles_enabled: bool = False
    subtitles_mode: str = "embed"      # "embed" | "srt"
    subtitles_lang: str = "pt"

    def ensure_defaults(self) -> None:
        if not self.last_save_dir or not Path(self.last_save_dir).exists():
            self.last_save_dir = detect_default_downloads_dir()
        if not self.ytdlp_path or not Path(self.ytdlp_path).exists():
            self.ytdlp_path = detect_default_ytdlp_path()

    @classmethod
    def load(cls) -> "AppSettings":
        instance = cls()
        if SETTINGS_PATH.exists():
            try:
                raw: dict[str, Any] = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                for key, value in raw.items():
                    if hasattr(instance, key):
                        setattr(instance, key, value)
            except Exception:
                pass
        instance.ensure_defaults()
        return instance

    def save(self) -> None:
        try:
            SETTINGS_PATH.write_text(
                json.dumps(asdict(self), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception:
            pass

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThread, Signal

from config import AppSettings, detect_ffmpeg_location, detect_js_runtime

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

LANG_NAMES_PT: dict[str, str] = {
    "pt": "Português",
    "pt-br": "Português (Brasil)",
    "pt-pt": "Português (Portugal)",
    "en": "Inglês",
    "en-us": "Inglês (EUA)",
    "en-gb": "Inglês (Reino Unido)",
    "es": "Espanhol",
    "es-419": "Espanhol (América Latina)",
    "fr": "Francês",
    "de": "Alemão",
    "it": "Italiano",
    "ja": "Japonês",
    "ko": "Coreano",
    "zh": "Chinês",
    "zh-hans": "Chinês (Simplificado)",
    "zh-hant": "Chinês (Tradicional)",
    "ru": "Russo",
}

PRIORITY_LANG_PREFIXES = ("pt-br", "pt", "en", "es")


def looks_like_url(text: str) -> bool:
    s = (text or "").strip()
    if not s or " " in s:
        return False
    try:
        parsed = urllib.parse.urlparse(s)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc) and "." in parsed.netloc
    except Exception:
        return False


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if len(cleaned) > 140:
        cleaned = cleaned[:140].rstrip(" .")
    return cleaned or "video"


def format_duration(seconds: int | float | None) -> str:
    if not seconds or seconds <= 0:
        return "Ao vivo / —"
    total = int(seconds)
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def format_bytes(num_bytes: int | float | None, approx: bool = False) -> str:
    if not num_bytes or num_bytes <= 0:
        return "—"
    prefix = "~" if approx else ""
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0 or unit == "GB":
            if unit in ("B", "KB"):
                return f"{prefix}{val:.0f} {unit}"
            return f"{prefix}{val:.1f} {unit}"
        val /= 1024.0
    return "—"


def format_bitrate(kbps: int | float | None) -> str:
    if not kbps or kbps <= 0:
        return "—"
    if kbps >= 1000:
        return f"{kbps / 1000.0:.2f} Mbps"
    return f"{kbps:.0f} kbps"


def humanize_vcodec(raw: str | None) -> str:
    if not raw or raw == "none":
        return "—"
    low = raw.lower()
    if low.startswith("avc1") or "h264" in low:
        return "H.264"
    if low.startswith("vp9") or low.startswith("vp09"):
        return "VP9"
    if low.startswith("av01") or "av1" in low:
        return "AV1"
    if low.startswith(("hev1", "hvc1", "hevc")):
        return "HEVC"
    return raw.split(".")[0]


def humanize_acodec(raw: str | None) -> str:
    if not raw or raw == "none":
        return "—"
    low = raw.lower()
    if low.startswith("mp4a") or "aac" in low:
        return "AAC"
    if "opus" in low:
        return "Opus"
    if "vorbis" in low:
        return "Vorbis"
    if "mp3" in low or "lame" in low:
        return "MP3"
    if "ac-3" in low or "ac3" in low:
        return "AC3"
    if "ec-3" in low or "eac3" in low:
        return "E-AC3"
    return raw.split(".")[0]


def kill_process_tree(pid: int) -> None:
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
            timeout=5,
        )
    except Exception:
        pass


def build_common_args(settings: AppSettings) -> list[str]:
    args = ["--encoding", "utf-8", "--no-playlist"]
    ffmpeg_loc = detect_ffmpeg_location()
    if ffmpeg_loc:
        args.extend(["--ffmpeg-location", ffmpeg_loc])

    js_rt = detect_js_runtime()
    if js_rt:
        rt_name, rt_path = js_rt
        args.extend(["--js-runtimes", f"{rt_name}:{rt_path}"])

    src = (settings.cookies_source or "none").lower()
    if src in ("edge", "chrome", "firefox", "brave"):
        args.extend(["--cookies-from-browser", src])
    elif src == "file" and settings.cookies_file and Path(settings.cookies_file).exists():
        args.extend(["--cookies", settings.cookies_file])
    return args


def friendly_error_message(raw_output: str, ytdlp_path: str) -> str:
    if not Path(ytdlp_path).exists():
        return f"Executável não encontrado em: {ytdlp_path}"

    low = (raw_output or "").lower()
    if "could not copy" in low and "cookie" in low or "failed to decrypt with dpapi" in low:
        return (
            "O navegador bloqueou a leitura direta dos cookies (comum com Chrome/Edge abertos no Windows).\n"
            "Feche o navegador e tente novamente, use o Firefox ou selecione um arquivo cookies.txt."
        )
    if any(
        token in low
        for token in (
            "sign in to confirm your age",
            "sign in to confirm you",
            "private video",
            "members-only",
            "login required",
            "registered users",
        )
    ):
        return (
            "Este vídeo exige login ou confirmação de idade.\n"
            "Selecione os cookies do seu navegador na opção 'Login / Cookies' e tente novamente."
        )
    if "unsupported url" in low:
        return "URL não suportada pelo yt-dlp. Verifique se o link está completo e correto."
    if "video unavailable" in low:
        return "Este vídeo está indisponível, foi removido ou bloqueado na sua região."

    error_lines = [
        line.strip()
        for line in (raw_output or "").splitlines()
        if "ERROR:" in line
    ]
    if error_lines:
        msg = error_lines[-1]
        msg = re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*[^:]*:\s*)?", "", msg).strip()
        return msg or error_lines[-1]

    tail = [ln.strip() for ln in (raw_output or "").splitlines() if ln.strip()]
    return tail[-1] if tail else "Falha ao executar o yt-dlp."


@dataclass
class StreamOption:
    format_id: str
    kind: str           # "video" | "audio" | "combined"
    kind_label: str     # "Vídeo" | "Áudio" | "Vídeo+Áudio"
    ext: str
    resolution: str
    height: int
    fps: int
    vcodec: str
    acodec: str
    bitrate_kbps: float
    filesize_bytes: int
    display_size: str
    display_bitrate: str
    has_video: bool
    has_audio: bool


@dataclass
class SubtitleTrack:
    lang_code: str
    label: str
    is_auto: bool


@dataclass
class VideoInfo:
    url: str
    title: str
    channel: str
    duration_seconds: int
    duration_str: str
    thumbnail_url: str
    thumbnail_bytes: bytes = b""
    extractor: str = ""
    available_heights: list[int] = field(default_factory=list)
    streams: list[StreamOption] = field(default_factory=list)
    subtitles: list[SubtitleTrack] = field(default_factory=list)
    raw_info_json: str = ""
    fetched_at: float = 0.0
    cookies_key: str = ""


@dataclass
class DownloadRequest:
    url: str
    target_file: str
    media_mode: str             # "video" | "audio"
    video_resolution: str       # "best" | "2160" | "1440" | "1080" | "720" | "480" | "360"
    video_container: str        # "mp4" | "mkv"
    audio_format: str           # "mp3" | "m4a"
    adv_video_id: str = ""      # optional specific stream ID from advanced table
    adv_audio_id: str = ""      # optional specific audio ID ("none" = muted, "" = auto)
    adv_video_has_audio: bool = False
    subtitles_enabled: bool = False
    subtitles_mode: str = "embed"   # "embed" | "srt"
    subtitles_lang: str = "pt"
    subtitles_is_auto: bool | None = None  # None when downloading before preview finishes
    cached_info_json: str = ""


def _pick_best_thumbnail_url(info: dict[str, Any]) -> str:
    thumbs = info.get("thumbnails") or []
    best_url = info.get("thumbnail") or ""
    best_score = -1

    for t in thumbs:
        url = t.get("url") or ""
        if not url.startswith(("http://", "https://")):
            continue
        w = int(t.get("width") or 0)
        h = int(t.get("height") or 0)
        # Prefer crisp 360p-720p JPG/PNG thumbnails for fast loading & compatibility
        ext_bonus = 200 if any(ext in url.lower() for ext in (".jpg", ".jpeg", ".png")) else 0
        size_score = min(w, 1280) if w > 0 else (min(h * 16 // 9, 1280) if h > 0 else 300)
        if 480 <= w <= 1280:
            size_score += 300
        score = size_score + ext_bonus
        if score > best_score:
            best_score = score
            best_url = url
    return best_url


def _fetch_thumbnail_bytes(url: str) -> bytes:
    if not url:
        return b""
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            return resp.read()
    except Exception:
        return b""


def _parse_streams(formats: list[dict[str, Any]]) -> tuple[list[int], list[StreamOption]]:
    heights_set: set[int] = set()
    parsed: list[StreamOption] = []

    for f in formats:
        fid = str(f.get("format_id") or "")
        if not fid:
            continue
        ext = str(f.get("ext") or "")
        if ext in ("mhtml",):  # skip storyboard sprites
            continue

        raw_vcodec = str(f.get("vcodec") or "none")
        raw_acodec = str(f.get("acodec") or "none")
        protocol = str(f.get("protocol") or "")
        if "mhtml" in protocol:
            continue

        has_video = raw_vcodec != "none"
        has_audio = raw_acodec != "none"
        if not has_video and not has_audio:
            continue

        height = int(f.get("height") or 0)
        width = int(f.get("width") or 0)
        fps = int(round(float(f.get("fps") or 0)))

        if has_video and height > 0:
            heights_set.add(height)

        if has_video and has_audio:
            kind, kind_label = "combined", "Vídeo+Áudio"
        elif has_video:
            kind, kind_label = "video", "Vídeo"
        else:
            kind, kind_label = "audio", "Áudio"

        if has_video:
            if width and height:
                res_str = f"{height}p" + (f" {fps}fps" if fps > 30 else "")
            elif height:
                res_str = f"{height}p"
            else:
                res_str = str(f.get("resolution") or "Vídeo")
        else:
            abr = f.get("abr") or f.get("tbr")
            res_str = f"Áudio ({int(abr)}k)" if abr else "Somente áudio"

        tbr = float(f.get("tbr") or f.get("vbr") or f.get("abr") or 0.0)
        exact_size = f.get("filesize")
        approx_size = f.get("filesize_approx")
        size_bytes = int(exact_size or approx_size or 0)
        disp_size = (
            format_bytes(exact_size, approx=False)
            if exact_size
            else format_bytes(approx_size, approx=True)
        )

        parsed.append(
            StreamOption(
                format_id=fid,
                kind=kind,
                kind_label=kind_label,
                ext=ext,
                resolution=res_str,
                height=height,
                fps=fps,
                vcodec=humanize_vcodec(raw_vcodec),
                acodec=humanize_acodec(raw_acodec),
                bitrate_kbps=tbr,
                filesize_bytes=size_bytes,
                display_size=disp_size,
                display_bitrate=format_bitrate(tbr),
                has_video=has_video,
                has_audio=has_audio,
            )
        )

    # Sort: video/combined by height desc, fps desc, bitrate desc; then audio by bitrate desc
    parsed.sort(
        key=lambda s: (
            1 if s.has_video else 0,
            s.height,
            s.fps,
            s.bitrate_kbps,
        ),
        reverse=True,
    )
    return sorted(heights_set, reverse=True), parsed


def _parse_subtitles(info: dict[str, Any]) -> list[SubtitleTrack]:
    manual_subs: dict[str, Any] = info.get("subtitles") or {}
    auto_subs: dict[str, Any] = info.get("automatic_captions") or {}

    tracks: list[SubtitleTrack] = []

    def friendly_lang(code: str, entries: Any) -> str:
        low = code.lower()
        if isinstance(entries, list):
            for item in entries:
                if isinstance(item, dict) and item.get("name"):
                    # Keep concise name if provided, unless we have a clean Portuguese translation
                    if low in LANG_NAMES_PT:
                        return LANG_NAMES_PT[low]
                    return str(item["name"])
        if low in LANG_NAMES_PT:
            return LANG_NAMES_PT[low]
        base = low.split("-")[0]
        if base in LANG_NAMES_PT:
            return f"{LANG_NAMES_PT[base]} ({code})"
        return code

    for code, entries in manual_subs.items():
        if code == "live_chat":
            continue
        name = friendly_lang(code, entries)
        tracks.append(SubtitleTrack(lang_code=code, label=f"{name} [{code}]", is_auto=False))

    # For automatic captions, include priority languages (PT/EN/ES) + original/common ones
    # so we don't flood the dropdown with 150 machine-translated YouTube languages,
    # while still keeping every manual track and key auto tracks accessible.
    orig_lang = str(info.get("language") or "").lower()
    for code, entries in auto_subs.items():
        if code == "live_chat":
            continue
        low = code.lower()
        is_priority = (
            low.startswith(PRIORITY_LANG_PREFIXES)
            or (orig_lang and low.startswith(orig_lang.split("-")[0]))
            or "-orig" in low
        )
        if not is_priority and len(auto_subs) > 25:
            continue
        name = friendly_lang(code, entries)
        tracks.append(
            SubtitleTrack(lang_code=code, label=f"{name} (Auto) [{code}]", is_auto=True)
        )

    def sort_key(t: SubtitleTrack) -> tuple[int, int, str]:
        low = t.lang_code.lower()
        lang_rank = 99
        for idx, pref in enumerate(PRIORITY_LANG_PREFIXES):
            if low == pref or low.startswith(pref + "-"):
                lang_rank = idx
                break
        auto_rank = 1 if t.is_auto else 0
        return (lang_rank, auto_rank, t.label.lower())

    tracks.sort(key=sort_key)
    return tracks


class VersionWorker(QThread):
    version_ready = Signal(str)

    def __init__(self, ytdlp_path: str) -> None:
        super().__init__()
        self.ytdlp_path = ytdlp_path
        self._proc: subprocess.Popen[str] | None = None
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True
        if self._proc and self._proc.poll() is None:
            kill_process_tree(self._proc.pid)

    def run(self) -> None:
        if not Path(self.ytdlp_path).exists():
            self.version_ready.emit("yt-dlp não encontrado")
            return
        try:
            self._proc = subprocess.Popen(
                [self.ytdlp_path, "--version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW,
            )
            stdout, _ = self._proc.communicate(timeout=15)
            if self._cancelled:
                return
            ver = (stdout or "").strip().splitlines()[0] if stdout else ""
            self.version_ready.emit(ver or "desconhecida")
        except Exception:
            if not self._cancelled:
                self.version_ready.emit("erro")


class UpdateWorker(QThread):
    update_finished = Signal(bool, str, str)  # (ok, message, new_version)

    def __init__(self, ytdlp_path: str) -> None:
        super().__init__()
        self.ytdlp_path = ytdlp_path

    def run(self) -> None:
        if not Path(self.ytdlp_path).exists():
            self.update_finished.emit(False, f"Executável não encontrado: {self.ytdlp_path}", "")
            return
        try:
            res = subprocess.run(
                [self.ytdlp_path, "-U"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW,
                timeout=90,
            )
            combined = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()

            ver_res = subprocess.run(
                [self.ytdlp_path, "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW,
                timeout=10,
            )
            new_ver = (ver_res.stdout or "").strip().splitlines()[0] if ver_res.stdout else ""

            low = combined.lower()
            if "up to date" in low:
                self.update_finished.emit(
                    True,
                    f"O yt-dlp já está na versão mais recente ({new_ver}).",
                    new_ver,
                )
            elif res.returncode == 0:
                self.update_finished.emit(
                    True,
                    f"yt-dlp atualizado para a versão {new_ver}.",
                    new_ver,
                )
            else:
                self.update_finished.emit(False, combined or "Falha ao atualizar o yt-dlp.", new_ver)
        except Exception as exc:
            self.update_finished.emit(False, f"Erro ao atualizar yt-dlp: {exc}", "")


class InspectWorker(QThread):
    inspected = Signal(int, object)  # (request_id, VideoInfo)
    failed = Signal(int, str)        # (request_id, error_msg)

    def __init__(self, request_id: int, url: str, settings: AppSettings) -> None:
        super().__init__()
        self.request_id = request_id
        self.url = url
        self.settings = settings
        self._proc: subprocess.Popen[str] | None = None
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True
        if self._proc and self._proc.poll() is None:
            kill_process_tree(self._proc.pid)

    def run(self) -> None:
        ytdlp = self.settings.ytdlp_path
        if not Path(ytdlp).exists():
            self.failed.emit(self.request_id, f"Executável não encontrado: {ytdlp}")
            return

        cmd = [
            ytdlp,
            *build_common_args(self.settings),
            "--dump-single-json",
            "--no-warnings",
            "--",
            self.url,
        ]
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"

        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                creationflags=CREATE_NO_WINDOW,
            )
            stdout, stderr = self._proc.communicate(timeout=45)
        except subprocess.TimeoutExpired:
            if self._proc:
                kill_process_tree(self._proc.pid)
            if not self._cancelled:
                self.failed.emit(self.request_id, "Tempo esgotado ao consultar informações do vídeo.")
            return
        except Exception as exc:
            if not self._cancelled:
                self.failed.emit(self.request_id, f"Erro ao iniciar yt-dlp: {exc}")
            return

        if self._cancelled:
            return

        if self._proc.returncode != 0 or not stdout.strip():
            err = friendly_error_message((stderr or "") + "\n" + (stdout or ""), ytdlp)
            self.failed.emit(self.request_id, err)
            return

        try:
            # Find the JSON line in stdout
            json_line = ""
            for line in reversed(stdout.splitlines()):
                s = line.strip()
                if s.startswith("{") and s.endswith("}"):
                    json_line = s
                    break
            info = json.loads(json_line or stdout)
        except Exception:
            self.failed.emit(self.request_id, "Não foi possível interpretar os dados do vídeo.")
            return

        if info.get("_type") == "playlist":
            self.failed.emit(
                self.request_id,
                "Este link é de uma playlist inteira. Cole o link direto de um vídeo único.",
            )
            return

        title = str(info.get("title") or "Vídeo sem título")
        channel = str(info.get("channel") or info.get("uploader") or info.get("extractor_key") or "")
        duration_sec = int(info.get("duration") or 0)
        thumb_url = _pick_best_thumbnail_url(info)
        thumb_bytes = _fetch_thumbnail_bytes(thumb_url) if not self._cancelled else b""
        if self._cancelled:
            return

        heights, streams = _parse_streams(info.get("formats") or [])
        subtitles = _parse_subtitles(info)
        cookies_key = f"{self.settings.cookies_source}:{self.settings.cookies_file}"

        video_info = VideoInfo(
            url=self.url,
            title=title,
            channel=channel,
            duration_seconds=duration_sec,
            duration_str=format_duration(duration_sec),
            thumbnail_url=thumb_url,
            thumbnail_bytes=thumb_bytes,
            extractor=str(info.get("extractor_key") or ""),
            available_heights=heights,
            streams=streams,
            subtitles=subtitles,
            raw_info_json=json_line or stdout,
            fetched_at=time.time(),
            cookies_key=cookies_key,
        )
        self.inspected.emit(self.request_id, video_info)


class DownloadWorker(QThread):
    progress_updated = Signal(float, str, str, str, str)  # percent, stage, speed, size, eta
    completed = Signal(str)                               # final_filepath
    cancelled = Signal()
    failed = Signal(str)

    def __init__(self, req: DownloadRequest, settings: AppSettings) -> None:
        super().__init__()
        self.req = req
        self.settings = settings
        self._proc: subprocess.Popen[str] | None = None
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True
        if self._proc and self._proc.poll() is None:
            kill_process_tree(self._proc.pid)

    def _build_command(
        self, stem_path: Path, chosen_ext: str, info_json_file: str = ""
    ) -> list[str]:
        ytdlp = self.settings.ytdlp_path
        cmd = [
            ytdlp,
            *build_common_args(self.settings),
            "--newline",
            "--no-simulate",
            "--force-overwrites",
            "--progress-template",
            "download:[PROG]|%(progress._percent_str)s|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(progress._speed_str)s|%(progress._eta_str)s",
            "--print",
            "after_move:[FILEPATH]|%(filepath)s",
            "--no-quiet",
            "--progress",
            "-o",
            f"{stem_path}.%(ext)s",
        ]

        r = self.req

        # 1. Format & Container Selection
        if r.adv_video_id or r.adv_audio_id:
            if r.adv_video_id and r.adv_audio_id and r.adv_audio_id != "none":
                fmt = f"{r.adv_video_id}+{r.adv_audio_id}"
            elif r.adv_video_id and r.adv_audio_id == "none":
                fmt = r.adv_video_id
            elif r.adv_video_id:
                if r.adv_video_has_audio:
                    fmt = r.adv_video_id
                else:
                    fmt = f"{r.adv_video_id}+ba/{r.adv_video_id}"
            else:
                fmt = r.adv_audio_id
            cmd.extend(["-f", fmt])

            if chosen_ext in ("mp4", "mkv"):
                cmd.extend(["--merge-output-format", chosen_ext, "--remux-video", chosen_ext])
            elif chosen_ext in ("mp3", "m4a"):
                cmd.extend(["-x", "--audio-format", chosen_ext, "--audio-quality", "0"])
        elif r.media_mode == "audio":
            audio_fmt = chosen_ext if chosen_ext in ("mp3", "m4a") else r.audio_format
            cmd.extend(
                [
                    "-f",
                    "ba/b",
                    "-x",
                    "--audio-format",
                    audio_fmt,
                    "--audio-quality",
                    "0",
                ]
            )
        else:
            container = chosen_ext if chosen_ext in ("mp4", "mkv") else r.video_container
            res = r.video_resolution

            if res == "best":
                cmd.extend(["-f", "bv*+ba/b"])
                if container == "mp4":
                    cmd.extend(["-S", "res,acodec:m4a,vcodec:h264,ext:mp4:m4a"])
            else:
                h = int(res)
                cmd.extend(["-f", f"bv*[height<={h}]+ba/b[height<={h}]/b"])
                if container == "mp4":
                    cmd.extend(["-S", f"res:{h},vcodec:h264,acodec:m4a,ext:mp4:m4a"])

            cmd.extend(["--merge-output-format", container, "--remux-video", container])

        # 2. Subtitles Selection
        if r.subtitles_enabled and r.subtitles_lang:
            lang = r.subtitles_lang
            if r.subtitles_is_auto is True:
                cmd.extend(["--write-auto-subs", "--sub-langs", lang])
            elif r.subtitles_is_auto is False:
                cmd.extend(["--write-subs", "--sub-langs", lang])
            else:
                cmd.extend(["--write-subs", "--write-auto-subs", "--sub-langs", f"{lang},{lang}.*"])

            if r.subtitles_mode == "embed" and r.media_mode == "video":
                cmd.append("--embed-subs")
            else:
                cmd.extend(["--convert-subs", "srt"])

        if info_json_file:
            cmd.extend(["--load-info-json", info_json_file])
        else:
            cmd.extend(["--", r.url])
        return cmd

    def _cleanup_partial_files(self, stem_path: Path) -> None:
        parent = stem_path.parent
        prefix = stem_path.name + "."
        if not parent.exists():
            return
        try:
            for item in parent.iterdir():
                if not item.is_file() or not item.name.startswith(prefix):
                    continue
                low_name = item.name.lower()
                if (
                    low_name.endswith((".part", ".ytdl", ".temp", ".vtt"))
                    or ".part-" in low_name
                    or re.search(r"\.f\d+\.[a-z0-9]+$", low_name)
                ):
                    try:
                        item.unlink()
                    except Exception:
                        pass
        except Exception:
            pass

    def _execute_ytdlp(
        self, cmd: list[str], env: dict[str, str]
    ) -> tuple[int, str, list[str]]:
        output_lines: list[str] = []
        reported_filepath = ""
        stage_text = "Baixando..."
        is_downloading_sub = False

        self._proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,  # Unbuffered binary read eliminates 8KB pipe delay on large files
            env=env,
            creationflags=CREATE_NO_WINDOW,
        )
        assert self._proc.stdout is not None

        line_buf = bytearray()
        while True:
            if self._cancelled:
                break
            chunk = self._proc.stdout.read(1)
            if not chunk:
                break
            if chunk not in (b"\n", b"\r"):
                line_buf.extend(chunk)
                continue
            if not line_buf:
                continue

            line = line_buf.decode("utf-8", errors="replace").strip()
            line_buf.clear()
            if not line:
                continue

            if line.startswith("[FILEPATH]|"):
                reported_filepath = line.split("|", 1)[1].strip()
                continue

            if line.startswith("[PROG]|"):
                parts = line.split("|")
                if len(parts) >= 7:
                    pct_raw = parts[1].strip().replace("%", "").strip()
                    try:
                        pct = max(0.0, min(100.0, float(pct_raw)))
                    except ValueError:
                        pct = 0.0

                    dl_b = int(parts[2]) if parts[2].isdigit() else 0
                    tot_b = int(parts[3]) if parts[3].isdigit() else 0
                    est_b = int(parts[4]) if parts[4].isdigit() else 0

                    if tot_b > 0:
                        size_txt = f"{format_bytes(dl_b)} / {format_bytes(tot_b)}"
                    elif est_b > 0:
                        size_txt = f"{format_bytes(dl_b)} / {format_bytes(est_b, approx=True)}"
                    elif dl_b > 0:
                        size_txt = format_bytes(dl_b)
                    else:
                        size_txt = "—"

                    speed_txt = parts[5].strip()
                    if not speed_txt or speed_txt == "NA" or "Unknown" in speed_txt:
                        speed_txt = "—"

                    eta_txt = parts[6].strip()
                    if not eta_txt or eta_txt == "NA" or "Unknown" in eta_txt:
                        eta_txt = "—"

                    # Don't flash 100% prematurely when a tiny .vtt subtitle finishes before the main video
                    shown_pct = -1.0 if is_downloading_sub else pct
                    self.progress_updated.emit(shown_pct, stage_text, speed_txt, size_txt, eta_txt)
                continue

            output_lines.append(line)
            if len(output_lines) > 80:
                output_lines.pop(0)

            if line.startswith("[download] Destination:"):
                dest_low = line.lower()
                if dest_low.endswith((".vtt", ".srt", ".ass", ".ttml", ".srv3")):
                    is_downloading_sub = True
                    stage_text = "Baixando legendas..."
                    self.progress_updated.emit(-1.0, stage_text, "—", "—", "—")
                elif self.req.media_mode == "audio" or dest_low.endswith(
                    (".m4a", ".mp3", ".opus", ".ogg", ".aac", ".wav")
                ):
                    is_downloading_sub = False
                    stage_text = "Baixando faixa de áudio..."
                else:
                    is_downloading_sub = False
                    stage_text = "Baixando vídeo..."
            elif "Extracting URL:" in line or "Downloading webpage" in line:
                self.progress_updated.emit(-1.0, "Conectando ao site do vídeo...", "—", "—", "—")
            elif "Solving JS challenges" in line:
                self.progress_updated.emit(-1.0, "Liberando stream de alta definição...", "—", "—", "—")
            elif line.startswith("[download] Sleeping"):
                self.progress_updated.emit(-1.0, "Iniciando transferência...", "—", "—", "—")
            elif line.startswith(("[Merger]", "[VideoRemuxer]")):
                stage_text = "Mesclando áudio e vídeo com FFmpeg..."
                self.progress_updated.emit(-1.0, stage_text, "—", "Processando", "—")
            elif line.startswith("[ExtractAudio]"):
                stage_text = "Convertendo áudio com FFmpeg..."
                self.progress_updated.emit(-1.0, stage_text, "—", "Processando", "—")
            elif line.startswith(("[EmbedSubtitle]", "[VideoConvertor]")):
                stage_text = "Embutindo legendas no vídeo..."
                self.progress_updated.emit(-1.0, stage_text, "—", "Processando", "—")
            elif line.startswith("[SubtitlesConvertor]"):
                stage_text = "Convertendo legenda para .srt..."
                self.progress_updated.emit(-1.0, stage_text, "—", "Processando", "—")

        ret = self._proc.wait()
        return ret, reported_filepath, output_lines

    def run(self) -> None:
        ytdlp = self.settings.ytdlp_path
        if not Path(ytdlp).exists():
            self.failed.emit(f"Executável não encontrado: {ytdlp}")
            return

        target_path = Path(self.req.target_file)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        chosen_ext = target_path.suffix.lstrip(".").lower()
        stem_path = target_path.with_suffix("") if chosen_ext else target_path

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"

        self.progress_updated.emit(-1.0, "Iniciando yt-dlp...", "—", "—", "—")

        temp_info_path: Path | None = None
        if self.req.cached_info_json:
            try:
                fd, tmp_name = tempfile.mkstemp(prefix="ytdlp_info_", suffix=".json")
                os.close(fd)
                temp_info_path = Path(tmp_name)
                temp_info_path.write_text(self.req.cached_info_json, encoding="utf-8")
            except Exception:
                temp_info_path = None

        try:
            cmd = self._build_command(
                stem_path, chosen_ext, str(temp_info_path) if temp_info_path else ""
            )
            ret, reported_filepath, output_lines = self._execute_ytdlp(cmd, env)

            # Automatic fallback to fresh extraction if cached info-json expired or failed
            if ret != 0 and temp_info_path and not self._cancelled:
                self.progress_updated.emit(-1.0, "Atualizando sessão do vídeo...", "—", "—", "—")
                cmd_fresh = self._build_command(stem_path, chosen_ext, "")
                ret, reported_filepath, output_lines = self._execute_ytdlp(cmd_fresh, env)
        except Exception as exc:
            if self._cancelled:
                self._cleanup_partial_files(stem_path)
                self.cancelled.emit()
            else:
                self.failed.emit(f"Erro durante o download: {exc}")
            return
        finally:
            if temp_info_path and temp_info_path.exists():
                try:
                    temp_info_path.unlink()
                except Exception:
                    pass

        if self._cancelled:
            self._cleanup_partial_files(stem_path)
            self.cancelled.emit()
            return

        if ret != 0:
            err = friendly_error_message("\n".join(output_lines), ytdlp)
            self.failed.emit(err)
            return

        final_file = ""
        if reported_filepath and Path(reported_filepath).exists():
            final_file = reported_filepath
        elif target_path.exists():
            final_file = str(target_path)
        else:
            for ext_try in ("mp4", "mkv", "mp3", "m4a", "webm"):
                cand = Path(f"{stem_path}.{ext_try}")
                if cand.exists():
                    final_file = str(cand)
                    break

        self.progress_updated.emit(100.0, "Concluído", "—", "100%", "00:00")
        self.completed.emit(final_file or str(target_path))

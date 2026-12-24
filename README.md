# yt-dlp Studio

A minimalist, high-performance native Windows desktop GUI for [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) and `FFmpeg`, built with **Python** and **PySide6 (Qt 6)**.

Designed specifically for **single-video on-demand downloads** (`--no-playlist` always enforced), featuring a sober monochrome dark aesthetic (Zinc/Obsidian), native Windows 10/11 dark title bar, asynchronous metadata preview, full Win32 taskbar pinning support, and a native **"Save As"** workflow on every download.

![yt-dlp Studio Main Interface](docs/preview-main.png)

---

## Overview & Philosophy

Most `yt-dlp` frontends either try to replicate complex queue managers or expose dozens of obscure CLI flags on the main window. **yt-dlp Studio** takes the opposite approach:

1. **Focused single-video workflow:** strips accidental playlist parameters (`&list=...`) automatically so pasting a link from a YouTube Mix or playlist never triggers unintended bulk downloads.
2. **Non-blocking automatic preview:** pasting a URL immediately queries metadata in the background (16:9 thumbnail, title, channel, platform, duration, available resolutions, and subtitle tracks) while keeping the **Download** button unlocked so you never have to wait if you are in a hurry.
3. **Accelerated download startup (`--load-info-json`):** once preview metadata is loaded, clicking **Download** reuses the signed session JSON in memory—skipping duplicate extractor requests, JavaScript challenge solving, and anti-bot sleep delays before byte transfer begins.
4. **Clean, distraction-free UI:** zero emojis, zero visual clutter, zero flashing console windows (`CREATE_NO_WINDOW` + `pythonw.exe`), and secondary panels kept collapsed until needed.

![Expanded View with Subtitles, Streams Table, and Real-Time Progress](docs/preview-expanded.png)

---

## Key Features

### 1. Streamlined Video & Audio Selection
* **Video Mode:**
  * Resolutions: `Best available`, `2160p (4K)`, `1440p (QHD)`, `1080p (Full HD)`, `720p (HD)`, `480p`, and `360p` — dynamically annotating the actual maximum resolution detected on the inspected video.
  * Containers:
    * **`MP4` (Wide compatibility):** applies smart stream sorting (`-S`) prioritizing universally playable codecs on Windows (`H.264` + `AAC/M4A` up to 1080p, or true 4K/QHD video paired with `M4A` audio without resolution downgrade) and lossless remuxing/merging via `FFmpeg`.
    * **`MKV` (Original):** preserves highest-bitrate original streams (`AV1` / `VP9` + `Opus`) without transcoding.
* **Audio Mode:**
  * Direct best-audio extraction (`-f ba/b -x`) converted at top VBR quality (`--audio-quality 0`) to **`MP3`** or **`M4A`**.

### 2. Optional Technical Stream Inspector (`Streams`)
* Collapsible panel displaying every stream returned by `yt-dlp` (`ID`, `Type`, `Resolution/FPS`, `Extension`, `Codecs`, `Bitrate`, and `Estimated Size`).
* Click any row in the table (or use the override dropdowns) to pair a specific video stream ID with a specific audio stream ID—or select `Audio: No audio` for muted video downloads.

### 3. Integrated Subtitles
* Toggling **Subtitles** lists the video's actual subtitle tracks, prioritizing **English**, **Portuguese**, and **Spanish** while distinguishing manual captions from auto-generated tracks (`Auto`).
* Choose between:
  * **Embed in video** (`--embed-subs` muxed directly into `MP4`/`MKV`).
  * **Separate `.srt` file** (`--convert-subs srt` saved alongside the media file).

### 4. Browser Cookie Authentication
* Built-in selector to authenticate requests using cookies from **`Edge`**, **`Chrome`**, **`Firefox`**, or **`Brave`** (`--cookies-from-browser`), plus support for Netscape **`cookies.txt`** files (useful when Chromium browsers lock their SQLite cookie store while open on Windows).
* Switching cookie sources while a URL is present automatically triggers a fresh metadata inspection.

### 5. Native YouTube JS Challenge Support (`EJS` / Deno)
* Modern `yt-dlp` releases (`2025.11+` / `2026.x`) require an external JavaScript runtime to solve YouTube's dynamic signature challenges and avoid `HTTP 403 Forbidden` errors on HD/4K streams.
* **yt-dlp Studio** automatically detects a portable `.\bin\deno.exe` binary (installed automatically by `install.ps1`) or system-wide `Deno`, `Node.js`, or `Bun` installations, passing `--js-runtimes` transparently.

### 6. Real-Time Unbuffered Progress, Clean Cancellation & Self-Update
* **Unbuffered binary stdout reader (`bufsize=0` + `PYTHONUNBUFFERED=1`):** eliminates Windows pipe-buffering delays on large multi-hundred-megabyte files, updating percentage, transferred size (`MB / GB`), transfer speed (`MiB/s`), and `ETA` smoothly in real time.
* **Process-tree cancellation:** clicking **Cancel** terminates `yt-dlp.exe` and any child `FFmpeg` processes via `taskkill /F /T` and cleans up partial artifacts (`.part`, `.ytdl`, `.temp`, `.vtt`).
* **Native Windows Taskbar Pinning:** stamps Win32 COM `IPropertyStore` relaunch properties (`AppUserModel.ID`, `RelaunchCommand`, `RelaunchIconResource`, and `RelaunchDisplayNameResource`) onto both the live `HWND` and Start Menu / Desktop `.lnk` shortcuts so pinning to the Windows 10/11 Taskbar preserves the custom icon and launch arguments.
* **One-click `yt-dlp` updater:** discreet `Update yt-dlp` action in the footer executes `yt-dlp.exe -U` asynchronously without opening a terminal.

---

## Architecture

```mermaid
flowchart LR
    A["app.pyw<br/>Bootstrap & AppUserModelID"] --> B["ui_main.py<br/>MainWindow (PySide6)"]
    B --> C["theme.py<br/>Monochrome QSS, DWM Dark Bar & HWND Props"]
    B --> D["config.py<br/>JSON Settings & Binary Discovery"]
    B --> E["ytdlp_service.py<br/>Async QThread Workers"]
    E --> F["InspectWorker<br/>--dump-single-json"]
    E --> G["DownloadWorker<br/>--load-info-json & Unbuffered Progress"]
    E --> H["VersionWorker / UpdateWorker<br/>--version & -U"]
    F --> I["yt-dlp.exe + Deno (EJS)"]
    G --> I
    G --> J["FFmpeg<br/>Merge / Remux / Audio / Subtitles"]
```

### Project Structure

| File | Responsibility |
| :--- | :--- |
| `app.pyw` | Windowless entry point (`pythonw.exe`), `stdout`/`stderr` stream guards, process-level `AppUserModelID` registration, and top-level crash dialog handler. |
| `ui_main.py` | `PySide6` main window, URL debounce, `16:9` thumbnail decoding (with `Pillow` fallback for `WebP`/`AVIF`), dynamic window height fitting, and native `Save As` workflow. |
| `ytdlp_service.py` | `yt-dlp.exe` integration layer: CLI flag builder, temporary `info.json` session reuse, stream/subtitle parsers, unbuffered `--progress-template` streaming, friendly error translation, and process-tree cleanup. |
| `theme.py` | Monochrome dark Qt stylesheet (QSS), Windows 10/11 immersive dark title bar (`dwmapi.dll`), and Win32 `SHGetPropertyStoreForWindow` taskbar pinning metadata. |
| `config.py` | Persistent user preferences (`settings.json`) and automatic path discovery for `yt-dlp.exe`, `FFmpeg` (including `WinGet` packages), and JS runtimes (`Deno`/`Node`/`Bun`). |
| `setup_shortcut.py` | Supersampled multi-size `.ico` generator (`assets/app_icon.ico`), UI SVGs (`assets/check.svg`, `assets/chevron_down.svg`), portable `.bat` launcher, and COM `IShellLinkW` + `IPropertyStore` Desktop/Start Menu shortcuts. |
| `install.ps1` | Automated PowerShell installer (creates `.venv`, installs dependencies, downloads portable `yt-dlp.exe` and `deno.exe` if missing, and creates Windows shortcuts). |

---

## Prerequisites

* **Operating System:** Windows 10 (20H1+) or Windows 11 (x64).
* **Python:** Python `3.10` or newer (tested up to Python `3.14`).
* **FFmpeg:** Required for merging high-definition video + audio streams, extracting `MP3`/`M4A`, and converting/embedding subtitles.
  * Install easily via `WinGet` if not already present:
    ```powershell
    winget install Gyan.FFmpeg
    ```
* **yt-dlp:** Automatically detected from `.\bin\yt-dlp.exe`, the project root, `%USERPROFILE%\yt-dlp.exe`, or system `PATH`. `install.ps1` downloads the official binary automatically if none is found.

---

## Quick Installation (Recommended)

1. Clone or download this repository:
   ```powershell
   git clone https://github.com/pierini-hard/yt-dlp-studio.git
   cd yt-dlp-studio
   ```
2. Run the automated PowerShell setup script:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```

The installer sets up `.venv`, installs `PySide6` and `Pillow`, ensures `yt-dlp.exe` and `deno.exe` are available, generates the custom monochrome icon, and registers **yt-dlp Studio** on your Desktop and Windows Start Menu.

### Manual Installation

```powershell
# 1. Create virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Generate icons, portable .bat launcher, and Desktop / Start Menu shortcuts
.\.venv\Scripts\python.exe setup_shortcut.py

# 3. Run without a console window
.\.venv\Scripts\pythonw.exe app.pyw
```

---

## Usage

1. Launch **yt-dlp Studio** from your Desktop, Start Menu, or `Launch yt-dlp Studio.bat`.
2. Click **Paste** (or paste a video URL into the top bar). The thumbnail, title, duration, and max resolution load automatically.
3. Choose **Video** (resolution + `MP4` or `MKV`) or **Audio** (`MP3` or `M4A`).
   * *Optional:* enable **Subtitles** to pick a language and mode (embedded or `.srt`), choose **Cookies** for restricted videos, or click **Streams** to select custom stream IDs from the technical table.
4. Click **Download** (or press `Enter` in the URL box) and choose your destination folder and filename in the native Windows **Save As** dialog.
5. Once finished, click **Open** to play the file or **Show in folder** to highlight it in Windows Explorer.

> **Note on Browser Cookies on Windows:** recent versions of Chrome and Edge use *App-Bound Encryption* and lock their cookie database while the browser is running. For restricted downloads, prefer **Firefox** under `Cookies` (works while open), close Chrome/Edge before downloading, or export a Netscape `cookies.txt` file and select `Cookies: File...`.

---

## License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for details.

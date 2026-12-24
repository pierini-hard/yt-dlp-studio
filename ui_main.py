from __future__ import annotations

import io
import os
import subprocess
import time
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config import APP_NAME, ICON_PATH, AppSettings
from theme import (
    DARK_STYLESHEET,
    apply_windows_dark_titlebar,
    apply_windows_taskbar_identity,
)
from ytdlp_service import (
    DownloadRequest,
    DownloadWorker,
    InspectWorker,
    StreamOption,
    SubtitleTrack,
    UpdateWorker,
    VersionWorker,
    VideoInfo,
    looks_like_url,
    sanitize_filename,
)

THUMB_W = 176
THUMB_H = 99

RESOLUTION_CHOICES: list[tuple[str, str]] = [
    ("best", "Melhor disponível"),
    ("2160", "2160p (4K)"),
    ("1440", "1440p (QHD)"),
    ("1080", "1080p (Full HD)"),
    ("720", "720p (HD)"),
    ("480", "480p"),
    ("360", "360p"),
]

COOKIES_CHOICES: list[tuple[str, str]] = [
    ("none", "Cookies: Nenhum"),
    ("edge", "Cookies: Edge"),
    ("chrome", "Cookies: Chrome"),
    ("firefox", "Cookies: Firefox"),
    ("brave", "Cookies: Brave"),
    ("file", "Cookies: Arquivo..."),
]


def make_placeholder_thumbnail(state: str = "idle") -> QPixmap:
    """Draws a clean geometric 16:9 vector placeholder without any font glyphs or emojis."""
    pix = QPixmap(THUMB_W, THUMB_H)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    path = QPainterPath()
    path.addRoundedRect(QRectF(0.5, 0.5, THUMB_W - 1, THUMB_H - 1), 5, 5)
    painter.fillPath(path, QColor("#17171C"))
    painter.setPen(QPen(QColor("#24242C"), 1.0))
    painter.drawPath(path)

    cx = THUMB_W / 2.0
    cy = THUMB_H / 2.0
    stroke_pen = QPen(QColor("#3E3E4A"), 1.4)
    stroke_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    stroke_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(stroke_pen)

    if state == "loading":
        # Three subtle minimal dots
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#4A4A57"))
        for dx in (-10.0, 0.0, 10.0):
            painter.drawEllipse(QPointF(cx + dx, cy), 2.2, 2.2)
    elif state == "error":
        # Minimal circle with subtle exclamation line
        painter.drawEllipse(QPointF(cx, cy), 11.0, 11.0)
        painter.drawLine(QPointF(cx, cy - 4.5), QPointF(cx, cy + 1.0))
        painter.drawPoint(QPointF(cx, cy + 4.8))
    else:
        # Subtle outlined media frame + minimal play triangle outline
        painter.drawRoundedRect(QRectF(cx - 16, cy - 11, 32, 22), 3, 3)
        tri = QPolygonF(
            [
                QPointF(cx - 3.0, cy - 4.5),
                QPointF(cx - 3.0, cy + 4.5),
                QPointF(cx + 4.8, cy),
            ]
        )
        painter.drawPolygon(tri)

    painter.end()
    return pix


def decode_rounded_thumbnail(raw_bytes: bytes) -> QPixmap | None:
    if not raw_bytes:
        return None

    qimg = QImage()
    loaded = qimg.loadFromData(raw_bytes)
    if not loaded or qimg.isNull():
        try:
            pil_img = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
            data = pil_img.tobytes("raw", "RGBA")
            qimg = QImage(
                data,
                pil_img.width,
                pil_img.height,
                pil_img.width * 4,
                QImage.Format.Format_RGBA8888,
            ).copy()
        except Exception:
            return None

    scaled = QPixmap.fromImage(qimg).scaled(
        THUMB_W,
        THUMB_H,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    x = max(0, (scaled.width() - THUMB_W) // 2)
    y = max(0, (scaled.height() - THUMB_H) // 2)
    cropped = scaled.copy(x, y, THUMB_W, THUMB_H)

    out = QPixmap(THUMB_W, THUMB_H)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, THUMB_W, THUMB_H), 5, 5)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)

    painter.setClipping(False)
    painter.setPen(QPen(QColor("#26262F"), 1))
    painter.drawRoundedRect(QRectF(0.5, 0.5, THUMB_W - 1, THUMB_H - 1), 5, 5)
    painter.end()
    return out


def make_divider() -> QFrame:
    line = QFrame()
    line.setObjectName("Divider")
    line.setFrameShape(QFrame.Shape.HLine)
    return line


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings = AppSettings.load()
        self.current_info: VideoInfo | None = None
        self.last_inspected_url: str = ""
        self.inspect_seq: int = 0
        self.last_completed_file: str = ""

        self.inspect_worker: InspectWorker | None = None
        self.download_worker: DownloadWorker | None = None
        self.version_worker: VersionWorker | None = None
        self.update_worker: UpdateWorker | None = None

        self.setWindowTitle(APP_NAME)
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.setMinimumWidth(580)
        self.resize(610, 390)
        self.setStyleSheet(DARK_STYLESHEET)

        self._url_debounce = QTimer(self)
        self._url_debounce.setSingleShot(True)
        self._url_debounce.setInterval(350)
        self._url_debounce.timeout.connect(self._trigger_inspect_from_input)

        self._build_ui()
        self._restore_settings_to_ui()
        self._fetch_initial_version()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        hwnd = int(self.winId())
        apply_windows_dark_titlebar(hwnd)
        apply_windows_taskbar_identity(hwnd)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._persist_ui_settings()
        if self.inspect_worker and self.inspect_worker.isRunning():
            self.inspect_worker.cancel()
            self.inspect_worker.wait(1500)
        if self.version_worker and self.version_worker.isRunning():
            self.version_worker.cancel()
            self.version_worker.wait(2000)
        if self.update_worker and self.update_worker.isRunning():
            self.update_worker.wait(1500)
        if self.download_worker and self.download_worker.isRunning():
            reply = QMessageBox.question(
                self,
                "Download em andamento",
                "Há um download em andamento. Deseja cancelá-lo e sair?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.download_worker.cancel()
            self.download_worker.wait(2500)
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("RootWidget")
        self.setCentralWidget(root)

        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(18, 16, 18, 12)
        main_layout.setSpacing(12)

        # 1. URL Bar
        url_row = QHBoxLayout()
        url_row.setSpacing(8)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Cole a URL do vídeo")
        self.url_input.setClearButtonEnabled(True)
        self.url_input.textChanged.connect(self._on_url_text_changed)
        self.url_input.returnPressed.connect(self._on_url_return_pressed)
        url_row.addWidget(self.url_input, 1)

        self.btn_paste = QPushButton("Colar")
        self.btn_paste.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_paste.setToolTip("Colar da área de transferência")
        self.btn_paste.clicked.connect(self._on_paste_clicked)
        url_row.addWidget(self.btn_paste)

        main_layout.addLayout(url_row)

        # 2. Clean Preview Surface
        self.preview_card = QFrame()
        self.preview_card.setObjectName("PreviewSurface")
        preview_layout = QHBoxLayout(self.preview_card)
        preview_layout.setContentsMargins(11, 11, 14, 11)
        preview_layout.setSpacing(14)

        self.lbl_thumb = QLabel()
        self.lbl_thumb.setFixedSize(THUMB_W, THUMB_H)
        self.lbl_thumb.setPixmap(make_placeholder_thumbnail("idle"))
        preview_layout.addWidget(self.lbl_thumb, 0, Qt.AlignmentFlag.AlignVCenter)

        meta_col = QVBoxLayout()
        meta_col.setSpacing(4)
        meta_col.setContentsMargins(0, 2, 0, 2)

        self.lbl_video_title = QLabel("Nenhum vídeo carregado")
        self.lbl_video_title.setObjectName("VideoTitle")
        self.lbl_video_title.setWordWrap(True)
        meta_col.addWidget(self.lbl_video_title)

        self.lbl_video_channel = QLabel("Cole uma URL para inspecionar ou baixar diretamente.")
        self.lbl_video_channel.setObjectName("VideoMeta")
        self.lbl_video_channel.setWordWrap(True)
        meta_col.addWidget(self.lbl_video_channel)

        meta_col.addStretch(1)

        info_bottom = QHBoxLayout()
        info_bottom.setSpacing(8)

        self.lbl_video_specs = QLabel("")
        self.lbl_video_specs.setObjectName("MutedLabel")
        self.lbl_video_specs.setVisible(False)
        info_bottom.addWidget(self.lbl_video_specs)

        self.btn_retry_inspect = QPushButton("Tentar novamente")
        self.btn_retry_inspect.setObjectName("GhostButton")
        self.btn_retry_inspect.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_retry_inspect.setVisible(False)
        self.btn_retry_inspect.clicked.connect(self._force_reinspect)
        info_bottom.addWidget(self.btn_retry_inspect)

        info_bottom.addStretch(1)
        meta_col.addLayout(info_bottom)

        preview_layout.addLayout(meta_col, 1)
        main_layout.addWidget(self.preview_card)

        # 3. Controls Section (Flat architectural layout, zero nested card borders)
        self.options_section = QWidget()
        opts_layout = QVBoxLayout(self.options_section)
        opts_layout.setContentsMargins(0, 2, 0, 2)
        opts_layout.setSpacing(10)

        # 3a. Primary Format Row
        format_row = QHBoxLayout()
        format_row.setSpacing(8)

        # Unified Segmented Control Track
        seg_track = QFrame()
        seg_track.setObjectName("SegmentTrack")
        seg_layout = QHBoxLayout(seg_track)
        seg_layout.setContentsMargins(2, 2, 2, 2)
        seg_layout.setSpacing(2)

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)

        self.btn_mode_video = QPushButton("Vídeo")
        self.btn_mode_video.setObjectName("SegmentButton")
        self.btn_mode_video.setCheckable(True)
        self.btn_mode_video.setChecked(True)
        self.btn_mode_video.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_mode_audio = QPushButton("Áudio")
        self.btn_mode_audio.setObjectName("SegmentButton")
        self.btn_mode_audio.setCheckable(True)
        self.btn_mode_audio.setCursor(Qt.CursorShape.PointingHandCursor)

        self.mode_group.addButton(self.btn_mode_video)
        self.mode_group.addButton(self.btn_mode_audio)
        self.btn_mode_video.toggled.connect(self._on_media_mode_changed)

        seg_layout.addWidget(self.btn_mode_video)
        seg_layout.addWidget(self.btn_mode_audio)
        format_row.addWidget(seg_track)

        # Video selectors
        self.combo_resolution = QComboBox()
        for code, label in RESOLUTION_CHOICES:
            self.combo_resolution.addItem(label, code)
        self.combo_resolution.currentIndexChanged.connect(self._persist_ui_settings)
        format_row.addWidget(self.combo_resolution, 1)

        self.combo_container = QComboBox()
        self.combo_container.addItem("MP4", "mp4")
        self.combo_container.addItem("MKV", "mkv")
        self.combo_container.setMinimumWidth(84)
        self.combo_container.setToolTip("MP4 (alta compatibilidade) ou MKV (streams originais)")
        self.combo_container.currentIndexChanged.connect(self._persist_ui_settings)
        format_row.addWidget(self.combo_container)

        # Audio selector
        self.combo_audio_fmt = QComboBox()
        self.combo_audio_fmt.addItem("MP3", "mp3")
        self.combo_audio_fmt.addItem("M4A", "m4a")
        self.combo_audio_fmt.setVisible(False)
        self.combo_audio_fmt.currentIndexChanged.connect(self._persist_ui_settings)
        format_row.addWidget(self.combo_audio_fmt, 1)

        opts_layout.addLayout(format_row)

        # 3b. Secondary Row (Subtitles + Cookies + Advanced Streams toggle)
        extras_row = QHBoxLayout()
        extras_row.setSpacing(12)

        self.chk_subtitles = QCheckBox("Legendas")
        self.chk_subtitles.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_subtitles.toggled.connect(self._on_subtitles_toggled)
        extras_row.addWidget(self.chk_subtitles)

        self.combo_cookies = QComboBox()
        for code, label in COOKIES_CHOICES:
            self.combo_cookies.addItem(label, code)
        self.combo_cookies.setMinimumWidth(148)
        self.combo_cookies.setToolTip(
            "Autenticação opcional via cookies para vídeos privados ou restritos"
        )
        self.combo_cookies.activated.connect(self._on_cookies_activated)
        extras_row.addWidget(self.combo_cookies)

        extras_row.addStretch(1)

        self.btn_toggle_advanced = QPushButton("Streams")
        self.btn_toggle_advanced.setObjectName("GhostButton")
        self.btn_toggle_advanced.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_advanced.clicked.connect(self._on_toggle_advanced)
        extras_row.addWidget(self.btn_toggle_advanced)

        opts_layout.addLayout(extras_row)

        # 3c. Collapsible Subtitles Row (Flat, clean alignment)
        self.subtitles_frame = QWidget()
        self.subtitles_frame.setVisible(False)
        subs_layout = QHBoxLayout(self.subtitles_frame)
        subs_layout.setContentsMargins(0, 2, 0, 0)
        subs_layout.setSpacing(8)

        lbl_sub_lang = QLabel("Idioma")
        lbl_sub_lang.setObjectName("MutedLabel")
        subs_layout.addWidget(lbl_sub_lang)

        self.combo_sub_lang = QComboBox()
        self._populate_default_subtitle_choices()
        subs_layout.addWidget(self.combo_sub_lang, 1)

        self.combo_sub_mode = QComboBox()
        self.combo_sub_mode.addItem("Embutir no vídeo", "embed")
        self.combo_sub_mode.addItem("Arquivo .srt separado", "srt")
        self.combo_sub_mode.currentIndexChanged.connect(self._persist_ui_settings)
        subs_layout.addWidget(self.combo_sub_mode)

        opts_layout.addWidget(self.subtitles_frame)

        # 3d. Collapsible Advanced Streams Panel
        self.advanced_frame = QWidget()
        self.advanced_frame.setVisible(False)
        adv_layout = QVBoxLayout(self.advanced_frame)
        adv_layout.setContentsMargins(0, 4, 0, 0)
        adv_layout.setSpacing(8)

        adv_combos_row = QHBoxLayout()
        adv_combos_row.setSpacing(8)

        self.combo_adv_video = QComboBox()
        self.combo_adv_video.addItem("Vídeo: Automático", ("", False))
        self.combo_adv_video.currentIndexChanged.connect(self._update_advanced_badge)
        adv_combos_row.addWidget(self.combo_adv_video, 1)

        self.combo_adv_audio = QComboBox()
        self.combo_adv_audio.addItem("Áudio: Automático", "")
        self.combo_adv_audio.addItem("Áudio: Sem áudio", "none")
        self.combo_adv_audio.currentIndexChanged.connect(self._update_advanced_badge)
        adv_combos_row.addWidget(self.combo_adv_audio, 1)

        self.btn_reset_adv = QPushButton("Redefinir")
        self.btn_reset_adv.setObjectName("GhostButton")
        self.btn_reset_adv.setToolTip("Voltar para seleção automática")
        self.btn_reset_adv.clicked.connect(self._reset_advanced_selection)
        adv_combos_row.addWidget(self.btn_reset_adv)

        adv_layout.addLayout(adv_combos_row)

        self.table_streams = QTableWidget(0, 7)
        self.table_streams.setHorizontalHeaderLabels(
            ["ID", "Tipo", "Resolução", "Ext", "Codec", "Bitrate", "Tamanho"]
        )
        self.table_streams.verticalHeader().setVisible(False)
        self.table_streams.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_streams.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_streams.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table_streams.setAlternatingRowColors(True)
        self.table_streams.setFixedHeight(155)
        header = self.table_streams.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.table_streams.cellClicked.connect(self._on_stream_table_row_clicked)
        adv_layout.addWidget(self.table_streams)

        opts_layout.addWidget(self.advanced_frame)
        main_layout.addWidget(self.options_section)

        # 4. Primary Action Row
        action_row = QHBoxLayout()
        action_row.setSpacing(8)

        self.btn_download = QPushButton("Baixar")
        self.btn_download.setObjectName("PrimaryButton")
        self.btn_download.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_download.setEnabled(False)
        self.btn_download.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.btn_download.clicked.connect(self._on_download_clicked)
        action_row.addWidget(self.btn_download, 1)

        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.setObjectName("DangerButton")
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.setVisible(False)
        self.btn_cancel.clicked.connect(self._on_cancel_clicked)
        action_row.addWidget(self.btn_cancel)

        main_layout.addLayout(action_row)

        # 5. Minimalist Progress Section (Hidden until first download)
        self.progress_card = QWidget()
        self.progress_card.setVisible(False)
        prog_layout = QVBoxLayout(self.progress_card)
        prog_layout.setContentsMargins(0, 4, 0, 2)
        prog_layout.setSpacing(6)

        prog_layout.addWidget(make_divider())
        prog_layout.addSpacing(2)

        prog_top = QHBoxLayout()
        self.lbl_prog_stage = QLabel("Preparando...")
        self.lbl_prog_stage.setObjectName("StageLabel")
        prog_top.addWidget(self.lbl_prog_stage, 1)

        self.lbl_prog_pct = QLabel("")
        self.lbl_prog_pct.setObjectName("PercentLabel")
        prog_top.addWidget(self.lbl_prog_pct)
        prog_layout.addLayout(prog_top)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 1000)
        self.progress_bar.setValue(0)
        prog_layout.addWidget(self.progress_bar)

        prog_bottom = QHBoxLayout()
        prog_bottom.setSpacing(8)
        self.lbl_prog_metrics = QLabel("")
        self.lbl_prog_metrics.setObjectName("MutedLabel")
        prog_bottom.addWidget(self.lbl_prog_metrics, 1)

        self.btn_open_file = QPushButton("Abrir")
        self.btn_open_file.setObjectName("GhostButton")
        self.btn_open_file.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_file.setVisible(False)
        self.btn_open_file.clicked.connect(self._on_open_file_clicked)
        prog_bottom.addWidget(self.btn_open_file)

        self.btn_open_folder = QPushButton("Mostrar na pasta")
        self.btn_open_folder.setObjectName("GhostButton")
        self.btn_open_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_folder.setVisible(False)
        self.btn_open_folder.clicked.connect(self._on_open_folder_clicked)
        prog_bottom.addWidget(self.btn_open_folder)

        prog_layout.addLayout(prog_bottom)
        main_layout.addWidget(self.progress_card)

        main_layout.addStretch(1)

        # 6. Discreet Minimal Footer (Version + Update action)
        main_layout.addWidget(make_divider())

        footer_row = QHBoxLayout()
        footer_row.setContentsMargins(0, 0, 0, 0)
        footer_row.setSpacing(8)

        self.lbl_version = QLabel("yt-dlp")
        self.lbl_version.setObjectName("FooterLabel")
        footer_row.addWidget(self.lbl_version)

        footer_row.addStretch(1)

        self.btn_update_ytdlp = QPushButton("Atualizar yt-dlp")
        self.btn_update_ytdlp.setObjectName("FooterButton")
        self.btn_update_ytdlp.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_update_ytdlp.setToolTip("Executar 'yt-dlp.exe -U'")
        self.btn_update_ytdlp.clicked.connect(self._on_update_ytdlp_clicked)
        footer_row.addWidget(self.btn_update_ytdlp)

        main_layout.addLayout(footer_row)

    # ------------------------------------------------------------------
    # Settings Sync
    # ------------------------------------------------------------------
    def _restore_settings_to_ui(self) -> None:
        s = self.settings
        if s.media_mode == "audio":
            self.btn_mode_audio.setChecked(True)
        else:
            self.btn_mode_video.setChecked(True)

        idx_res = self.combo_resolution.findData(s.video_resolution)
        if idx_res >= 0:
            self.combo_resolution.setCurrentIndex(idx_res)

        idx_cont = self.combo_container.findData(s.video_container)
        if idx_cont >= 0:
            self.combo_container.setCurrentIndex(idx_cont)

        idx_aud = self.combo_audio_fmt.findData(s.audio_format)
        if idx_aud >= 0:
            self.combo_audio_fmt.setCurrentIndex(idx_aud)

        idx_cook = self.combo_cookies.findData(s.cookies_source)
        if idx_cook >= 0:
            self.combo_cookies.setCurrentIndex(idx_cook)
        self._refresh_cookies_tooltip()

        idx_sub_mode = self.combo_sub_mode.findData(s.subtitles_mode)
        if idx_sub_mode >= 0:
            self.combo_sub_mode.setCurrentIndex(idx_sub_mode)

        self.chk_subtitles.setChecked(bool(s.subtitles_enabled))
        self._sync_mode_visibility()

    def _persist_ui_settings(self) -> None:
        s = self.settings
        s.media_mode = "audio" if self.btn_mode_audio.isChecked() else "video"
        s.video_resolution = str(self.combo_resolution.currentData() or "best")
        s.video_container = str(self.combo_container.currentData() or "mp4")
        s.audio_format = str(self.combo_audio_fmt.currentData() or "mp3")
        s.cookies_source = str(self.combo_cookies.currentData() or "none")
        s.subtitles_enabled = self.chk_subtitles.isChecked()
        s.subtitles_mode = str(self.combo_sub_mode.currentData() or "embed")
        sub_data = self.combo_sub_lang.currentData()
        if isinstance(sub_data, tuple) and sub_data[0]:
            s.subtitles_lang = str(sub_data[0])
        s.save()

    def _sync_mode_visibility(self) -> None:
        is_video = self.btn_mode_video.isChecked()
        self.combo_resolution.setVisible(is_video)
        self.combo_container.setVisible(is_video)
        self.combo_audio_fmt.setVisible(not is_video)

        if not is_video:
            idx_srt = self.combo_sub_mode.findData("srt")
            if idx_srt >= 0:
                self.combo_sub_mode.setCurrentIndex(idx_srt)
            self.combo_sub_mode.setEnabled(False)
        else:
            self.combo_sub_mode.setEnabled(True)

        self.subtitles_frame.setVisible(self.chk_subtitles.isChecked())
        self._adjust_window_height()

    def _adjust_window_height(self) -> None:
        def _do_resize() -> None:
            if self.isMaximized():
                return
            for sub in (
                self.subtitles_frame,
                self.advanced_frame,
                self.options_section,
                self.preview_card,
                self.progress_card,
            ):
                if sub.layout():
                    sub.layout().activate()
            cw = self.centralWidget()
            if cw and cw.layout():
                cw.layout().activate()
                target_h = cw.sizeHint().height()
                self.setMinimumHeight(target_h)
                self.resize(self.width(), target_h)

        QTimer.singleShot(0, _do_resize)

    # ------------------------------------------------------------------
    # Version & Self-Update (yt-dlp -U)
    # ------------------------------------------------------------------
    def _fetch_initial_version(self) -> None:
        self.version_worker = VersionWorker(self.settings.ytdlp_path)
        self.version_worker.version_ready.connect(self._on_version_ready)
        self.version_worker.start()

    def _on_version_ready(self, ver: str) -> None:
        self.lbl_version.setText(f"yt-dlp {ver}" if ver and ver[0].isdigit() else f"yt-dlp ({ver})")

    def _on_update_ytdlp_clicked(self) -> None:
        if self.update_worker and self.update_worker.isRunning():
            return
        if self.download_worker and self.download_worker.isRunning():
            QMessageBox.information(
                self,
                "Aguarde",
                "Aguarde o término do download atual antes de atualizar o yt-dlp.",
            )
            return

        self.btn_update_ytdlp.setEnabled(False)
        self.btn_update_ytdlp.setText("Verificando...")
        self.update_worker = UpdateWorker(self.settings.ytdlp_path)
        self.update_worker.update_finished.connect(self._on_update_finished)
        self.update_worker.start()

    def _on_update_finished(self, ok: bool, message: str, new_ver: str) -> None:
        self.btn_update_ytdlp.setEnabled(True)
        self.btn_update_ytdlp.setText("Atualizar yt-dlp")
        if new_ver:
            self._on_version_ready(new_ver)
        if ok:
            QMessageBox.information(self, "Atualização do yt-dlp", message)
        else:
            QMessageBox.warning(self, "Atualização do yt-dlp", message)

    # ------------------------------------------------------------------
    # URL Input & Automatic Preview Inspection
    # ------------------------------------------------------------------
    def _on_paste_clicked(self) -> None:
        clip = QApplication.clipboard().text().strip()
        if clip:
            self.url_input.setText(clip)
            self._url_debounce.stop()
            self._trigger_inspect_from_input()

    def _on_url_return_pressed(self) -> None:
        url = self.url_input.text().strip()
        if not looks_like_url(url):
            return
        self._url_debounce.stop()
        if self.current_info and self.current_info.url == url:
            if self.btn_download.isEnabled():
                self._on_download_clicked()
        else:
            self._trigger_inspect_from_input()

    def _on_url_text_changed(self, text: str) -> None:
        url = text.strip()
        is_valid = looks_like_url(url)
        is_downloading = bool(self.download_worker and self.download_worker.isRunning())
        self.btn_download.setEnabled(is_valid and not is_downloading)

        if not is_valid:
            self._url_debounce.stop()
            if not url:
                self._cancel_active_inspect()
                self._reset_preview_card()
            return

        if url != self.last_inspected_url:
            self._url_debounce.start()

    def _force_reinspect(self) -> None:
        self.last_inspected_url = ""
        self._trigger_inspect_from_input()

    def _cancel_active_inspect(self) -> None:
        if self.inspect_worker and self.inspect_worker.isRunning():
            self.inspect_worker.cancel()

    def _reset_preview_card(self) -> None:
        self.current_info = None
        self.last_inspected_url = ""
        self.lbl_thumb.setPixmap(make_placeholder_thumbnail("idle"))
        self.lbl_video_title.setText("Nenhum vídeo carregado")
        self.lbl_video_title.setToolTip("")
        self.lbl_video_channel.setText("Cole uma URL para inspecionar ou baixar diretamente.")
        self.lbl_video_specs.setVisible(False)
        self.btn_retry_inspect.setVisible(False)
        self._refresh_resolution_labels([])
        self._populate_default_subtitle_choices()
        self._populate_advanced_streams([])

    def _trigger_inspect_from_input(self) -> None:
        url = self.url_input.text().strip()
        if not looks_like_url(url):
            return
        if url == self.last_inspected_url and self.current_info is not None:
            return

        self._cancel_active_inspect()
        self.last_inspected_url = url
        self.current_info = None
        self._reset_advanced_selection()
        self._populate_advanced_streams([])

        self.inspect_seq += 1
        req_id = self.inspect_seq

        self.lbl_thumb.setPixmap(make_placeholder_thumbnail("loading"))
        self.lbl_video_title.setText("Obtendo metadados...")
        self.lbl_video_channel.setText("Consultando informações com yt-dlp")
        self.lbl_video_specs.setVisible(False)
        self.btn_retry_inspect.setVisible(False)

        self._persist_ui_settings()
        self.inspect_worker = InspectWorker(req_id, url, self.settings)
        self.inspect_worker.inspected.connect(self._on_inspect_succeeded)
        self.inspect_worker.failed.connect(self._on_inspect_failed)
        self.inspect_worker.start()

    def _on_inspect_succeeded(self, req_id: int, info_obj: object) -> None:
        if req_id != self.inspect_seq or not isinstance(info_obj, VideoInfo):
            return

        self.current_info = info_obj
        pix = decode_rounded_thumbnail(info_obj.thumbnail_bytes)
        self.lbl_thumb.setPixmap(pix if pix else make_placeholder_thumbnail("idle"))

        self.lbl_video_title.setText(info_obj.title)
        self.lbl_video_title.setToolTip(info_obj.title)

        meta_parts = [p for p in (info_obj.channel, info_obj.extractor) if p]
        self.lbl_video_channel.setText("  ·  ".join(meta_parts) if meta_parts else info_obj.url)

        spec_parts: list[str] = [info_obj.duration_str]
        if info_obj.available_heights:
            top_h = info_obj.available_heights[0]
            spec_parts.append(f"Máx. {top_h}p")
        self.lbl_video_specs.setText("  ·  ".join(spec_parts))
        self.lbl_video_specs.setVisible(True)

        self.btn_retry_inspect.setVisible(False)

        self._refresh_resolution_labels(info_obj.available_heights)
        self._populate_video_subtitles(info_obj.subtitles)
        self._populate_advanced_streams(info_obj.streams)

    def _on_inspect_failed(self, req_id: int, err_msg: str) -> None:
        if req_id != self.inspect_seq:
            return
        self.current_info = None
        self.lbl_thumb.setPixmap(make_placeholder_thumbnail("error"))
        self.lbl_video_title.setText("Falha ao carregar pré-visualização")
        self.lbl_video_channel.setText(err_msg)
        self.lbl_video_specs.setVisible(False)
        self.btn_retry_inspect.setVisible(True)

    # ------------------------------------------------------------------
    # Dynamic Option Updates
    # ------------------------------------------------------------------
    def _refresh_resolution_labels(self, heights: list[int]) -> None:
        max_h = heights[0] if heights else 0
        for i, (code, base_label) in enumerate(RESOLUTION_CHOICES):
            if not heights:
                self.combo_resolution.setItemText(i, base_label)
            elif code == "best":
                self.combo_resolution.setItemText(i, f"{base_label} ({max_h}p)")
            else:
                h_val = int(code)
                if h_val > max_h:
                    self.combo_resolution.setItemText(i, f"{base_label} — máx. {max_h}p")
                else:
                    self.combo_resolution.setItemText(i, base_label)

    def _populate_default_subtitle_choices(self) -> None:
        saved_lang = self.settings.subtitles_lang or "pt"
        self.combo_sub_lang.blockSignals(True)
        self.combo_sub_lang.clear()
        defaults = [
            ("pt", "Português [pt]", None),
            ("en", "Inglês [en]", None),
            ("es", "Espanhol [es]", None),
        ]
        selected_idx = 0
        for idx, (code, label, is_auto) in enumerate(defaults):
            self.combo_sub_lang.addItem(label, (code, is_auto))
            if saved_lang.lower().startswith(code):
                selected_idx = idx
        self.combo_sub_lang.setCurrentIndex(selected_idx)
        self.combo_sub_lang.setEnabled(True)
        self.combo_sub_lang.blockSignals(False)

    def _populate_video_subtitles(self, tracks: list[SubtitleTrack]) -> None:
        saved_lang = (self.settings.subtitles_lang or "pt").lower()
        self.combo_sub_lang.blockSignals(True)
        self.combo_sub_lang.clear()

        if not tracks:
            self.combo_sub_lang.addItem("Sem legendas disponíveis", ("", None))
            self.combo_sub_lang.setEnabled(False)
            self.combo_sub_lang.blockSignals(False)
            return

        self.combo_sub_lang.setEnabled(True)
        best_idx = 0
        found_exact = False
        for idx, t in enumerate(tracks):
            self.combo_sub_lang.addItem(t.label, (t.lang_code, t.is_auto))
            low_code = t.lang_code.lower()
            if not found_exact and (
                low_code == saved_lang or low_code.startswith(saved_lang.split("-")[0])
            ):
                best_idx = idx
                if not t.is_auto:
                    found_exact = True

        self.combo_sub_lang.setCurrentIndex(best_idx)
        self.combo_sub_lang.blockSignals(False)

    def _populate_advanced_streams(self, streams: list[StreamOption]) -> None:
        self.combo_adv_video.blockSignals(True)
        self.combo_adv_audio.blockSignals(True)

        self.combo_adv_video.clear()
        self.combo_adv_video.addItem("Vídeo: Automático", ("", False))

        self.combo_adv_audio.clear()
        self.combo_adv_audio.addItem("Áudio: Automático", "")
        self.combo_adv_audio.addItem("Áudio: Sem áudio", "none")

        self.table_streams.setRowCount(0)

        for s in streams:
            if s.has_video:
                tag = f"[{s.format_id}] {s.resolution} · {s.ext} · {s.vcodec}"
                if s.has_audio:
                    tag += f"+{s.acodec}"
                if s.display_size != "—":
                    tag += f" ({s.display_size})"
                self.combo_adv_video.addItem(tag, (s.format_id, s.has_audio))
            if s.has_audio and not s.has_video:
                tag = f"[{s.format_id}] {s.ext} · {s.acodec} · {s.display_bitrate}"
                if s.display_size != "—":
                    tag += f" ({s.display_size})"
                self.combo_adv_audio.addItem(tag, s.format_id)

            row = self.table_streams.rowCount()
            self.table_streams.insertRow(row)
            codec_summary = (
                f"{s.vcodec} + {s.acodec}"
                if (s.has_video and s.has_audio)
                else (s.vcodec if s.has_video else s.acodec)
            )
            cells = [
                s.format_id,
                s.kind_label,
                s.resolution,
                s.ext,
                codec_summary,
                s.display_bitrate,
                s.display_size,
            ]
            for col, val in enumerate(cells):
                item = QTableWidgetItem(val)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, (s.format_id, s.kind, s.has_audio))
                if col in (0, 3, 5, 6):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table_streams.setItem(row, col, item)

        self.combo_adv_video.blockSignals(False)
        self.combo_adv_audio.blockSignals(False)
        self._update_advanced_badge()

    def _on_stream_table_row_clicked(self, row: int, _col: int) -> None:
        item = self.table_streams.item(row, 0)
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(data, tuple):
            return
        fid, kind, _has_audio = data
        if kind in ("video", "combined"):
            for i in range(self.combo_adv_video.count()):
                vdata = self.combo_adv_video.itemData(i)
                if isinstance(vdata, tuple) and vdata[0] == fid:
                    self.combo_adv_video.setCurrentIndex(i)
                    break
        elif kind == "audio":
            idx = self.combo_adv_audio.findData(fid)
            if idx >= 0:
                self.combo_adv_audio.setCurrentIndex(idx)

    def _reset_advanced_selection(self) -> None:
        self.combo_adv_video.setCurrentIndex(0)
        self.combo_adv_audio.setCurrentIndex(0)
        self.table_streams.clearSelection()
        self._update_advanced_badge()

    def _update_advanced_badge(self) -> None:
        vdata = self.combo_adv_video.currentData()
        vid = vdata[0] if isinstance(vdata, tuple) else ""
        aid = str(self.combo_adv_audio.currentData() or "")
        if vid or aid:
            self.btn_toggle_advanced.setText("Streams (Manual)")
        elif self.advanced_frame.isVisible():
            self.btn_toggle_advanced.setText("Ocultar streams")
        else:
            self.btn_toggle_advanced.setText("Streams")

    # ------------------------------------------------------------------
    # Option Event Handlers
    # ------------------------------------------------------------------
    def _on_media_mode_changed(self) -> None:
        self._sync_mode_visibility()
        self._persist_ui_settings()

    def _on_subtitles_toggled(self) -> None:
        self._sync_mode_visibility()
        self._persist_ui_settings()

    def _on_toggle_advanced(self) -> None:
        new_vis = not self.advanced_frame.isVisible()
        self.advanced_frame.setVisible(new_vis)
        self._update_advanced_badge()
        self._adjust_window_height()

    def _on_cookies_activated(self, _index: int) -> None:
        choice = str(self.combo_cookies.currentData() or "none")
        if choice == "file":
            start_dir = (
                str(Path(self.settings.cookies_file).parent)
                if self.settings.cookies_file and Path(self.settings.cookies_file).exists()
                else self.settings.last_save_dir
            )
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Selecionar arquivo cookies.txt (Netscape)",
                start_dir,
                "Arquivos de Cookies (*.txt);;Todos os arquivos (*.*)",
            )
            if file_path:
                self.settings.cookies_file = file_path
            elif not self.settings.cookies_file:
                self.combo_cookies.setCurrentIndex(0)
        self._refresh_cookies_tooltip()
        self._persist_ui_settings()

        if looks_like_url(self.url_input.text().strip()):
            self._force_reinspect()

    def _refresh_cookies_tooltip(self) -> None:
        choice = str(self.combo_cookies.currentData() or "none")
        if choice == "file" and self.settings.cookies_file:
            self.combo_cookies.setToolTip(f"Arquivo: {self.settings.cookies_file}")
        else:
            self.combo_cookies.setToolTip(
                "Autenticação opcional via cookies para vídeos privados ou restritos"
            )

    # ------------------------------------------------------------------
    # Download Flow ("Salvar como..." + Live Progress)
    # ------------------------------------------------------------------
    def _determine_target_extension_and_filter(self) -> tuple[str, str]:
        vdata = self.combo_adv_video.currentData()
        vid = vdata[0] if isinstance(vdata, tuple) else ""
        aid = str(self.combo_adv_audio.currentData() or "")

        if not vid and aid and aid != "none":
            ext = str(self.combo_audio_fmt.currentData() or "m4a")
            return ext, "Áudio M4A (*.m4a);;Áudio MP3 (*.mp3)"

        if self.btn_mode_audio.isChecked() and not vid:
            ext = str(self.combo_audio_fmt.currentData() or "mp3")
            if ext == "mp3":
                return "mp3", "Áudio MP3 (*.mp3);;Áudio M4A (*.m4a)"
            return "m4a", "Áudio M4A (*.m4a);;Áudio MP3 (*.mp3)"

        ext = str(self.combo_container.currentData() or "mp4")
        if ext == "mkv":
            return "mkv", "Vídeo MKV (*.mkv);;Vídeo MP4 (*.mp4)"
        return "mp4", "Vídeo MP4 (*.mp4);;Vídeo MKV (*.mkv)"

    def _on_download_clicked(self) -> None:
        url = self.url_input.text().strip()
        if not looks_like_url(url):
            QMessageBox.warning(self, "URL inválida", "Informe uma URL válida antes de continuar.")
            return

        ext, file_filter = self._determine_target_extension_and_filter()
        base_title = (
            sanitize_filename(self.current_info.title)
            if self.current_info and self.current_info.title
            else "video"
        )
        default_dir = Path(self.settings.last_save_dir)
        if not default_dir.exists():
            default_dir = Path.home()
        suggested_path = str(default_dir / f"{base_title}.{ext}")

        chosen_path, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar como",
            suggested_path,
            file_filter,
        )
        if not chosen_path:
            return

        self.settings.last_save_dir = str(Path(chosen_path).parent)
        self._persist_ui_settings()

        vdata = self.combo_adv_video.currentData()
        adv_vid = vdata[0] if isinstance(vdata, tuple) else ""
        adv_vid_has_audio = bool(vdata[1]) if isinstance(vdata, tuple) else False
        adv_aid = str(self.combo_adv_audio.currentData() or "")

        subs_enabled = self.chk_subtitles.isChecked()
        sub_lang = ""
        sub_is_auto: bool | None = None
        if subs_enabled:
            sdata = self.combo_sub_lang.currentData()
            if isinstance(sdata, tuple):
                sub_lang, sub_is_auto = str(sdata[0] or ""), sdata[1]
            if not sub_lang:
                subs_enabled = False

        cached_json = ""
        cookies_key = f"{self.settings.cookies_source}:{self.settings.cookies_file}"
        if (
            self.current_info
            and self.current_info.url == url
            and self.current_info.raw_info_json
            and self.current_info.cookies_key == cookies_key
            and (time.time() - self.current_info.fetched_at) < 1500
        ):
            cached_json = self.current_info.raw_info_json

        req = DownloadRequest(
            url=url,
            target_file=chosen_path,
            media_mode="audio" if self.btn_mode_audio.isChecked() else "video",
            video_resolution=str(self.combo_resolution.currentData() or "best"),
            video_container=str(self.combo_container.currentData() or "mp4"),
            audio_format=str(self.combo_audio_fmt.currentData() or "mp3"),
            adv_video_id=adv_vid,
            adv_audio_id=adv_aid,
            adv_video_has_audio=adv_vid_has_audio,
            subtitles_enabled=subs_enabled,
            subtitles_mode=str(self.combo_sub_mode.currentData() or "embed"),
            subtitles_lang=sub_lang,
            subtitles_is_auto=sub_is_auto,
            cached_info_json=cached_json,
        )

        self._start_download(req)

    def _start_download(self, req: DownloadRequest) -> None:
        self.last_completed_file = ""
        self.btn_download.setEnabled(False)
        self.btn_download.setText("Baixando...")
        self.btn_cancel.setVisible(True)
        self.btn_cancel.setEnabled(True)

        self.progress_card.setVisible(True)
        self.progress_bar.setStyleSheet("")
        self.progress_bar.setRange(0, 0)
        self.lbl_prog_stage.setText("Iniciando yt-dlp...")
        self.lbl_prog_pct.setText("")
        self.lbl_prog_metrics.setText("")
        self.btn_open_file.setVisible(False)
        self.btn_open_folder.setVisible(False)
        self._adjust_window_height()

        self.download_worker = DownloadWorker(req, self.settings)
        self.download_worker.progress_updated.connect(self._on_download_progress)
        self.download_worker.completed.connect(self._on_download_completed)
        self.download_worker.cancelled.connect(self._on_download_cancelled)
        self.download_worker.failed.connect(self._on_download_failed)
        self.download_worker.start()

    def _on_cancel_clicked(self) -> None:
        if self.download_worker and self.download_worker.isRunning():
            self.btn_cancel.setEnabled(False)
            self.lbl_prog_stage.setText("Cancelando...")
            self.download_worker.cancel()

    def _restore_post_download_buttons(self) -> None:
        self.btn_cancel.setVisible(False)
        self.btn_download.setText("Baixar")
        self.btn_download.setEnabled(looks_like_url(self.url_input.text().strip()))

    def _on_download_progress(
        self, pct: float, stage: str, speed: str, size_txt: str, eta: str
    ) -> None:
        self.lbl_prog_stage.setText(stage)
        if pct < 0:
            if self.progress_bar.maximum() != 0:
                self.progress_bar.setRange(0, 0)
            self.lbl_prog_pct.setText("")
        else:
            if self.progress_bar.maximum() != 1000:
                self.progress_bar.setRange(0, 1000)
            self.progress_bar.setValue(int(round(pct * 10)))
            self.lbl_prog_pct.setText(f"{pct:.1f}%")

        parts: list[str] = []
        if size_txt and size_txt != "—":
            parts.append(size_txt)
        if speed and speed != "—":
            parts.append(speed)
        if eta and eta != "—":
            parts.append(f"ETA {eta}")
        self.lbl_prog_metrics.setText("  ·  ".join(parts))

    def _on_download_completed(self, final_filepath: str) -> None:
        self._restore_post_download_buttons()
        self.last_completed_file = final_filepath
        self.progress_bar.setRange(0, 1000)
        self.progress_bar.setValue(1000)
        self.progress_bar.setStyleSheet(
            "QProgressBar::chunk { background-color: #22C55E; border-radius: 2px; }"
        )
        self.lbl_prog_stage.setText("Concluído")
        self.lbl_prog_pct.setText("100%")
        fname = Path(final_filepath).name if final_filepath else ""
        self.lbl_prog_metrics.setText(fname)
        self.lbl_prog_metrics.setToolTip(final_filepath)

        exists = bool(final_filepath and Path(final_filepath).exists())
        self.btn_open_file.setVisible(exists)
        self.btn_open_folder.setVisible(bool(final_filepath))
        self._adjust_window_height()

    def _on_download_cancelled(self) -> None:
        self._restore_post_download_buttons()
        self.progress_bar.setRange(0, 1000)
        self.progress_bar.setValue(0)
        self.lbl_prog_stage.setText("Cancelado")
        self.lbl_prog_pct.setText("")
        self.lbl_prog_metrics.setText("Arquivos temporários removidos")

    def _on_download_failed(self, err_msg: str) -> None:
        self._restore_post_download_buttons()
        self.progress_bar.setRange(0, 1000)
        self.progress_bar.setValue(1000)
        self.progress_bar.setStyleSheet(
            "QProgressBar::chunk { background-color: #EF4444; border-radius: 2px; }"
        )
        self.lbl_prog_stage.setText("Falha no download")
        self.lbl_prog_pct.setText("")
        self.lbl_prog_metrics.setText(err_msg.splitlines()[0] if err_msg else "Erro")
        QMessageBox.critical(self, "Falha no download", err_msg)

    def _on_open_file_clicked(self) -> None:
        if self.last_completed_file and Path(self.last_completed_file).exists():
            os.startfile(self.last_completed_file)

    def _on_open_folder_clicked(self) -> None:
        if not self.last_completed_file:
            return
        p = Path(self.last_completed_file)
        if p.exists():
            norm = os.path.normpath(str(p))
            subprocess.Popen(f'explorer.exe /select,"{norm}"')
        elif p.parent.exists():
            os.startfile(str(p.parent))

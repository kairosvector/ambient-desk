"""PySide6 modern dark-mode UI and Windows System Tray integration for AmbientDesk."""
from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QIcon,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSlider,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from audio_engine import AudioEngine
from config import (
    AppConfig,
    FREQUENCY_LABELS,
    PRESETS,
    save_config,
)


def create_app_icon() -> QIcon:
    """Programmatically paint a crisp dark/amber soundwave icon for window and System Tray."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Dark rounded circle backdrop
    p.setPen(QPen(QColor("#E5A962"), 2.5))
    p.setBrush(QColor("#16181F"))
    p.drawEllipse(QRectF(4, 4, 56, 56))

    # Minimalist golden soundwave bars
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#E5A962"))
    bars = [(18, 25, 5, 14), (26, 17, 5, 30), (34, 21, 5, 22), (42, 27, 5, 10)]
    for x, y, w, h in bars:
        p.drawRoundedRect(QRectF(x, y, w, h), 2.5, 2.5)

    p.end()
    return QIcon(pm)


class ToggleSwitch(QCheckBox):
    """Sleek pill-shaped toggle switch."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hitButton(self, pos: QPoint) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        checked = self.isChecked()
        bg = QColor("#E5A962") if checked else QColor("#2D3240")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 12, 12)

        knob_x = self.width() - 21 if checked else 3
        p.setBrush(QColor("#13151A") if checked else QColor("#E8E6E1"))
        p.drawEllipse(QRectF(knob_x, 3, 18, 18))
        p.end()


class TrackCard(QFrame):
    """Reusable dark glass card for an ambient sound track."""

    toggled_changed = Signal(str, bool)
    volume_changed = Signal(str, int)
    frequency_changed = Signal(str)

    def __init__(
        self,
        track_key: str,
        icon_char: str,
        title: str,
        subtitle: str,
        show_frequency: bool = False,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.track_key = track_key
        self.setObjectName("TrackCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        # Header row
        top = QHBoxLayout()
        top.setSpacing(10)

        icon_lbl = QLabel(icon_char)
        icon_lbl.setObjectName("TrackIcon")
        icon_lbl.setFixedSize(30, 30)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("TrackTitle")
        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setObjectName("TrackSub")
        text_col.addWidget(title_lbl)
        text_col.addWidget(self.sub_lbl)

        self.toggle = ToggleSwitch()
        self.toggle.toggled.connect(lambda checked: self.toggled_changed.emit(self.track_key, checked))

        top.addWidget(icon_lbl)
        top.addLayout(text_col, 1)
        top.addWidget(self.toggle)
        layout.addLayout(top)

        # Slider row
        slider_row = QHBoxLayout()
        slider_row.setSpacing(10)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setObjectName("VolumeSlider")
        self.vol_lbl = QLabel("60%")
        self.vol_lbl.setObjectName("VolLabel")
        self.vol_lbl.setFixedWidth(36)
        self.vol_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.slider.valueChanged.connect(self._on_slider)
        slider_row.addWidget(self.slider, 1)
        slider_row.addWidget(self.vol_lbl)
        layout.addLayout(slider_row)

        # Optional keyboard frequency selector
        self.freq_buttons: Dict[str, QPushButton] = {}
        if show_frequency:
            freq_row = QHBoxLayout()
            freq_row.setSpacing(6)
            flbl = QLabel("觸發頻率")
            flbl.setObjectName("TrackSub")
            freq_row.addWidget(flbl)
            freq_row.addStretch(1)

            self.freq_group = QButtonGroup(self)
            self.freq_group.setExclusive(True)
            for key in ("low", "medium", "high"):
                btn = QPushButton(FREQUENCY_LABELS[key])
                btn.setCheckable(True)
                btn.setObjectName("FreqChip")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setFixedHeight(24)
                btn.setMinimumWidth(42)
                btn.clicked.connect(lambda _=False, k=key: self.frequency_changed.emit(k))
                self.freq_group.addButton(btn)
                self.freq_buttons[key] = btn
                freq_row.addWidget(btn)
            layout.addLayout(freq_row)

    def _on_slider(self, value: int) -> None:
        self.vol_lbl.setText(f"{value}%")
        self.volume_changed.emit(self.track_key, value)

    def set_state(self, enabled: bool, volume: int, frequency: Optional[str] = None) -> None:
        self.toggle.blockSignals(True)
        self.toggle.setChecked(enabled)
        self.toggle.blockSignals(False)

        self.slider.blockSignals(True)
        self.slider.setValue(volume)
        self.vol_lbl.setText(f"{volume}%")
        self.slider.blockSignals(False)

        if frequency and frequency in self.freq_buttons:
            self.freq_buttons[frequency].setChecked(True)


class AmbientDeskWindow(QWidget):
    """Main frameless rounded dark window + System Tray controller."""

    _keyboard_pulsed = Signal(str)

    def __init__(self, config: AppConfig, engine: AudioEngine):
        super().__init__()
        self.config = config
        self.engine = engine
        self._drag_pos: Optional[QPoint] = None
        self._quitting = False
        self._tray_notified = False
        self._icon = create_app_icon()

        self.setWindowTitle("AmbientDesk")
        self.setWindowIcon(self._icon)
        self.setFixedSize(384, 540)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Window
            | Qt.WindowType.WindowMinimizeButtonHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._keyboard_pulsed.connect(self._on_keyboard_pulse)
        self.engine.on_keyboard_trigger = lambda name: self._keyboard_pulsed.emit(name)

        self._build_ui()
        self._apply_styles()
        self._setup_tray()
        self.sync_ui_from_config()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        container = QFrame()
        container.setObjectName("MainContainer")
        outer.addWidget(container)

        root = QVBoxLayout(container)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # ---- Top Bar ----
        header = QHBoxLayout()
        header.setSpacing(8)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(1)
        title = QLabel("AmbientDesk")
        title.setObjectName("AppTitle")
        sub = QLabel("Lo-Fi 環境音混音器")
        sub.setObjectName("AppSubtitle")
        brand_col.addWidget(title)
        brand_col.addWidget(sub)

        self.master_btn = QPushButton("播放中")
        self.master_btn.setCheckable(True)
        self.master_btn.setObjectName("MasterBtn")
        self.master_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.master_btn.setFixedHeight(30)
        self.master_btn.clicked.connect(self._on_master_clicked)

        min_btn = QPushButton("—")
        min_btn.setObjectName("WinBtn")
        min_btn.setToolTip("縮小至系統匣")
        min_btn.setFixedSize(26, 26)
        min_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        min_btn.clicked.connect(self.hide_to_tray)

        close_btn = QPushButton("×")
        close_btn.setObjectName("WinBtn")
        close_btn.setToolTip("隱藏至系統匣（背景常駐）")
        close_btn.setFixedSize(26, 26)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.hide_to_tray)

        header.addLayout(brand_col, 1)
        header.addWidget(self.master_btn)
        header.addWidget(min_btn)
        header.addWidget(close_btn)
        root.addLayout(header)

        # ---- Track Cards ----
        self.cards: Dict[str, TrackCard] = {}
        self.cards["cafe"] = TrackCard("cafe", "☕", "咖啡廳環境音", "溫暖低頻底噪 · 無縫循環")
        self.cards["rain"] = TrackCard("rain", "🌧", "下雨聲", "窗外細雨白噪 · 無縫循環")
        self.cards["keyboard"] = TrackCard(
            "keyboard", "⌨", "鍵盤敲打聲", "隨機機械鍵盤聲 · 背景排程", show_frequency=True
        )

        for card in self.cards.values():
            card.toggled_changed.connect(self._on_track_toggled)
            card.volume_changed.connect(self._on_track_volume)
            root.addWidget(card)
        self.cards["keyboard"].frequency_changed.connect(self._on_freq_changed)

        # ---- Presets Footer ----
        preset_lbl = QLabel("情境預設")
        preset_lbl.setObjectName("SectionLabel")
        root.addWidget(preset_lbl)

        grid = QGridLayout()
        grid.setSpacing(8)
        preset_order = ["late_night", "afternoon_cafe", "focus_mix", "mute_all"]
        for idx, key in enumerate(preset_order):
            meta = PRESETS[key]
            btn = QPushButton(f"{meta['label']}\n{meta['subtitle']}")
            btn.setObjectName("PresetMuteBtn" if key == "mute_all" else "PresetBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(46)
            btn.clicked.connect(lambda _=False, k=key: self.apply_preset(k))
            grid.addWidget(btn, idx // 2, idx % 2)
        root.addLayout(grid)

    def _apply_styles(self) -> None:
        self.setStyleSheet("""
            #MainContainer {
                background-color: #13151A;
                border: 1px solid #262A36;
                border-radius: 18px;
            }
            QLabel {
                color: #F2EFEA;
                font-family: "Microsoft JhengHei UI", "Segoe UI", sans-serif;
            }
            #AppTitle {
                font-size: 17px;
                font-weight: 700;
                letter-spacing: 0.5px;
            }
            #AppSubtitle {
                font-size: 11px;
                color: #8A90A0;
            }
            #SectionLabel {
                font-size: 11px;
                font-weight: 600;
                color: #8A90A0;
                margin-top: 2px;
            }
            #TrackCard {
                background-color: #1B1E26;
                border: 1px solid #262B38;
                border-radius: 14px;
            }
            #TrackIcon {
                background-color: #242834;
                border-radius: 8px;
                font-size: 15px;
            }
            #TrackTitle {
                font-size: 13px;
                font-weight: 600;
                color: #F5F2EC;
            }
            #TrackSub {
                font-size: 11px;
                color: #848B9B;
            }
            #VolLabel {
                font-size: 11px;
                color: #C7B9A5;
                font-family: "Consolas", "Segoe UI", monospace;
            }
            QSlider::groove:horizontal {
                height: 5px;
                background: #2A2F3D;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #E5A962;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #F5F2EC;
                width: 14px;
                height: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }
            #FreqChip {
                background-color: #242834;
                color: #9AA1B2;
                border: 1px solid #2F3444;
                border-radius: 8px;
                font-size: 11px;
                padding: 0 8px;
            }
            #FreqChip:checked {
                background-color: #362C21;
                color: #E5A962;
                border: 1px solid #E5A962;
                font-weight: 600;
            }
            #MasterBtn {
                background-color: #26221C;
                color: #E5A962;
                border: 1px solid #59452C;
                border-radius: 15px;
                font-size: 12px;
                font-weight: 600;
                padding: 0 12px;
            }
            #MasterBtn:checked {
                background-color: #242834;
                color: #8E95A5;
                border: 1px solid #353B4B;
            }
            #WinBtn {
                background-color: transparent;
                color: #8A90A0;
                border: none;
                border-radius: 13px;
                font-size: 14px;
                font-weight: 600;
            }
            #WinBtn:hover {
                background-color: #252A36;
                color: #F5F2EC;
            }
            #PresetBtn, #PresetMuteBtn {
                background-color: #1B1E26;
                color: #E8E4DC;
                border: 1px solid #2A2F3D;
                border-radius: 11px;
                font-size: 11px;
                padding: 4px 6px;
            }
            #PresetBtn:hover {
                background-color: #252A36;
                border: 1px solid #E5A962;
            }
            #PresetMuteBtn:hover {
                background-color: #2A2024;
                border: 1px solid #C96A6A;
            }
        """)

    # ---- System Tray ----
    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(self._icon, self)
        self.tray.setToolTip("AmbientDesk — 背景環境音常駐中")

        menu = QMenu()
        menu.setStyleSheet("""
            QMenu {
                background-color: #181B22;
                color: #F2EFEA;
                border: 1px solid #2B3040;
                padding: 6px;
            }
            QMenu::item {
                padding: 6px 18px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background-color: #2A2F3D;
                color: #E5A962;
            }
        """)

        act_show = QAction("顯示主視窗", self)
        act_show.triggered.connect(self.show_from_tray)
        menu.addAction(act_show)
        menu.addSeparator()

        self.act_cafe = QAction("咖啡廳環境音", self, checkable=True)
        self.act_cafe.triggered.connect(lambda c: self._on_track_toggled("cafe", c))
        menu.addAction(self.act_cafe)

        self.act_rain = QAction("下雨聲", self, checkable=True)
        self.act_rain.triggered.connect(lambda c: self._on_track_toggled("rain", c))
        menu.addAction(self.act_rain)

        self.act_kb = QAction("鍵盤敲打聲", self, checkable=True)
        self.act_kb.triggered.connect(lambda c: self._on_track_toggled("keyboard", c))
        menu.addAction(self.act_kb)

        menu.addSeparator()
        self.act_mute = QAction("全部靜音", self, checkable=True)
        self.act_mute.triggered.connect(self._on_master_clicked)
        menu.addAction(self.act_mute)

        menu.addSeparator()
        act_quit = QAction("完全結束 AmbientDesk", self)
        act_quit.triggered.connect(self.quit_app)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible():
                self.hide_to_tray()
            else:
                self.show_from_tray()

    def hide_to_tray(self) -> None:
        self.hide()
        if not self._tray_notified and self.tray.isSystemTrayAvailable():
            self._tray_notified = True
            self.tray.showMessage(
                "AmbientDesk 仍在背景播放",
                "已縮至右下角系統匣，點擊圖示可隨時喚回視窗，右鍵可完全結束。",
                self._icon,
                2500,
            )

    def show_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event) -> None:
        if self._quitting:
            event.accept()
        else:
            event.ignore()
            self.hide_to_tray()

    def quit_app(self) -> None:
        self._quitting = True
        save_config(self.config)
        self.engine.shutdown()
        self.tray.hide()
        QApplication.quit()

    # ---- State Sync & Handlers ----
    def sync_ui_from_config(self) -> None:
        self.cards["cafe"].set_state(self.config.cafe.enabled, self.config.cafe.volume)
        self.cards["rain"].set_state(self.config.rain.enabled, self.config.rain.volume)
        self.cards["keyboard"].set_state(
            self.config.keyboard.enabled,
            self.config.keyboard.volume,
            self.config.keyboard_frequency,
        )

        muted = self.config.master_muted
        self.master_btn.blockSignals(True)
        self.master_btn.setChecked(muted)
        self.master_btn.setText("已靜音" if muted else "播放中")
        self.master_btn.blockSignals(False)

        self.act_cafe.setChecked(self.config.cafe.enabled)
        self.act_rain.setChecked(self.config.rain.enabled)
        self.act_kb.setChecked(self.config.keyboard.enabled)
        self.act_mute.setChecked(muted)

    def _on_track_toggled(self, name: str, enabled: bool) -> None:
        if enabled and self.config.master_muted:
            self.config.master_muted = False
            self.engine.set_master_muted(False)
        self.engine.set_track_enabled(name, enabled)
        save_config(self.config)
        self.sync_ui_from_config()

    def _on_track_volume(self, name: str, volume: int) -> None:
        self.engine.set_track_volume(name, volume)
        save_config(self.config)

    def _on_freq_changed(self, freq_key: str) -> None:
        self.engine.set_keyboard_frequency(freq_key)
        save_config(self.config)

    def _on_master_clicked(self, checked: bool) -> None:
        self.engine.set_master_muted(checked)
        save_config(self.config)
        self.sync_ui_from_config()

    def apply_preset(self, preset_key: str) -> None:
        preset = PRESETS.get(preset_key)
        if not preset:
            return
        self.config.master_muted = preset["master_muted"]
        for name in ("cafe", "rain", "keyboard"):
            track = getattr(self.config, name)
            track.enabled = preset[name]["enabled"]
            track.volume = preset[name]["volume"]
        self.config.keyboard_frequency = preset["keyboard_frequency"]
        self.engine.apply_config(self.config, immediate=False)
        save_config(self.config)
        self.sync_ui_from_config()

    def _on_keyboard_pulse(self, clip_name: str) -> None:
        self.cards["keyboard"].sub_lbl.setText(f"● 剛觸發：{clip_name}")
        QTimer.singleShot(
            1800,
            lambda: self.cards["keyboard"].sub_lbl.setText("隨機機械鍵盤聲 · 背景排程"),
        )

    # ---- Frameless Dragging ----
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 68:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None

"""Configuration persistence and built-in presets for AmbientDesk."""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Tuple

if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = APP_DIR

CONFIG_PATH = APP_DIR / "config.json"
SOUNDS_DIR = RESOURCE_DIR / "assets" / "sounds"
KEYBOARD_DIR = SOUNDS_DIR / "keyboard"

# Keyboard random trigger interval ranges in seconds: (min_sec, max_sec)
FREQUENCY_RANGES: Dict[str, Tuple[float, float]] = {
    "low": (15.0, 30.0),
    "medium": (5.0, 20.0),
    "high": (2.0, 8.0),
}

FREQUENCY_LABELS: Dict[str, str] = {
    "low": "低",
    "medium": "中",
    "high": "高",
}


@dataclass
class TrackState:
    enabled: bool = False
    volume: int = 60  # 0..100


@dataclass
class AppConfig:
    master_muted: bool = False
    cafe: TrackState = field(default_factory=lambda: TrackState(enabled=False, volume=60))
    rain: TrackState = field(default_factory=lambda: TrackState(enabled=True, volume=70))
    keyboard: TrackState = field(default_factory=lambda: TrackState(enabled=True, volume=60))
    keyboard_frequency: str = "medium"  # "low" | "medium" | "high"

    def normalized(self) -> "AppConfig":
        for track in (self.cafe, self.rain, self.keyboard):
            track.enabled = bool(track.enabled)
            track.volume = max(0, min(100, int(track.volume)))
        self.master_muted = bool(self.master_muted)
        if self.keyboard_frequency not in FREQUENCY_RANGES:
            self.keyboard_frequency = "medium"
        return self


PRESETS = {
    "late_night": {
        "label": "深夜寫扣",
        "subtitle": "雨聲 + 鍵盤",
        "master_muted": False,
        "cafe": {"enabled": False, "volume": 40},
        "rain": {"enabled": True, "volume": 75},
        "keyboard": {"enabled": True, "volume": 65},
        "keyboard_frequency": "medium",
    },
    "afternoon_cafe": {
        "label": "午後咖啡",
        "subtitle": "純咖啡廳",
        "master_muted": False,
        "cafe": {"enabled": True, "volume": 70},
        "rain": {"enabled": False, "volume": 50},
        "keyboard": {"enabled": False, "volume": 50},
        "keyboard_frequency": "low",
    },
    "focus_mix": {
        "label": "專注混合",
        "subtitle": "咖啡40 + 鍵盤60",
        "master_muted": False,
        "cafe": {"enabled": True, "volume": 40},
        "rain": {"enabled": False, "volume": 50},
        "keyboard": {"enabled": True, "volume": 60},
        "keyboard_frequency": "medium",
    },
    "mute_all": {
        "label": "全部靜音",
        "subtitle": "暫停所有音軌",
        "master_muted": True,
        "cafe": {"enabled": False, "volume": 60},
        "rain": {"enabled": False, "volume": 70},
        "keyboard": {"enabled": False, "volume": 60},
        "keyboard_frequency": "medium",
    },
}


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    if not path.exists():
        return AppConfig().normalized()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        cfg = AppConfig(
            master_muted=raw.get("master_muted", False),
            cafe=TrackState(**raw.get("cafe", {})) if isinstance(raw.get("cafe"), dict) else TrackState(),
            rain=TrackState(**raw.get("rain", {})) if isinstance(raw.get("rain"), dict) else TrackState(True, 70),
            keyboard=TrackState(**raw.get("keyboard", {})) if isinstance(raw.get("keyboard"), dict) else TrackState(True, 60),
            keyboard_frequency=raw.get("keyboard_frequency", "medium"),
        )
        return cfg.normalized()
    except Exception:
        return AppConfig().normalized()


def save_config(cfg: AppConfig, path: Path = CONFIG_PATH) -> None:
    cfg.normalized()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8")

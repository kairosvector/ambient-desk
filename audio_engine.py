"""Multi-channel audio mixer & non-blocking random one-shot scheduler using pygame.mixer."""
from __future__ import annotations

import os
import random
import threading
from pathlib import Path
from typing import Callable, Dict, List, Optional

# Silence pygame welcome banner
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from config import AppConfig, FREQUENCY_RANGES, KEYBOARD_DIR, SOUNDS_DIR
from generate_dummy_sounds import ensure_sounds

SUPPORTED_EXTS = (".wav", ".ogg", ".mp3")
FADE_MS = 700  # 0.7s smooth fade-in / fade-out


def _find_track_file(directory: Path, stem: str) -> Optional[Path]:
    for ext in SUPPORTED_EXTS:
        candidate = directory / f"{stem}{ext}"
        if candidate.exists():
            return candidate
    return None


class AudioEngine:
    """Manages looping ambient tracks and a background random keyboard-event scheduler."""

    def __init__(self, config: AppConfig, on_keyboard_trigger: Optional[Callable[[str], None]] = None):
        self.config = config
        self.on_keyboard_trigger = on_keyboard_trigger
        self._initialized = False
        self._lock = threading.RLock()

        # Channels: 0 = cafe, 1 = rain, 2 = keyboard one-shot
        self._channels: Dict[str, Optional[pygame.mixer.Channel]] = {
            "cafe": None,
            "rain": None,
            "keyboard": None,
        }
        self._loop_sounds: Dict[str, Optional[pygame.mixer.Sound]] = {
            "cafe": None,
            "rain": None,
        }
        self._keyboard_sounds: List[tuple[str, pygame.mixer.Sound]] = []

        # Background scheduler state
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._scheduler_thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """Initialize pygame.mixer, load sound assets, and start scheduler thread."""
        ensure_sounds(force=False)
        if not pygame.mixer.get_init():
            pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=1024)
            pygame.mixer.init()
        pygame.mixer.set_num_channels(8)

        self._channels["cafe"] = pygame.mixer.Channel(0)
        self._channels["rain"] = pygame.mixer.Channel(1)
        self._channels["keyboard"] = pygame.mixer.Channel(2)
        self._initialized = True

        self.reload_assets()
        self.apply_config(self.config, immediate=False)

        self._stop_event.clear()
        self._scheduler_thread = threading.Thread(
            target=self._keyboard_loop,
            name="AmbientDesk-KeyboardScheduler",
            daemon=True,
        )
        self._scheduler_thread.start()

    def reload_assets(self) -> None:
        """Load or reload .wav/.ogg/.mp3 assets from assets/sounds/."""
        with self._lock:
            for name in ("cafe", "rain"):
                path = _find_track_file(SOUNDS_DIR, name)
                self._loop_sounds[name] = pygame.mixer.Sound(str(path)) if path else None

            self._keyboard_sounds.clear()
            if KEYBOARD_DIR.exists():
                for p in sorted(KEYBOARD_DIR.iterdir()):
                    if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS:
                        try:
                            self._keyboard_sounds.append((p.name, pygame.mixer.Sound(str(p))))
                        except pygame.error:
                            continue

    @property
    def keyboard_clip_count(self) -> int:
        return len(self._keyboard_sounds)

    def apply_config(self, config: AppConfig, immediate: bool = False) -> None:
        """Synchronize all channels with the provided AppConfig."""
        with self._lock:
            self.config = config
            fade = 0 if immediate else FADE_MS
            for name in ("cafe", "rain"):
                track = getattr(config, name)
                should_play = track.enabled and not config.master_muted
                self._sync_loop_track(name, should_play, track.volume, fade_ms=fade)

            # Handle keyboard channel mute/disable
            kb_ch = self._channels.get("keyboard")
            if kb_ch is not None and (config.master_muted or not config.keyboard.enabled):
                if kb_ch.get_busy():
                    kb_ch.fadeout(300 if not immediate else 0)
            self._wake_event.set()

    def _sync_loop_track(self, name: str, should_play: bool, volume_pct: int, fade_ms: int = FADE_MS) -> None:
        if not self._initialized:
            return
        ch = self._channels.get(name)
        snd = self._loop_sounds.get(name)
        if ch is None or snd is None:
            return

        vol = max(0.0, min(1.0, volume_pct / 100.0))
        if should_play:
            if not ch.get_busy():
                ch.set_volume(vol)
                ch.play(snd, loops=-1, fade_ms=fade_ms)
            else:
                ch.set_volume(vol)
        else:
            if ch.get_busy():
                if fade_ms > 0:
                    ch.fadeout(fade_ms)
                else:
                    ch.stop()

    def set_track_enabled(self, name: str, enabled: bool) -> None:
        with self._lock:
            track = getattr(self.config, name)
            track.enabled = bool(enabled)
            if name in ("cafe", "rain"):
                should_play = track.enabled and not self.config.master_muted
                self._sync_loop_track(name, should_play, track.volume, fade_ms=FADE_MS)
            elif name == "keyboard":
                kb_ch = self._channels.get("keyboard")
                if not enabled and kb_ch and kb_ch.get_busy():
                    kb_ch.fadeout(300)
                self._wake_event.set()

    def set_track_volume(self, name: str, volume_pct: int) -> None:
        with self._lock:
            vol_int = max(0, min(100, int(volume_pct)))
            track = getattr(self.config, name)
            track.volume = vol_int
            ch = self._channels.get(name)
            if ch is not None and ch.get_busy() and not self.config.master_muted:
                ch.set_volume(vol_int / 100.0)

    def set_master_muted(self, muted: bool) -> None:
        with self._lock:
            self.config.master_muted = bool(muted)
            self.apply_config(self.config, immediate=False)

    def set_keyboard_frequency(self, freq_key: str) -> None:
        with self._lock:
            if freq_key in FREQUENCY_RANGES:
                self.config.keyboard_frequency = freq_key
                self._wake_event.set()

    def trigger_keyboard_now(self) -> Optional[str]:
        """Play one random keyboard clip immediately with slight natural volume variation."""
        with self._lock:
            if not self._initialized or not self._keyboard_sounds:
                return None
            if self.config.master_muted or not self.config.keyboard.enabled:
                return None
            ch = self._channels.get("keyboard")
            if ch is None:
                return None
            clip_name, snd = random.choice(self._keyboard_sounds)
            base_vol = max(0.0, min(1.0, self.config.keyboard.volume / 100.0))
            varied_vol = base_vol * random.uniform(0.70, 1.00)
            ch.set_volume(varied_vol)
            ch.play(snd)
            if self.on_keyboard_trigger:
                try:
                    self.on_keyboard_trigger(clip_name)
                except Exception:
                    pass
            return clip_name

    def _keyboard_loop(self) -> None:
        """Background thread that triggers keyboard bursts at random intervals."""
        rng = random.Random()
        while not self._stop_event.is_set():
            with self._lock:
                active = self.config.keyboard.enabled and not self.config.master_muted
                lo, hi = FREQUENCY_RANGES.get(self.config.keyboard_frequency, (5.0, 20.0))

            if not active:
                self._wake_event.wait(timeout=0.5)
                self._wake_event.clear()
                continue

            wait_s = rng.uniform(lo, hi)
            woke_early = self._wake_event.wait(timeout=wait_s)
            self._wake_event.clear()
            if self._stop_event.is_set():
                break
            if woke_early:
                # Re-evaluate immediately if frequency or toggle state changed
                continue
            self.trigger_keyboard_now()

    def shutdown(self) -> None:
        """Cleanly stop scheduler thread and fade out mixer."""
        self._stop_event.set()
        self._wake_event.set()
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            self._scheduler_thread.join(timeout=1.5)
        with self._lock:
            if self._initialized and pygame.mixer.get_init():
                pygame.mixer.fadeout(250)
                pygame.mixer.quit()
            self._initialized = False

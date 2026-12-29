"""Automated verification tests for AmbientDesk (config, sounds, audio engine, UI)."""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from config import AppConfig, TrackState, load_config, save_config
from generate_dummy_sounds import ensure_sounds
from audio_engine import AudioEngine


class AmbientDeskTests(unittest.TestCase):
    def test_config_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "config.json"
            cfg = AppConfig(
                master_muted=False,
                cafe=TrackState(enabled=True, volume=45),
                rain=TrackState(enabled=False, volume=80),
                keyboard=TrackState(enabled=True, volume=65),
                keyboard_frequency="high",
            )
            save_config(cfg, p)
            loaded = load_config(p)
            self.assertEqual(loaded.cafe.enabled, True)
            self.assertEqual(loaded.cafe.volume, 45)
            self.assertEqual(loaded.rain.volume, 80)
            self.assertEqual(loaded.keyboard_frequency, "high")

    def test_dummy_sounds_exist_and_valid(self):
        ensure_sounds(force=False)
        from config import KEYBOARD_DIR, SOUNDS_DIR
        self.assertTrue((SOUNDS_DIR / "cafe.wav").stat().st_size > 10000)
        self.assertTrue((SOUNDS_DIR / "rain.wav").stat().st_size > 10000)
        kb_files = list(KEYBOARD_DIR.glob("*.wav"))
        self.assertGreaterEqual(len(kb_files), 3)

    def test_audio_engine_lifecycle_and_keyboard_trigger(self):
        triggered = []
        cfg = AppConfig(
            master_muted=False,
            cafe=TrackState(enabled=True, volume=40),
            rain=TrackState(enabled=True, volume=50),
            keyboard=TrackState(enabled=True, volume=60),
            keyboard_frequency="high",
        )
        engine = AudioEngine(cfg, on_keyboard_trigger=lambda name: triggered.append(name))
        engine.start()
        try:
            self.assertGreaterEqual(engine.keyboard_clip_count, 3)
            clip = engine.trigger_keyboard_now()
            self.assertIsNotNone(clip)
            self.assertEqual(triggered, [clip])

            engine.set_track_volume("cafe", 25)
            self.assertEqual(engine.config.cafe.volume, 25)

            engine.set_master_muted(True)
            self.assertTrue(engine.config.master_muted)
            time.sleep(0.1)
        finally:
            engine.shutdown()


if __name__ == "__main__":
    unittest.main(verbosity=2)

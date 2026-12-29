"""AmbientDesk entry point.

Run normally:
    python main.py

Non-blocking smoke test (auto-exits cleanly after N ms):
    python main.py --smoke-ms 1200
"""
from __future__ import annotations

import argparse
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from audio_engine import AudioEngine
from config import load_config
from generate_dummy_sounds import ensure_sounds
from ui import AmbientDeskWindow


def main() -> int:
    parser = argparse.ArgumentParser(description="AmbientDesk — Desktop Ambient Sound Mixer")
    parser.add_argument(
        "--smoke-ms",
        type=int,
        default=0,
        help="Optional non-blocking verification mode: launch UI + audio and exit cleanly after N ms.",
    )
    args = parser.parse_args()

    # Auto-generate fallback WAV files if assets/sounds/ is missing anything
    created = ensure_sounds(force=False)
    if created:
        print(f"[AmbientDesk] Auto-generated {len(created)} missing sound file(s).")

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # Keep running in System Tray when window is hidden

    config = load_config()
    engine = AudioEngine(config)
    engine.start()

    window = AmbientDeskWindow(config, engine)
    window.show()

    if args.smoke_ms > 0:
        print(f"[AmbientDesk] Smoke mode active — will exit cleanly in {args.smoke_ms} ms.")
        QTimer.singleShot(args.smoke_ms, window.quit_app)

    exit_code = app.exec()
    engine.shutdown()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

"""Generate procedural test WAV assets using only the Python standard library.

Creates:
  - assets/sounds/cafe.wav        (warm low-passed pink noise, ~3s seamless loop)
  - assets/sounds/rain.wav        (bright textured rain noise, ~3s seamless loop)
  - assets/sounds/keyboard/type_1.wav .. type_3.wav (mechanical keystroke bursts, 1.2-1.8s)
"""
from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path
from typing import List

from config import KEYBOARD_DIR, SOUNDS_DIR

SAMPLE_RATE = 44100


def _write_wav(path: Path, samples: List[float], sample_rate: int = SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max((abs(s) for s in samples), default=1.0)
    scale = 0.82 / peak if peak > 1e-6 else 1.0
    pcm = bytearray()
    for s in samples:
        val = max(-1.0, min(1.0, s * scale))
        pcm.extend(struct.pack("<h", int(val * 32767)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))


def _make_seamless_loop(samples: List[float], crossfade_samples: int = 8820) -> List[float]:
    """Crossfade tail into head so looping produces zero click."""
    n = len(samples)
    cf = min(crossfade_samples, n // 4)
    out = samples[: n - cf]
    for i in range(cf):
        t = i / cf
        # Equal-power crossfade
        w_head = math.sin(t * math.pi * 0.5)
        w_tail = math.cos(t * math.pi * 0.5)
        out[i] = out[i] * w_head + samples[n - cf + i] * w_tail
    return out


def generate_cafe(path: Path, duration_s: float = 3.2, seed: int = 101) -> None:
    """Warm low-pass filtered pink noise simulating cozy cafe room ambience."""
    rng = random.Random(seed)
    n = int((duration_s + 0.25) * SAMPLE_RATE)
    # Paul Kellet's pink noise filter + gentle 1-pole low-pass + subtle warm murmur
    b0 = b1 = b2 = b3 = b4 = b5 = b6 = 0.0
    lp = 0.0
    alpha = 0.085  # ~650 Hz warm low-pass
    raw: List[float] = []
    for i in range(n):
        white = rng.uniform(-1.0, 1.0)
        b0 = 0.99886 * b0 + white * 0.0555179
        b1 = 0.99332 * b1 + white * 0.0750759
        b2 = 0.96900 * b2 + white * 0.1538520
        b3 = 0.86650 * b3 + white * 0.3104856
        b4 = 0.55000 * b4 + white * 0.5329522
        b5 = -0.7616 * b5 - white * 0.0168980
        pink = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362) * 0.08
        b6 = white * 0.115926
        lp += alpha * (pink - lp)
        # Very gentle slow amplitude modulation like distant cafe chatter
        t = i / SAMPLE_RATE
        swell = 0.88 + 0.12 * math.sin(2.0 * math.pi * 0.35 * t)
        raw.append(lp * swell)
    _write_wav(path, _make_seamless_loop(raw))


def generate_rain(path: Path, duration_s: float = 3.2, seed: int = 202) -> None:
    """Crisp filtered white/band-shaped noise with soft droplet shimmer."""
    rng = random.Random(seed)
    n = int((duration_s + 0.25) * SAMPLE_RATE)
    lp = 0.0
    hp_prev_in = 0.0
    hp_prev_out = 0.0
    alpha_lp = 0.42  # brighter than cafe (~3.5 kHz rolloff)
    alpha_hp = 0.92  # gently cut muddy sub-bass
    raw: List[float] = []
    for i in range(n):
        white = rng.uniform(-1.0, 1.0)
        # High-pass to remove low rumble
        hp = alpha_hp * (hp_prev_out + white - hp_prev_in)
        hp_prev_in = white
        hp_prev_out = hp
        # Soft low-pass for smooth rainfall texture
        lp += alpha_lp * (hp - lp)
        # Occasional tiny raindrop tick
        drop = rng.uniform(-0.35, 0.35) if rng.random() < 0.0025 else 0.0
        raw.append(lp * 0.65 + drop)
    _write_wav(path, _make_seamless_loop(raw))


def generate_keyboard_clip(path: Path, duration_s: float, seed: int) -> None:
    """Short mechanical keyboard typing burst (4-7 clicks inside 1.2-1.8 seconds)."""
    rng = random.Random(seed)
    n = int(duration_s * SAMPLE_RATE)
    buf = [0.0] * n

    # Schedule 4-7 realistic keystrokes
    t_cursor = rng.uniform(0.06, 0.16)
    while t_cursor < duration_s - 0.15:
        start = int(t_cursor * SAMPLE_RATE)
        click_len = int(0.045 * SAMPLE_RATE)
        pitch_thock = rng.uniform(170.0, 260.0)
        pitch_click = rng.uniform(2200.0, 3600.0)
        gain = rng.uniform(0.65, 1.0)

        for k in range(click_len):
            idx = start + k
            if idx >= n:
                break
            tk = k / SAMPLE_RATE
            # Sharp tactile switch click + warm keycap bottom-out thock
            click_env = math.exp(-tk * 260.0)
            thock_env = math.exp(-tk * 85.0)
            noise_burst = rng.uniform(-1.0, 1.0) * click_env * 0.70
            metallic = math.sin(2.0 * math.pi * pitch_click * tk) * click_env * 0.25
            thock = math.sin(2.0 * math.pi * pitch_thock * tk) * thock_env * 0.45
            buf[idx] += (noise_burst + metallic + thock) * gain

        # Next keystroke 0.11s to 0.28s later (natural typing cadence)
        t_cursor += rng.uniform(0.11, 0.28)

    _write_wav(path, buf)


def _has_audio_file(directory: Path, stem: str) -> bool:
    return any((directory / f"{stem}{ext}").exists() for ext in (".wav", ".ogg", ".mp3"))


def ensure_sounds(force: bool = False) -> List[Path]:
    """Ensure all required default sounds exist; generate any missing ones."""
    created: List[Path] = []
    SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
    KEYBOARD_DIR.mkdir(parents=True, exist_ok=True)

    cafe_path = SOUNDS_DIR / "cafe.wav"
    if force or not _has_audio_file(SOUNDS_DIR, "cafe"):
        generate_cafe(cafe_path, duration_s=3.2, seed=101)
        created.append(cafe_path)

    rain_path = SOUNDS_DIR / "rain.wav"
    if force or not _has_audio_file(SOUNDS_DIR, "rain"):
        generate_rain(rain_path, duration_s=3.2, seed=202)
        created.append(rain_path)

    existing_kb = [
        p for p in KEYBOARD_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in {".wav", ".ogg", ".mp3"}
    ]
    if force or not existing_kb:
        specs = [(1.35, 301), (1.65, 302), (1.50, 303)]
        for idx, (dur, seed) in enumerate(specs, start=1):
            kb_path = KEYBOARD_DIR / f"type_{idx}.wav"
            generate_keyboard_clip(kb_path, duration_s=dur, seed=seed)
            created.append(kb_path)

    return created


if __name__ == "__main__":
    files = ensure_sounds(force=True)
    print(f"[AmbientDesk] Generated {len(files)} test sound file(s):")
    for f in files:
        print(f"  - {f.relative_to(SOUNDS_DIR.parent.parent)} ({f.stat().st_size / 1024:.1f} KB)")

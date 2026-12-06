"""Acoustic cat deterrent hiss synthesizer and low-latency audio player.

Generates four distinct high-frequency hiss/compressed-air WAV profiles using
pure NumPy spectral shaping so cats do not habituate to a single static tone.
On M5Stack LLM630 Compute Kit, plays directly via ALSA (`aplay`) through the
onboard NS4150B Class-D amplifier.
"""

from __future__ import annotations

import logging
import random
import shutil
import subprocess
import tempfile
import threading
import wave
from pathlib import Path
from typing import Callable

import numpy as np

logger = logging.getLogger(__name__)

SAMPLE_RATE = 48000
AUDIBLE_ROTATION_PROFILES = ("compressed_air", "feline_hiss", "sharp_psst", "modulated_hiss")
BUILTIN_PROFILES = (
    "compressed_air",
    "feline_hiss",
    "sharp_psst",
    "modulated_hiss",
    "quiet_high_hiss",
    "near_ultrasonic",
)


def _bandpass_fft(signal: np.ndarray, sr: int, low_hz: float, high_hz: float, roll_ratio: float = 0.25) -> np.ndarray:
    """Zero-phase FFT bandpass filter with smooth cosine roll-off."""
    n = len(signal)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    spec = np.fft.rfft(signal)

    # Smooth roll-off masks around low_hz and high_hz
    mask = np.ones_like(freqs)
    low_edge = max(0.0, low_hz * (1.0 - roll_ratio))
    high_edge = min(sr * 0.5, high_hz * (1.0 + roll_ratio))

    low_idx = (freqs >= low_edge) & (freqs < low_hz)
    mask[freqs < low_edge] = 0.0
    if np.any(low_idx):
        mask[low_idx] = 0.5 * (1.0 - np.cos(np.pi * (freqs[low_idx] - low_edge) / max(1.0, low_hz - low_edge)))

    high_idx = (freqs > high_hz) & (freqs <= high_edge)
    mask[freqs > high_edge] = 0.0
    if np.any(high_idx):
        mask[high_idx] = 0.5 * (1.0 + np.cos(np.pi * (freqs[high_idx] - high_hz) / max(1.0, high_edge - high_hz)))

    return np.fft.irfft(spec * mask, n=n)


def _write_wav(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE, peak_scale: float = 0.94) -> None:
    peak = float(np.max(np.abs(samples))) or 1.0
    norm = np.clip(samples / peak * peak_scale, -1.0, 1.0)
    pcm = (norm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def generate_hiss_wav(profile: str, output_path: Path, seed: int = 42) -> Path:
    """Synthesize a realistic, humane cat-deterrent WAV file at 48 kHz."""
    rng = np.random.default_rng(seed)
    sr = SAMPLE_RATE
    peak_scale = 0.94

    if profile == "compressed_air":
        # Ssscat-style pneumatic air canister blast: instant transient + dense 2.5–9 kHz hiss
        dur = 0.72
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        noise = rng.standard_normal(n)
        body = _bandpass_fft(noise, sr, 2400.0, 9200.0)
        air_bite = _bandpass_fft(rng.standard_normal(n), sr, 4800.0, 11000.0)
        env = np.minimum(t / 0.012, 1.0) * np.exp(-np.maximum(0.0, t - 0.18) * 4.2)
        transient = np.exp(-t * 45.0) * 0.85
        sig = (body * 0.75 + air_bite * 0.55) * env + air_bite * transient

    elif profile == "feline_hiss":
        # Organic feline defensive hiss: formant-weighted 1.8–6.8 kHz with sweeping resonance
        dur = 0.88
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        noise = rng.standard_normal(n)
        low_band = _bandpass_fft(noise, sr, 1700.0, 3800.0)
        hi_band = _bandpass_fft(rng.standard_normal(n), sr, 3800.0, 7600.0)
        attack = np.minimum(t / 0.025, 1.0)
        decay = np.exp(-np.maximum(0.0, t - 0.25) * 3.1)
        flutter = 0.88 + 0.12 * np.sin(2.0 * np.pi * 24.0 * t)
        sig = (low_band * 0.6 + hi_band * 0.8) * attack * decay * flutter

    elif profile == "sharp_psst":
        # Double-pulse crisp "PSSSST-PSSST!" burst
        dur = 0.76
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        noise = _bandpass_fft(rng.standard_normal(n), sr, 3000.0, 9800.0)
        p1 = np.where(t < 0.26, np.minimum(t / 0.01, 1.0) * np.exp(-np.maximum(0.0, t - 0.08) * 10.0), 0.0)
        t2 = t - 0.34
        p2 = np.where(t2 >= 0.0, np.minimum(t2 / 0.01, 1.0) * np.exp(-np.maximum(0.0, t2 - 0.14) * 8.5), 0.0)
        sig = noise * (p1 + p2 * 1.15)

    elif profile == "quiet_high_hiss":
        # Night-friendly 12–19 kHz airy whisper-hiss: subtle to adults, unmistakable to cats, works on normal speakers
        dur = 0.65
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        raw = rng.standard_normal(n)
        high_air = _bandpass_fft(raw, sr, 12500.0, 18800.0, roll_ratio=0.06)
        fade_in = 0.5 * (1.0 - np.cos(np.pi * np.minimum(t / 0.03, 1.0)))
        fade_out = 0.5 * (1.0 + np.cos(np.pi * np.clip((t - (dur - 0.12)) / 0.12, 0.0, 1.0)))
        sig = high_air * fade_in * fade_out
        peak_scale = 0.78

    elif profile == "near_ultrasonic":
        # Brief 0.45 s humane 20–22.8 kHz modulated hiss burst (48 kHz WAV; best with a mini piezo tweeter)
        dur = 0.45
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        # Strict 20.0–22.8 kHz band-limited noise + soft warbled harmonic (no sharp audible clicks)
        ultra_noise = _bandpass_fft(rng.standard_normal(n), sr, 20200.0, 22800.0, roll_ratio=0.025)
        phase = 2.0 * np.pi * (21200.0 * t + (600.0 / (2.0 * np.pi * 8.0)) * np.sin(2.0 * np.pi * 8.0 * t))
        soft_sweep = np.sin(phase) * 0.25
        # Smooth 30 ms raised-cosine fade in/out eliminates audible click transients
        fade_in = 0.5 * (1.0 - np.cos(np.pi * np.minimum(t / 0.03, 1.0)))
        fade_out = 0.5 * (1.0 + np.cos(np.pi * np.clip((t - (dur - 0.04)) / 0.04, 0.0, 1.0)))
        sig = (ultra_noise / (np.max(np.abs(ultra_noise)) or 1.0) * 0.8 + soft_sweep) * fade_in * fade_out
        # Re-filter gently after envelope to keep any spectral splatter strictly above 19.5 kHz
        sig = _bandpass_fft(sig, sr, 20000.0, 23200.0, roll_ratio=0.02)
        peak_scale = 0.70

    else:
        # modulated_hiss: shifting high-frequency burst for persistent cats
        dur = 0.85
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        n1 = _bandpass_fft(rng.standard_normal(n), sr, 2200.0, 6000.0)
        n2 = _bandpass_fft(rng.standard_normal(n), sr, 5000.0, 10500.0)
        blend = 0.5 + 0.5 * np.sin(2.0 * np.pi * 6.5 * t)
        env = np.minimum(t / 0.015, 1.0) * np.exp(-np.maximum(0.0, t - 0.30) * 3.5)
        sig = (n1 * (1.0 - blend) + n2 * blend) * env

    _write_wav(output_path, sig, sr=sr, peak_scale=peak_scale)
    return output_path


class HissAudioPlayer:
    """Manages synthesized & custom hiss WAVs and plays them with minimal latency."""

    def __init__(
        self,
        sounds_dir: Path,
        alsa_device: str | None = None,
        on_play: Callable[[str, float], None] | None = None,
    ) -> None:
        self.sounds_dir = Path(sounds_dir)
        self.sounds_dir.mkdir(parents=True, exist_ok=True)
        self.alsa_device = alsa_device
        self.on_play = on_play
        self._lock = threading.Lock()
        self._active_proc: subprocess.Popen | None = None
        self._backend = self._detect_backend()
        self._ensure_builtin_sounds()

    @property
    def backend_name(self) -> str:
        return self._backend or "none (web-only)"

    @property
    def custom_wav_path(self) -> Path:
        return self.sounds_dir / "custom.wav"

    def has_custom_sound(self) -> bool:
        return self.custom_wav_path.exists() and self.custom_wav_path.stat().st_size > 44

    def _detect_backend(self) -> str | None:
        for cmd in ("aplay", "paplay", "afplay", "ffplay"):
            if shutil.which(cmd):
                return cmd
        return None

    def _ensure_builtin_sounds(self) -> None:
        for idx, profile in enumerate(BUILTIN_PROFILES):
            wav_path = self.sounds_dir / f"{profile}.wav"
            needs_gen = not wav_path.exists()
            if not needs_gen:
                try:
                    with wave.open(str(wav_path), "rb") as wf:
                        if wf.getframerate() != SAMPLE_RATE:
                            needs_gen = True
                except Exception:
                    needs_gen = True
            if needs_gen:
                generate_hiss_wav(profile, wav_path, seed=101 + idx * 37)

    def resolve_profile(self, requested: str) -> tuple[str, Path]:
        if requested == "custom" and self.has_custom_sound():
            return "custom", self.custom_wav_path
        if requested == "random":
            choices = list(AUDIBLE_ROTATION_PROFILES)
            if self.has_custom_sound():
                choices.append("custom")
            chosen = random.choice(choices)
            return chosen, self.sounds_dir / f"{chosen}.wav"
        if requested in BUILTIN_PROFILES:
            return requested, self.sounds_dir / f"{requested}.wav"
        return "compressed_air", self.sounds_dir / "compressed_air.wav"

    def play(self, profile: str = "random", volume: float = 0.85) -> str:
        """Play a hiss burst non-blocking. Returns the resolved profile name."""
        chosen_name, wav_path = self.resolve_profile(profile)
        vol = max(0.0, min(1.0, float(volume)))

        if self.on_play:
            try:
                self.on_play(chosen_name, vol)
            except Exception:
                logger.exception("on_play callback failed")

        if vol <= 0.01 or not self._backend:
            return chosen_name

        threading.Thread(
            target=self._play_worker,
            args=(wav_path, vol),
            name="catguard-audio",
            daemon=True,
        ).start()
        return chosen_name

    def stop(self) -> None:
        with self._lock:
            if self._active_proc and self._active_proc.poll() is None:
                try:
                    self._active_proc.terminate()
                except Exception:
                    pass
            self._active_proc = None

    def _scale_wav(self, src: Path, volume: float) -> tuple[Path, bool]:
        """Scale PCM amplitude in Python for portable volume control."""
        if volume >= 0.98:
            return src, False
        try:
            with wave.open(str(src), "rb") as rf:
                params = rf.getparams()
                raw = rf.readframes(rf.getnframes())
            if params.sampwidth != 2:
                return src, False
            arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) * volume
            scaled = np.clip(arr, -32768, 32767).astype(np.int16)
            tmp = tempfile.NamedTemporaryFile(prefix="catguard_hiss_", suffix=".wav", delete=False)
            tmp_path = Path(tmp.name)
            tmp.close()
            with wave.open(str(tmp_path), "wb") as wf:
                wf.setparams(params)
                wf.writeframes(scaled.tobytes())
            return tmp_path, True
        except Exception:
            return src, False

    def _play_worker(self, wav_path: Path, volume: float) -> None:
        play_path, is_temp = self._scale_wav(wav_path, volume)
        try:
            cmd = self._build_cmd(play_path)
            if not cmd:
                return
            with self._lock:
                if self._active_proc and self._active_proc.poll() is None:
                    try:
                        self._active_proc.terminate()
                    except Exception:
                        pass
                self._active_proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                proc = self._active_proc
            proc.wait(timeout=5.0)
        except Exception as exc:
            logger.debug("Audio playback skipped or failed (%s): %s", self._backend, exc)
        finally:
            if is_temp:
                try:
                    play_path.unlink(missing_ok=True)
                except Exception:
                    pass

    def _build_cmd(self, wav_path: Path) -> list[str] | None:
        if self._backend == "aplay":
            cmd = ["aplay", "-q"]
            if self.alsa_device:
                cmd.extend(["-D", self.alsa_device])
            cmd.append(str(wav_path))
            return cmd
        if self._backend == "paplay":
            return ["paplay", str(wav_path)]
        if self._backend == "afplay":
            return ["afplay", str(wav_path)]
        if self._backend == "ffplay":
            return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(wav_path)]
        return None

    def save_custom_wav(self, data: bytes) -> Path:
        """Validate and save a user-uploaded WAV file."""
        tmp = self.custom_wav_path.with_suffix(".tmp")
        tmp.write_bytes(data)
        try:
            with wave.open(str(tmp), "rb") as wf:
                if wf.getnframes() <= 0 or wf.getframerate() < 8000:
                    raise ValueError("Invalid WAV audio stream")
        except Exception as exc:
            tmp.unlink(missing_ok=True)
            raise ValueError(f"Uploaded file is not a valid WAV file: {exc}") from exc
        tmp.replace(self.custom_wav_path)
        return self.custom_wav_path

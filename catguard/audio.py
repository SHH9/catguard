"""Acoustic cat deterrent hiss synthesizer and low-latency audio player.

Generates four distinct high-frequency hiss/compressed-air WAV profiles using
pure NumPy spectral shaping so cats do not habituate to a single static tone.
On M5Stack LLM630 Compute Kit, plays directly via ALSA (`aplay`) through the
onboard NS4150B Class-D amplifier.
"""

from __future__ import annotations

import logging
import random
import re
import shutil
import subprocess
import tempfile
import threading
import wave
from pathlib import Path
from typing import Callable

import numpy as np

logger = logging.getLogger(__name__)

_APLAY_CARD_RE = re.compile(r"^card\s+(\d+):\s+.*,\s+device\s+(\d+):\s+(.*)$", re.IGNORECASE)


def parse_aplay_usb_device(aplay_output: str) -> tuple[int, int] | None:
    """Return (card, device) for the first USB playback audio device in `aplay -l` output."""
    for line in aplay_output.splitlines():
        m = _APLAY_CARD_RE.match(line.strip())
        if not m:
            continue
        if "usb" in line.lower():
            return int(m.group(1)), int(m.group(2))
    return None

SAMPLE_RATE = 48000
SYNTH_VERSION = "3"
AUDIBLE_ROTATION_PROFILES = (
    "angry_cat_spit",
    "air_canister_crack",
    "sharp_clap_psst",
    "metal_clatter",
    "foil_crinkle",
    "sharp_psst",
)
BUILTIN_PROFILES = (
    "angry_cat_spit",
    "air_canister_crack",
    "sharp_clap_psst",
    "metal_clatter",
    "foil_crinkle",
    "compressed_air",
    "feline_hiss",
    "sharp_psst",
    "modulated_hiss",
    "quiet_high_hiss",
    "near_ultrasonic",
    "ultrasonic_sweep",
    "ultrasonic_chirp",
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


def _write_wav(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE, peak_scale: float = 0.96) -> None:
    peak = float(np.max(np.abs(samples))) or 1.0
    norm = np.clip(samples / peak * peak_scale, -1.0, 1.0)
    pcm = (norm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def generate_hiss_wav(profile: str, output_path: Path, seed: int = 42) -> Path:
    """Synthesize a high-impact, humane cat-deterrent WAV file at 48 kHz."""
    rng = np.random.default_rng(seed)
    sr = SAMPLE_RATE
    peak_scale = 0.96

    if profile == "angry_cat_spit":
        # Aggressive feline spit-hiss ("KHHHT-SSSSSH!"): sharp glottal plosive + raspy throat-modulated hiss
        dur = 0.92
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        # Sharp "KH!" percussive consonant burst at t=0..0.06s
        plosive = _bandpass_fft(rng.standard_normal(n), sr, 600.0, 2600.0) * np.exp(-t * 42.0) * 1.4
        # Guttural throat rasp (55 Hz + 115 Hz amplitude modulation on mid-high formants)
        rasp = 0.65 + 0.35 * np.sin(2.0 * np.pi * 55.0 * t + 0.6 * np.sin(2.0 * np.pi * 11.0 * t))
        formant_a = _bandpass_fft(rng.standard_normal(n), sr, 1400.0, 3200.0)
        formant_b = _bandpass_fft(rng.standard_normal(n), sr, 3400.0, 8200.0)
        # Second sharp spit accent at t=0.09s followed by sustained aggressive hiss
        spit_env = np.minimum(t / 0.008, 1.0) * np.exp(-np.maximum(0.0, t - 0.32) * 3.8)
        accent = np.exp(-((t - 0.08) / 0.035) ** 2) * 0.9
        sig = plosive + (formant_a * 0.85 * rasp + formant_b * 1.1) * (spit_env + accent)
        # Mild soft-clipping adds biting harmonic edge on small speakers
        sig = np.tanh(sig * 1.6)

    elif profile == "air_canister_crack":
        # Ssscat CO2 nozzle blast: instant metallic valve snap (<3 ms) + abrupt pressurized air jet
        dur = 0.62
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        # Metallic nozzle valve click at t=0
        valve_click = (
            np.sin(2.0 * np.pi * 3800.0 * t) + 0.7 * np.sin(2.0 * np.pi * 6100.0 * t)
        ) * np.exp(-t * 220.0) * 1.3
        # Pressurized jet: punchy mid-high + intense upper hiss, cuts off sharply at 0.44 s like a solenoid closing
        jet_mid = _bandpass_fft(rng.standard_normal(n), sr, 1800.0, 5500.0)
        jet_hi = _bandpass_fft(rng.standard_normal(n), sr, 5000.0, 12500.0)
        gate = np.where(t < 0.44, np.minimum(t / 0.003, 1.0), np.exp(-(t - 0.44) * 32.0))
        sig = valve_click + (jet_mid * 0.8 + jet_hi * 1.2) * gate
        sig = np.tanh(sig * 1.5)

    elif profile == "sharp_clap_psst":
        # Loud crisp hand clap followed immediately by a forceful human "TSSSST!"
        dur = 0.88
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        # Crisp multi-layered clap transient at t=0.01s
        clap_raw = _bandpass_fft(rng.standard_normal(n), sr, 750.0, 4600.0)
        clap_env = (
            np.exp(-np.maximum(0.0, t - 0.005) * 70.0) * (t >= 0.005)
            + 0.7 * np.exp(-np.maximum(0.0, t - 0.018) * 55.0) * (t >= 0.018)
        )
        clap = clap_raw * clap_env * 1.8
        # Sharp "T" dental attack + forceful "SSSST!" starting at t=0.14s
        t_psst = t - 0.14
        t_attack = _bandpass_fft(rng.standard_normal(n), sr, 3800.0, 11000.0) * np.exp(-np.maximum(0.0, t_psst) * 85.0) * (t_psst >= 0)
        psst_body = _bandpass_fft(rng.standard_normal(n), sr, 2600.0, 9600.0)
        psst_env = np.where(
            t_psst >= 0.0,
            np.minimum(t_psst / 0.012, 1.0) * np.exp(-np.maximum(0.0, t_psst - 0.24) * 5.2),
            0.0,
        )
        sig = clap + t_attack * 1.3 + psst_body * psst_env * 1.1
        sig = np.tanh(sig * 1.5)

    elif profile == "metal_clatter":
        # Classic "coin-can / keys shake" deterrent: staggered sharp inharmonic metallic clangs
        dur = 0.78
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        sig = np.zeros(n, dtype=np.float64)
        # 7 rapid staggered metallic strikes (keys / coins hitting a tin)
        hit_times = (0.01, 0.065, 0.13, 0.20, 0.29, 0.39, 0.50)
        base_modes = (2410.0, 3380.0, 4720.0, 6190.0, 8450.0, 10200.0)
        for idx, ht in enumerate(hit_times):
            dt = t - ht
            active = dt >= 0.0
            dt_pos = np.where(active, dt, 0.0)
            amp = 1.0 if idx % 2 == 0 else 0.78
            clang = np.zeros(n, dtype=np.float64)
            for m_i, freq in enumerate(base_modes):
                detune = freq * (1.0 + rng.uniform(-0.06, 0.06))
                decay = 28.0 + m_i * 10.0
                clang += np.sin(2.0 * np.pi * detune * dt_pos) * np.exp(-dt_pos * decay)
            # Add sharp contact click
            click = _bandpass_fft(rng.standard_normal(n), sr, 3000.0, 12000.0) * np.exp(-dt_pos * 180.0)
            sig += np.where(active, (clang * 0.35 + click * 0.9) * amp, 0.0)
        sig = np.tanh(sig * 1.4)

    elif profile == "foil_crinkle":
        # Rapid jagged aluminum-foil / plastic-bag snap crinkles (cats instinctively avoid)
        dur = 0.80
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        hi = _bandpass_fft(rng.standard_normal(n), sr, 2800.0, 13000.0)
        mid = _bandpass_fft(rng.standard_normal(n), sr, 1200.0, 4200.0)
        # Generate 28 rapid random micro-snaps over 0.72 s
        env = np.zeros(n, dtype=np.float64)
        snap_times = np.sort(rng.uniform(0.005, 0.68, size=28))
        for st in snap_times:
            dt = t - st
            width = rng.uniform(0.004, 0.016)
            weight = rng.uniform(0.55, 1.25)
            env += np.where(dt >= 0.0, np.exp(-dt / width) * weight, 0.0)
        fade = np.minimum(t / 0.005, 1.0) * np.exp(-np.maximum(0.0, t - 0.65) * 14.0)
        sig = (hi * 1.15 + mid * 0.45) * np.tanh(env * 1.1) * fade

    elif profile == "compressed_air":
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
        ultra_noise = _bandpass_fft(rng.standard_normal(n), sr, 20200.0, 22800.0, roll_ratio=0.025)
        phase = 2.0 * np.pi * (21200.0 * t + (600.0 / (2.0 * np.pi * 8.0)) * np.sin(2.0 * np.pi * 8.0 * t))
        soft_sweep = np.sin(phase) * 0.25
        fade_in = 0.5 * (1.0 - np.cos(np.pi * np.minimum(t / 0.03, 1.0)))
        fade_out = 0.5 * (1.0 + np.cos(np.pi * np.clip((t - (dur - 0.04)) / 0.04, 0.0, 1.0)))
        sig = (ultra_noise / (np.max(np.abs(ultra_noise)) or 1.0) * 0.8 + soft_sweep) * fade_in * fade_out
        sig = _bandpass_fft(sig, sr, 20000.0, 23200.0, roll_ratio=0.02)
        peak_scale = 0.70

    elif profile == "ultrasonic_sweep":
        # High-energy 20.2–22.8 kHz pulsed FM warble sweep: silent to adults & children (>20 kHz),
        # maximizes RMS output on 48 kHz USB speakers via pure carrier + smooth Hann pulse envelopes.
        dur = 0.85
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        # Continuous FM warble between 20.3 kHz and 22.7 kHz at 14 Hz
        inst_freq = 21500.0 + 1200.0 * np.sin(2.0 * np.pi * 14.0 * t)
        phase = 2.0 * np.pi * np.cumsum(inst_freq) / sr
        carrier = np.sin(phase)
        # 3 crisp pulses with smooth 25 ms cosine fades (eliminates audible sub-20 kHz clicks)
        env = np.zeros(n, dtype=np.float64)
        for p_start, p_dur in ((0.02, 0.22), (0.31, 0.22), (0.60, 0.22)):
            dt = t - p_start
            active = (dt >= 0.0) & (dt <= p_dur)
            dt_c = np.clip(dt, 0.0, p_dur)
            fade = 0.025
            up = 0.5 * (1.0 - np.cos(np.pi * np.minimum(dt_c / fade, 1.0)))
            dn = 0.5 * (1.0 + np.cos(np.pi * np.clip((dt_c - (p_dur - fade)) / fade, 0.0, 1.0)))
            env += np.where(active, up * dn, 0.0)
        sig = _bandpass_fft(carrier * env, sr, 20050.0, 23300.0, roll_ratio=0.008)
        peak_scale = 0.96

    elif profile == "ultrasonic_chirp":
        # 5 rapid alternating up/down ultrasonic chirps (20.5–23.2 kHz): silent to humans & kids,
        # varied sweeps reduce cat habituation.
        dur = 0.80
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        sig = np.zeros(n, dtype=np.float64)
        chirps = (
            (0.02, 0.11, 20500.0, 23100.0),
            (0.17, 0.11, 23100.0, 20500.0),
            (0.33, 0.11, 20800.0, 23200.0),
            (0.49, 0.11, 23000.0, 20400.0),
            (0.65, 0.12, 20400.0, 23200.0),
        )
        for c_start, c_dur, f0, f1 in chirps:
            dt = t - c_start
            active = (dt >= 0.0) & (dt <= c_dur)
            dt_c = np.clip(dt, 0.0, c_dur)
            # Linear frequency chirp phase: 2*pi*(f0*dt + 0.5*(f1-f0)/c_dur * dt^2)
            phase = 2.0 * np.pi * (f0 * dt_c + 0.5 * ((f1 - f0) / c_dur) * (dt_c ** 2))
            fade = 0.018
            up = 0.5 * (1.0 - np.cos(np.pi * np.minimum(dt_c / fade, 1.0)))
            dn = 0.5 * (1.0 + np.cos(np.pi * np.clip((dt_c - (c_dur - fade)) / fade, 0.0, 1.0)))
            sig += np.where(active, np.sin(phase) * up * dn, 0.0)
        sig = _bandpass_fft(sig, sr, 20100.0, 23400.0, roll_ratio=0.008)
        peak_scale = 0.96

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
        self._configured_usb_cards: set[int] = set()
        self._detected_alsa_device: str | None = None
        self._libusb_speaker = None
        self._detected_libusb_label: str | None = None
        self._backend = self._detect_backend()
        if not self.alsa_device:
            self._init_libusb_speaker()
            if self._backend == "aplay":
                self._resolve_alsa_device()
        self._ensure_builtin_sounds()

    def _init_libusb_speaker(self) -> None:
        try:
            from .usb_audio import LibusbUacSpeaker

            spk = LibusbUacSpeaker()
            if spk.available:
                self._libusb_speaker = spk
                info = spk.discover()
                if info is not None:
                    self._detected_libusb_label = info.label
                    logger.info("Detected userspace USB speaker %s via libusb-1.0", info.label)
        except Exception as exc:
            logger.debug("libusb USB speaker probe skipped: %s", exc)

    @property
    def backend_name(self) -> str:
        if self.alsa_device:
            return f"aplay ({self.alsa_device})" if self._backend == "aplay" else (self._backend or "none (web-only)")
        if self._detected_alsa_device:
            return f"aplay ({self._detected_alsa_device})"
        if self._detected_libusb_label:
            return f"libusb-uac1 ({self._detected_libusb_label})"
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

    def _ensure_usb_mixer_max(self, card: int) -> None:
        """Unmute and set ALSA mixer to 100% for knobless USB speakers (e.g. Honkyob H002)."""
        if card in self._configured_usb_cards or not shutil.which("amixer"):
            return
        self._configured_usb_cards.add(card)
        for control in ("PCM", "Speaker", "Master", "Headphone"):
            try:
                subprocess.run(
                    ["amixer", "-q", "-c", str(card), "sset", control, "100%", "unmute"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.5,
                    check=False,
                )
            except Exception:
                pass

    def _resolve_alsa_device(self) -> str | None:
        if self.alsa_device:
            return self.alsa_device
        if self._backend != "aplay":
            return None
        try:
            res = subprocess.run(
                ["aplay", "-l"],
                capture_output=True,
                text=True,
                timeout=1.5,
                check=False,
            )
            found = parse_aplay_usb_device(res.stdout or "")
            if found is not None:
                card, dev = found
                device_str = f"plughw:{card},{dev}"
                if device_str != self._detected_alsa_device:
                    logger.info("Auto-detected USB audio speaker on ALSA %s", device_str)
                self._detected_alsa_device = device_str
                self._ensure_usb_mixer_max(card)
                return device_str
            self._detected_alsa_device = None
        except Exception:
            pass
        return None

    def _ensure_builtin_sounds(self) -> None:
        version_file = self.sounds_dir / ".synth_version"
        force_regen = not version_file.exists() or version_file.read_text(encoding="utf-8").strip() != SYNTH_VERSION
        for idx, profile in enumerate(BUILTIN_PROFILES):
            wav_path = self.sounds_dir / f"{profile}.wav"
            needs_gen = force_regen or not wav_path.exists()
            if not needs_gen:
                try:
                    with wave.open(str(wav_path), "rb") as wf:
                        if wf.getframerate() != SAMPLE_RATE:
                            needs_gen = True
                except Exception:
                    needs_gen = True
            if needs_gen:
                generate_hiss_wav(profile, wav_path, seed=101 + idx * 37)
        version_file.write_text(SYNTH_VERSION, encoding="utf-8")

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
        return "angry_cat_spit", self.sounds_dir / "angry_cat_spit.wav"

    def play(self, profile: str = "random", volume: float = 0.85) -> str:
        """Play a hiss burst non-blocking. Returns the resolved profile name."""
        chosen_name, wav_path = self.resolve_profile(profile)
        vol = max(0.0, min(1.0, float(volume)))

        if self.on_play:
            try:
                self.on_play(chosen_name, vol)
            except Exception:
                logger.exception("on_play callback failed")

        if vol <= 0.01 or (not self._backend and not self._libusb_speaker):
            return chosen_name

        threading.Thread(
            target=self._play_worker,
            args=(wav_path, vol),
            name="catguard-audio",
            daemon=True,
        ).start()
        return chosen_name

    def stop(self) -> None:
        if self._libusb_speaker is not None:
            try:
                self._libusb_speaker.stop()
            except Exception:
                pass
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
        # 1. If no explicit ALSA device override and no kernel ALSA USB card,
        #    prefer direct userspace libusb UAC1 streaming (e.g. Honkyob H002 on LLM630!)
        alsa_dev = self._resolve_alsa_device() if self._backend == "aplay" else None
        if not self.alsa_device and not alsa_dev and self._libusb_speaker is not None:
            try:
                if self._libusb_speaker.play_wav(wav_path, volume=volume):
                    info = self._libusb_speaker._cached_info
                    if info is not None:
                        self._detected_libusb_label = info.label
                    return
                self._detected_libusb_label = None
            except Exception as exc:
                logger.debug("libusb USB speaker play skipped: %s", exc)

        # 2. Standard ALSA / system audio playback
        play_path, is_temp = self._scale_wav(wav_path, volume)
        try:
            cmd = self._build_cmd(play_path, alsa_device_override=alsa_dev)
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

    def _build_cmd(self, wav_path: Path, alsa_device_override: str | None = None) -> list[str] | None:
        if self._backend == "aplay":
            cmd = ["aplay", "-q"]
            device = alsa_device_override if alsa_device_override is not None else self._resolve_alsa_device()
            if device:
                cmd.extend(["-D", device])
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

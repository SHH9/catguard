"""Configuration models and JSON persistence for CatGuard."""

from __future__ import annotations

import json
import os
import threading
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class Point(BaseModel):
    """Normalized 2D coordinate in [0.0, 1.0]."""

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)


class Zone(BaseModel):
    """A configured surface detection or exclusion polygon."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = Field(min_length=1, max_length=64)
    kind: Literal["deter", "exclude"] = "deter"
    enabled: bool = True
    color: str = "#f59e0b"
    points: list[Point] = Field(min_length=3)


class RuntimeSettings(BaseModel):
    """User-configurable runtime behavior persisted to disk."""

    armed: bool = True
    confidence_threshold: float = Field(default=0.42, ge=0.1, le=0.95)
    confirm_frames: int = Field(default=2, ge=1, le=10)
    trigger_mode: Literal["paws", "overlap"] = "paws"
    overlap_threshold: float = Field(default=0.15, ge=0.02, le=0.9)
    target_classes: Literal["cat", "animals", "animals_and_small_person", "cat_and_person"] = "animals"

    # Deterrent audio
    hiss_profile: Literal[
        "random",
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
        "custom",
    ] = "random"
    hiss_volume: float = Field(default=0.85, ge=0.0, le=1.0)
    burst_interval_s: float = Field(default=1.15, ge=0.4, le=5.0)
    leave_grace_s: float = Field(default=0.85, ge=0.2, le=5.0)
    cooldown_s: float = Field(default=2.0, ge=0.0, le=30.0)
    max_continuous_hiss_s: float = Field(default=20.0, ge=3.0, le=60.0)

    # Quiet hours (optional)
    quiet_hours_enabled: bool = False
    quiet_start: str = "23:00"
    quiet_end: str = "06:30"

    # Night vision / image processing
    low_light_boost: bool = True
    camera_orientation: Literal["none", "180", "hflip", "vflip"] = "none"

    # Clip recording
    record_clips: bool = True
    pre_roll_s: float = Field(default=3.0, ge=0.5, le=10.0)
    post_roll_s: float = Field(default=3.0, ge=0.5, le=10.0)
    max_clip_s: float = Field(default=25.0, ge=5.0, le=60.0)
    max_clips_retained: int = Field(default=200, ge=10, le=2000)

    # Home Assistant / HTTP Webhook
    webhook_enabled: bool = False
    webhook_url: str = ""
    webhook_on_clear: bool = True
    webhook_bearer_token: str = ""


class AppConfig(BaseModel):
    """Top-level persisted configuration."""

    settings: RuntimeSettings = Field(default_factory=RuntimeSettings)
    zones: list[Zone] = Field(default_factory=list)


def default_zones() -> list[Zone]:
    """Sensible starter surface zone matching the demo counter layout."""
    return [
        Zone(
            id="counter1",
            name="Kitchen Counter",
            kind="deter",
            enabled=True,
            color="#f59e0b",
            points=[
                Point(x=0.14, y=0.54),
                Point(x=0.86, y=0.54),
                Point(x=0.94, y=0.80),
                Point(x=0.06, y=0.80),
            ],
        )
    ]


class ConfigStore:
    """Thread-safe JSON configuration store."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.data_dir / "config.json"
        self._lock = threading.RLock()
        self._config = self._load()

    def _load(self) -> AppConfig:
        if self.config_path.exists():
            try:
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                return AppConfig.model_validate(raw)
            except Exception:
                pass
        cfg = AppConfig(zones=default_zones())
        self._save_locked(cfg)
        return cfg

    def _save_locked(self, cfg: AppConfig) -> None:
        tmp = self.config_path.with_suffix(".tmp")
        tmp.write_text(cfg.model_dump_json(indent=2), encoding="utf-8")
        os.replace(tmp, self.config_path)

    def get(self) -> AppConfig:
        with self._lock:
            return self._config.model_copy(deep=True)

    def get_settings(self) -> RuntimeSettings:
        with self._lock:
            return self._config.settings.model_copy(deep=True)

    def update_settings(self, updates: dict) -> RuntimeSettings:
        with self._lock:
            merged = self._config.settings.model_dump()
            merged.update(updates)
            self._config.settings = RuntimeSettings.model_validate(merged)
            self._save_locked(self._config)
            return self._config.settings.model_copy(deep=True)

    def get_zones(self) -> list[Zone]:
        with self._lock:
            return [z.model_copy(deep=True) for z in self._config.zones]

    def set_zones(self, zones: list[Zone]) -> list[Zone]:
        with self._lock:
            self._config.zones = [z.model_copy(deep=True) for z in zones]
            self._save_locked(self._config)
            return self.get_zones()

    def upsert_zone(self, zone: Zone) -> Zone:
        with self._lock:
            for idx, existing in enumerate(self._config.zones):
                if existing.id == zone.id:
                    self._config.zones[idx] = zone.model_copy(deep=True)
                    self._save_locked(self._config)
                    return zone.model_copy(deep=True)
            self._config.zones.append(zone.model_copy(deep=True))
            self._save_locked(self._config)
            return zone.model_copy(deep=True)

    def delete_zone(self, zone_id: str) -> bool:
        with self._lock:
            before = len(self._config.zones)
            self._config.zones = [z for z in self._config.zones if z.id != zone_id]
            changed = len(self._config.zones) != before
            if changed:
                self._save_locked(self._config)
            return changed

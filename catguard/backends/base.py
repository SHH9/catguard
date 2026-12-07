"""Base interface for camera + YOLO inference backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ..geometry import Detection


@dataclass
class FramePacket:
    """A single captured BGR frame paired with normalized object detections."""

    frame: np.ndarray
    detections: list[Detection] = field(default_factory=list)
    timestamp: float = 0.0
    inference_ms: float = 0.0
    ambient_luma: float = 0.0
    night_mode: bool = False
    raw_jpeg: bytes | None = None


class VisionBackend(ABC):
    """Abstract provider yielding live frames and normalized cat detections."""

    name: str = "base"

    @abstractmethod
    def start(self) -> None:
        """Initialize hardware / model resources."""

    @abstractmethod
    def stop(self) -> None:
        """Release hardware / model resources cleanly."""

    @abstractmethod
    def read(self) -> FramePacket | None:
        """Return the latest FramePacket (blocking briefly up to ~100 ms)."""

    def info(self) -> dict[str, Any]:
        return {"backend": self.name}

    def notify_hiss(self) -> None:
        """Optional hook called when a hiss fires (used by DemoBackend for cat reaction)."""
        return

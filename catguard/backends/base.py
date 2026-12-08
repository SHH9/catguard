"""Base interface for camera + YOLO inference backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable

import cv2
import numpy as np

from ..geometry import Detection


def transform_frame(frame: np.ndarray, orientation: str) -> np.ndarray:
    """Apply configured camera orientation ('none', '180', 'hflip', 'vflip')."""
    if orientation == "180":
        return cv2.rotate(frame, cv2.ROTATE_180)
    if orientation == "hflip":
        return cv2.flip(frame, 1)
    if orientation == "vflip":
        return cv2.flip(frame, 0)
    return frame


def transform_detections(detections: list[Detection], orientation: str) -> list[Detection]:
    """Transform normalized [0..1] detection boxes to match a flipped/rotated frame."""
    if orientation not in ("180", "hflip", "vflip") or not detections:
        return detections
    out: list[Detection] = []
    for d in detections:
        x1, y1, x2, y2 = d.x1, d.y1, d.x2, d.y2
        if orientation == "180":
            x1, y1, x2, y2 = 1.0 - x2, 1.0 - y2, 1.0 - x1, 1.0 - y1
        elif orientation == "hflip":
            x1, x2 = 1.0 - x2, 1.0 - x1
        elif orientation == "vflip":
            y1, y2 = 1.0 - y2, 1.0 - y1
        out.append(
            Detection(
                label=d.label,
                confidence=d.confidence,
                x1=max(0.0, min(1.0, x1)),
                y1=max(0.0, min(1.0, y1)),
                x2=max(0.0, min(1.0, x2)),
                y2=max(0.0, min(1.0, y2)),
            )
        )
    return out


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
    _orientation_getter: Callable[[], str] | None = None

    def set_orientation_getter(self, getter: Callable[[], str] | None) -> None:
        self._orientation_getter = getter

    def get_orientation(self) -> str:
        if self._orientation_getter is None:
            return "none"
        return self._orientation_getter() or "none"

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

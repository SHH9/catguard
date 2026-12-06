"""Vision and inference backends for CatGuard."""

from .base import FramePacket, VisionBackend
from .demo import DemoBackend
from .stackflow import StackFlowBackend
from .webcam import WebcamBackend

__all__ = [
    "FramePacket",
    "VisionBackend",
    "StackFlowBackend",
    "WebcamBackend",
    "DemoBackend",
]

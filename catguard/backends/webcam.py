"""Local webcam / USB camera / RTSP backend with Ultralytics YOLO11n detection."""

from __future__ import annotations

import logging
import time
from typing import Any

import cv2
import numpy as np

from ..geometry import Detection
from .base import FramePacket, VisionBackend, transform_frame

logger = logging.getLogger(__name__)


class WebcamBackend(VisionBackend):
    """Captures frames via OpenCV and runs local YOLO11n object detection."""

    name = "webcam"

    def __init__(
        self,
        source: str | int = 0,
        model_name: str = "yolo11n.pt",
        width: int = 640,
        height: int = 360,
        imgsz: int = 416,
    ) -> None:
        self.source: str | int = int(source) if isinstance(source, str) and source.isdigit() else source
        self.model_name = model_name
        self.width = width
        self.height = height
        self.imgsz = imgsz
        self._cap: cv2.VideoCapture | None = None
        self._model: Any = None
        self._model_error: str | None = None

    def start(self) -> None:
        self._cap = cv2.VideoCapture(self.source)
        if isinstance(self.source, int):
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        if not self._cap.isOpened():
            raise RuntimeError(f"Could not open video source: {self.source}")

        try:
            from ultralytics import YOLO

            self._model = YOLO(self.model_name)
            self._model_error = None
            logger.info("Loaded Ultralytics model %s for webcam mode", self.model_name)
        except Exception as exc:
            self._model = None
            self._model_error = f"ultralytics unavailable ({exc}); install requirements-webcam.txt"
            logger.warning(self._model_error)

    def stop(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def read(self) -> FramePacket | None:
        if self._cap is None:
            return None
        ok, frame = self._cap.read()
        if not ok or frame is None:
            # Loop cleanly if reading from a test video file
            if isinstance(self.source, str) and not self.source.startswith(("rtsp://", "http://", "https://")):
                self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            time.sleep(0.03)
            return None

        if frame.shape[1] != self.width or frame.shape[0] != self.height:
            frame = cv2.resize(frame, (self.width, self.height))

        orient = self.get_orientation()
        if orient != "none":
            frame = transform_frame(frame, orient)

        h, w = frame.shape[:2]
        luma = float(np.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)))
        dets: list[Detection] = []
        inf_ms = 0.0

        if self._model is not None:
            t0 = time.perf_counter()
            results = self._model.predict(
                frame,
                imgsz=self.imgsz,
                conf=0.20,
                classes=[15, 16, 0],  # cat (15), dog (16), person (0) for helpful live overlay
                verbose=False,
            )
            inf_ms = (time.perf_counter() - t0) * 1000.0
            if results:
                res = results[0]
                names = res.names or {}
                for box in res.boxes:
                    cls_id = int(box.cls[0])
                    label = str(names.get(cls_id, cls_id)).lower()
                    conf = float(box.conf[0])
                    x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                    dets.append(
                        Detection(
                            label=label,
                            confidence=conf,
                            x1=max(0.0, min(1.0, x1 / w)),
                            y1=max(0.0, min(1.0, y1 / h)),
                            x2=max(0.0, min(1.0, x2 / w)),
                            y2=max(0.0, min(1.0, y2 / h)),
                        )
                    )

        return FramePacket(
            frame=frame,
            detections=dets,
            timestamp=time.time(),
            inference_ms=inf_ms,
            ambient_luma=luma,
            night_mode=luma < 65.0,
        )

    def info(self) -> dict[str, Any]:
        return {
            "backend": self.name,
            "hardware": "Local Webcam / RTSP + Ultralytics YOLO11n",
            "source": str(self.source),
            "model": self.model_name,
            "model_loaded": self._model is not None,
            "model_error": self._model_error,
        }

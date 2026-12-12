"""M5Stack LLM630 Compute Kit (AX630C) StackFlow TCP backend.

Connects to the local (or remote) StackFlow service on TCP port 10001 using the
official M5Stack `camera.setup` + `yolo.setup` JSON-lines protocol:
  - Camera: `axera_single_sc850sl` (CamModule SC850SL with AI-ISP low-light night vision)
            or `/dev/video0` for a USB UVC camera
  - Model:  `yolo11n-npu1` (half-NPU YOLO11n model designed to run alongside AI-ISP)
"""

from __future__ import annotations

import base64
import json
import logging
import os
import socket
import threading
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from ..geometry import Detection, filter_living_detections
from .axengine_yolo import AxEngineYoloDetector
from .base import (
    FramePacket,
    VisionBackend,
    compute_inference_interval,
    read_soc_temp_c,
    transform_detections,
    transform_frame,
)

logger = logging.getLogger(__name__)

_DEFAULT_AXMODEL_NAMES = (
    "yolov8m_640x640_npu1.axmodel",
    "yolov8s_640x640_npu1.axmodel",
    "yolov8l_640x640_npu1.axmodel",
    "yolo11s_640x640_npu1.axmodel",
)


def find_axmodel(explicit_path: str | Path | None = None, models_dir: Path | None = None) -> Path | None:
    """Locate a 640x640 npu1 .axmodel if configured or installed in the models directory."""
    if explicit_path:
        p = Path(explicit_path)
        if p.is_file():
            return p
    search_dirs = [d for d in (models_dir, Path("/var/lib/catguard/models")) if d is not None]
    for d in search_dirs:
        if not d.is_dir():
            continue
        for name in _DEFAULT_AXMODEL_NAMES:
            cand = d / name
            if cand.is_file():
                return cand
        for cand in sorted(d.glob("*npu1*.axmodel")):
            if cand.is_file():
                return cand
    return None


def probe_stackflow(host: str = "127.0.0.1", port: int = 10001, timeout: float = 0.6) -> bool:
    """Return True if an M5Stack StackFlow TCP daemon is listening on host:port."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


class _StackFlowSessionReader:
    """Dedicated TCP socket reader that drains StackFlow JSON lines at full camera rate.

    Instead of letting 30 FPS base64 JPEG frames accumulate in kernel TCP buffers
    while YOLO inference runs at 5-15 FPS (which causes multi-second video and
    detection lag), this thread continuously drains every incoming frame and
    keeps only the single newest unread frame.
    """

    def __init__(
        self,
        sock: socket.socket,
        *,
        camera_work_id: str,
        yolo_work_id: str | None = None,
        initial_buf: bytes = b"",
        global_stop: threading.Event | None = None,
    ) -> None:
        self._sock = sock
        self._camera_work_id = camera_work_id
        self._yolo_work_id = yolo_work_id
        self._initial_buf = initial_buf
        self._global_stop = global_stop

        self._session_stop = threading.Event()
        self._done = threading.Event()
        self._frame_ready = threading.Event()
        self._lock = threading.Lock()

        self._latest_b64: str | None = None
        self._latest_rx_ts: float = 0.0
        self._latest_yolo_items: list[dict[str, Any]] = []
        self._last_yolo_ts: float = time.monotonic()
        self._yolo_interval_ms: float = 35.0
        self._yolo_packets: int = 0
        self.dropped_frames: int = 0
        self.error: Exception | None = None

        self._thread: threading.Thread | None = None

    def start(self) -> None:
        try:
            self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        self._sock.settimeout(0.5)
        self._thread = threading.Thread(
            target=self._read_loop,
            name="catguard-stackflow-rx",
            daemon=True,
        )
        self._thread.start()

    def wake(self) -> None:
        self._session_stop.set()
        self._frame_ready.set()

    def stop(self, timeout: float = 1.5) -> None:
        self.wake()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def _is_stopping(self) -> bool:
        return self._session_stop.is_set() or (
            self._global_stop is not None and self._global_stop.is_set()
        )

    def _read_loop(self) -> None:
        buf = bytearray(self._initial_buf)
        try:
            while not self._is_stopping():
                while True:
                    nl = buf.find(b"\n")
                    if nl == -1:
                        break
                    raw_line = bytes(buf[:nl]).strip()
                    del buf[: nl + 1]
                    if raw_line:
                        self._handle_line(raw_line)

                if len(buf) > 4_000_000:
                    logger.warning("StackFlow RX buffer exceeded 4 MB without newline; resetting buffer")
                    buf.clear()

                try:
                    chunk = self._sock.recv(65536)
                except socket.timeout:
                    continue
                if not chunk:
                    raise ConnectionError("StackFlow TCP connection closed")
                buf.extend(chunk)
        except Exception as exc:
            if not self._is_stopping():
                self.error = exc
        finally:
            self._done.set()
            self._frame_ready.set()

    def _handle_line(self, raw_line: bytes) -> None:
        try:
            msg = json.loads(raw_line)
        except json.JSONDecodeError:
            return

        err = msg.get("error")
        if err and err.get("code", 0) != 0:
            logger.warning("StackFlow runtime error: %s", err)
            return

        work_id = msg.get("work_id")
        obj = msg.get("object")
        data = msg.get("data")

        if self._yolo_work_id and work_id == self._yolo_work_id and obj in ("yolo.box", "yolo.box.stream"):
            now = time.monotonic()
            items = data if isinstance(data, list) else ([data] if isinstance(data, dict) else [])
            with self._lock:
                if self._yolo_packets > 0:
                    self._yolo_interval_ms = (now - self._last_yolo_ts) * 1000.0
                else:
                    logger.info("First StackFlow YOLO packet received (%s)", obj)
                self._yolo_packets += 1
                self._last_yolo_ts = now
                self._latest_yolo_items = items
        elif work_id == self._camera_work_id and obj == "image.jpeg.base64" and isinstance(data, str):
            now_wall = time.time()
            with self._lock:
                if self._latest_b64 is not None:
                    self.dropped_frames += 1
                self._latest_b64 = data
                self._latest_rx_ts = now_wall
                self._frame_ready.set()

    def pop_latest_frame(
        self,
        timeout: float = 0.5,
    ) -> tuple[str, float, list[dict[str, Any]], float, float, int, int] | None:
        """Wait for and atomically take the single newest base64 JPEG frame."""
        self._frame_ready.wait(timeout=timeout)
        with self._lock:
            b64 = self._latest_b64
            rx_ts = self._latest_rx_ts
            self._latest_b64 = None
            if not self._done.is_set():
                self._frame_ready.clear()
            yolo_items = list(self._latest_yolo_items)
            last_yolo_ts = self._last_yolo_ts
            yolo_interval_ms = self._yolo_interval_ms
            yolo_packets = self._yolo_packets
            dropped = self.dropped_frames

        if b64 is None:
            if self._done.is_set() and self.error is not None:
                raise self.error
            return None
        return b64, rx_ts, yolo_items, last_yolo_ts, yolo_interval_ms, yolo_packets, dropped


class StackFlowBackend(VisionBackend):
    """Real-time AX630C NPU YOLO + SC850SL AI-ISP backend via M5Stack StackFlow.

    When a 640x640 npu1 .axmodel (e.g. yolov8m_640x640_npu1.axmodel) and
    `axengine` are available, streams crisp 640x360 frames from `llm-camera`
    (with AI-ISP enabled) and runs 640x640 W8A16 inference directly on the
    AX630C NPU. Otherwise automatically falls back to `llm-yolo` at 320x320.
    """

    name = "stackflow"

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 10001,
        device: str = "axera_single_sc850sl",
        model: str = "yolo11n-npu1",
        frame_width: int = 320,
        frame_height: int = 320,
        rtsp_codec: str = "h264",
        pron_threshold: float = 0.25,
        axmodel_path: str | Path | None = None,
        models_dir: Path | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.device = device
        self.model = model
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.rtsp_codec = rtsp_codec
        self.pron_threshold = pron_threshold
        self.axmodel_path = find_axmodel(axmodel_path, models_dir)

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._active_reader: _StackFlowSessionReader | None = None
        self._frame_lock = threading.Lock()
        self._frame_ready = threading.Event()
        self._latest_packet: FramePacket | None = None
        self._connected = False
        self._last_error: str | None = None
        self._axengine_error: str | None = None
        self._active_engine = "stackflow-llm-yolo"
        self._active_model = self.model
        self._active_frame_w = self.frame_width
        self._active_frame_h = self.frame_height
        self._hdr_mode = "SDR Linear (75 dB)"
        self._camera_work_id: str | None = None
        self._yolo_work_id: str | None = None
        self._yolo_packets = 0
        self._dropped_frames = 0
        self._soc_temp_c: float | None = None
        self._thermal_throttled = False

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="catguard-stackflow", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._frame_ready.set()
        reader = self._active_reader
        if reader is not None:
            reader.wake()
        if self._thread:
            self._thread.join(timeout=4.0)
            self._thread = None

    def read(self) -> FramePacket | None:
        if not self._frame_ready.wait(timeout=0.15):
            return None
        with self._frame_lock:
            self._frame_ready.clear()
            return self._latest_packet

    def info(self) -> dict[str, Any]:
        return {
            "backend": self.name,
            "hardware": "M5Stack LLM630 Compute Kit (AX630C)",
            "host": f"{self.host}:{self.port}",
            "device": self.device,
            "detector_engine": self._active_engine,
            "model": self._active_model,
            "frame_size": f"{self._active_frame_w}x{self._active_frame_h}",
            "hdr_mode": self._hdr_mode,
            "ai_isp_night_vision": self.device == "axera_single_sc850sl",
            "connected": self._connected,
            "yolo_packets": self._yolo_packets,
            "dropped_frames": self._dropped_frames,
            "soc_temp_c": self._soc_temp_c,
            "thermal_throttled": self._thermal_throttled,
            "axengine_error": self._axengine_error,
            "last_error": self._last_error,
        }

    # -- StackFlow TCP JSON-lines helpers -------------------------------------------------

    @staticmethod
    def _send_json(sock: socket.socket, payload: dict[str, Any]) -> None:
        raw = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        sock.sendall(raw)

    def _reset_session(self, sock: socket.socket) -> None:
        self._send_json(sock, {"request_id": "reset_000", "work_id": "sys", "action": "reset"})
        ping = {"request_id": "ping_000", "work_id": "sys", "action": "ping"}
        deadline = time.monotonic() + 8.0
        while not self._stop_event.is_set() and time.monotonic() < deadline:
            try:
                self._send_json(sock, ping)
                time.sleep(0.5)
            except OSError:
                return

    @staticmethod
    def _setup_unit(sock: socket.socket, buf: list[str], init_data: dict[str, Any]) -> str:
        req_id = init_data["request_id"]
        StackFlowBackend._send_json(sock, init_data)
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            line = StackFlowBackend._recv_line(sock, buf)
            if not line:
                continue
            msg = json.loads(line)
            if msg.get("request_id") == req_id:
                err = msg.get("error") or {}
                if err.get("code", 0) != 0:
                    raise RuntimeError(f"StackFlow setup error {err.get('code')}: {err.get('message')}")
                work_id = msg.get("work_id")
                if not work_id:
                    raise RuntimeError(f"StackFlow returned no work_id for {req_id}")
                return str(work_id)
        raise TimeoutError(f"Timed out waiting for StackFlow setup response ({req_id})")

    @staticmethod
    def _recv_line(sock: socket.socket, buf: list[str]) -> str | None:
        while "\n" not in buf[0]:
            try:
                chunk = sock.recv(16384)
            except socket.timeout:
                return None
            if not chunk:
                raise ConnectionError("StackFlow TCP connection closed")
            buf[0] += chunk.decode("utf-8", errors="ignore")
        line, rest = buf[0].split("\n", 1)
        buf[0] = rest
        return line.strip()

    def _run_loop(self) -> None:
        ax_detector: AxEngineYoloDetector | None = None
        ax_disabled = False
        hdr_env = os.environ.get("CATGUARD_CAMERA_HDR", "auto").strip().lower()
        hdr_disabled = hdr_env in ("0", "false", "off", "no")

        while not self._stop_event.is_set():
            sock: socket.socket | None = None
            reader: _StackFlowSessionReader | None = None
            try:
                use_axengine = self.axmodel_path is not None and not ax_disabled
                cam_w, cam_h = (640, 360) if use_axengine else (self.frame_width, self.frame_height)
                use_hdr = (
                    not hdr_disabled
                    and self.device == "axera_single_sc850sl"
                    and Path("/opt/etc/sc850sl_hdr_2x.bin").is_file()
                )

                logger.info("Connecting to M5Stack StackFlow at %s:%s", self.host, self.port)
                sock = socket.create_connection((self.host, self.port), timeout=5.0)
                self._reset_session(sock)
                sock.close()

                time.sleep(0.4)
                sock = socket.create_connection((self.host, self.port), timeout=5.0)
                sock.settimeout(1.0)
                buf = [""]

                rtsp_str = "rtsp.1280x720.h265" if self.rtsp_codec == "h265" else "rtsp.1280x720.h264"
                cam_data: dict[str, Any] = {
                    "response_format": "image.jpeg.base64",
                    "input": self.device,
                    "enoutput": True,
                    "frame_width": cam_w,
                    "frame_height": cam_h,
                    "enable_webstream": False,
                    "rtsp": rtsp_str,
                }
                if use_hdr:
                    cam_data["VinParam.eHdrMode"] = 2  # AX_SNS_HDR_2X_MODE (100 dB WDR)

                cam_init = {
                    "request_id": "camera_001",
                    "work_id": "camera",
                    "action": "setup",
                    "object": "camera.setup",
                    "data": cam_data,
                }
                try:
                    self._camera_work_id = self._setup_unit(sock, buf, cam_init)
                    self._hdr_mode = "HDR 2X (100 dB)" if use_hdr else "SDR Linear (75 dB)"
                except Exception as exc:
                    if use_hdr:
                        logger.warning("SC850SL HDR 2X setup failed (%s); falling back to SDR Linear", exc)
                        hdr_disabled = True
                        continue
                    raise

                # Initialize pyaxengine AFTER llm-camera starts so AX_ENGINE_GetVNPUAttr sees AI-ISP VNPU1
                if use_axengine and ax_detector is None:
                    try:
                        ax_detector = AxEngineYoloDetector(
                            self.axmodel_path,  # type: ignore[arg-type]
                            score_threshold=self.pron_threshold,
                        )
                        self._axengine_error = None
                    except Exception as exc:
                        self._axengine_error = str(exc)
                        logger.warning(
                            "AXEngine 640x640 model failed to load (%s); falling back to StackFlow llm-yolo 320x320",
                            exc,
                        )
                        ax_disabled = True
                        # Reconnect cleanly at 320x320 for llm-yolo
                        continue

                if use_axengine and ax_detector is not None:
                    self._yolo_work_id = None
                    self._active_engine = f"axengine-{ax_detector.input_w}x{ax_detector.input_h}"
                    self._active_model = ax_detector.model_path.name
                    self._active_frame_w, self._active_frame_h = cam_w, cam_h
                    logger.info(
                        "StackFlow + AXEngine active: camera=%s (%s @ %dx%d) -> %s (%dx%d NPU1)",
                        self._camera_work_id,
                        self.device,
                        cam_w,
                        cam_h,
                        self._active_model,
                        ax_detector.input_w,
                        ax_detector.input_h,
                    )
                else:
                    yolo_init = {
                        "request_id": "yolo_001",
                        "work_id": "yolo",
                        "action": "setup",
                        "object": "yolo.setup",
                        "data": {
                            "model": self.model,
                            "response_format": "yolo.box",
                            "input": self._camera_work_id,
                            "enoutput": True,
                            "pron_threshold": self.pron_threshold,
                        },
                    }
                    self._yolo_work_id = self._setup_unit(sock, buf, yolo_init)
                    self._active_engine = "stackflow-llm-yolo"
                    self._active_model = self.model
                    self._active_frame_w, self._active_frame_h = cam_w, cam_h
                    logger.info(
                        "StackFlow pipeline active: camera=%s (%s @ %dx%d) -> yolo=%s (%s, pron=%.2f)",
                        self._camera_work_id,
                        self.device,
                        cam_w,
                        cam_h,
                        self._yolo_work_id,
                        self.model,
                        self.pron_threshold,
                    )

                self._connected = True
                self._last_error = None

                reader = _StackFlowSessionReader(
                    sock,
                    camera_work_id=self._camera_work_id,
                    yolo_work_id=self._yolo_work_id,
                    initial_buf=buf[0].encode("utf-8", errors="ignore"),
                    global_stop=self._stop_event,
                )
                buf[0] = ""
                self._active_reader = reader
                reader.start()

                actual_w = cam_w
                actual_h = cam_h
                last_infer_ts = 0.0
                last_living_ts = 0.0
                last_temp_ts = 0.0

                while not self._stop_event.is_set():
                    now_mono = time.monotonic()
                    if now_mono - last_temp_ts >= 3.0:
                        self._soc_temp_c = read_soc_temp_c()
                        last_temp_ts = now_mono
                        if self._soc_temp_c is not None and self._soc_temp_c >= 82.0:
                            if not self._thermal_throttled:
                                logger.warning(
                                    "AX630C SoC temp %.1f C >= 82 C — engaging thermal guard pacing",
                                    self._soc_temp_c,
                                )
                            self._thermal_throttled = True
                        else:
                            self._thermal_throttled = False

                    active_det = (now_mono - last_living_ts) < 4.0
                    min_interval = compute_inference_interval(self._soc_temp_c, active_detection=active_det)
                    wait_rem = min_interval - (now_mono - last_infer_ts)
                    if wait_rem > 0.005:
                        self._stop_event.wait(timeout=min(0.05, wait_rem))
                        continue

                    item = reader.pop_latest_frame(timeout=0.5)
                    if item is None:
                        continue
                    last_infer_ts = time.monotonic()
                    (
                        b64_data,
                        rx_ts,
                        yolo_items,
                        last_yolo_ts,
                        yolo_interval_ms,
                        rx_yolo_packets,
                        dropped,
                    ) = item
                    self._dropped_frames = dropped

                    raw = base64.b64decode(b64_data)
                    arr = np.frombuffer(raw, dtype=np.uint8)
                    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                    if bgr is None:
                        continue
                    actual_h, actual_w = bgr.shape[:2]
                    self._active_frame_w, self._active_frame_h = actual_w, actual_h

                    orient = self.get_orientation()
                    if orient != "none":
                        bgr = transform_frame(bgr, orient)

                    if ax_detector is not None and not ax_disabled:
                        dets, inf_ms = ax_detector.detect(bgr)
                        self._yolo_packets += 1
                    else:
                        self._yolo_packets = rx_yolo_packets
                        if yolo_items and (time.monotonic() - last_yolo_ts) <= 1.5:
                            dets = self._parse_yolo_boxes(yolo_items, actual_w, actual_h)
                            if orient != "none":
                                dets = transform_detections(dets, orient)
                        else:
                            dets = []
                        inf_ms = min(yolo_interval_ms, 500.0)

                    if filter_living_detections(dets):
                        last_living_ts = time.monotonic()

                    # Fast exact perceptual luma on 1/64th subsampled slice (~0.02 ms on Cortex-A53)
                    luma = float(np.mean(cv2.cvtColor(bgr[::8, ::8], cv2.COLOR_BGR2GRAY)))
                    pkt = FramePacket(
                        frame=bgr,
                        detections=dets,
                        timestamp=rx_ts or time.time(),
                        inference_ms=inf_ms,
                        ambient_luma=luma,
                        night_mode=luma < 65.0,
                        raw_jpeg=raw if orient == "none" else None,
                    )
                    with self._frame_lock:
                        self._latest_packet = pkt
                        self._frame_ready.set()

                # Stop reader before graceful session teardown
                reader.stop()
                self._active_reader = None
                for wid, rid in ((self._yolo_work_id, "yolo_exit"), (self._camera_work_id, "camera_exit")):
                    if wid:
                        try:
                            self._send_json(sock, {"request_id": rid, "work_id": wid, "action": "exit"})
                        except OSError:
                            pass

            except Exception as exc:
                self._connected = False
                self._last_error = str(exc)
                logger.warning("StackFlow connection interrupted (%s); retrying in 2s...", exc)
                time.sleep(2.0)
            finally:
                self._connected = False
                if reader is not None:
                    reader.stop()
                self._active_reader = None
                if sock:
                    try:
                        sock.close()
                    except OSError:
                        pass

    @staticmethod
    def _parse_yolo_boxes(items: list[dict[str, Any]], width: int, height: int) -> list[Detection]:
        dets: list[Detection] = []
        w = max(1.0, float(width))
        h = max(1.0, float(height))
        for item in items:
            bbox = item.get("bbox") or []
            if len(bbox) != 4:
                continue
            x1, y1, x2, y2 = [float(v) for v in bbox]
            # Handle either pixel coordinates or already-normalized [0..1]
            if max(x2, y2) > 1.5:
                x1, x2 = x1 / w, x2 / w
                y1, y2 = y1 / h, y2 / h
            dets.append(
                Detection(
                    label=str(item.get("class", "")).lower(),
                    confidence=float(item.get("confidence", 0.0)),
                    x1=max(0.0, min(1.0, x1)),
                    y1=max(0.0, min(1.0, y1)),
                    x2=max(0.0, min(1.0, x2)),
                    y2=max(0.0, min(1.0, y2)),
                )
            )
        return dets

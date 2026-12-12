"""Main real-time pipeline orchestrating camera, zones, hiss audio, clips, and telemetry."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np

from .audio import HissAudioPlayer
from .backends import DemoBackend, FramePacket, StackFlowBackend, VisionBackend, WebcamBackend
from .backends.base import read_soc_temp_c
from .backends.stackflow import probe_stackflow
from .config import ConfigStore, Zone
from .database import EventDatabase
from .deterrent import DeterrentController, DeterrentState
from .geometry import ANIMAL_LABELS, Detection, evaluate_zones, filter_living_detections
from .recorder import ClipRecorder
from .webhook import WebhookNotifier
from .wifi import WiFiSignalMonitor

logger = logging.getLogger(__name__)


def _apply_low_light_boost(bgr: np.ndarray) -> np.ndarray:
    """Gentle CLAHE luminance boost for dark webcam/USB scenes without blowing highlights."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    boosted_l = clahe.apply(l_ch)
    merged = cv2.merge((boosted_l, a_ch, b_ch))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def _hex_to_bgr(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return (11, 158, 245)  # amber fallback
    r = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    b = int(cleaned[4:6], 16)
    return (b, g, r)


def annotate_clip_frame(
    frame: np.ndarray,
    zones: list[Zone],
    detections: list[Detection],
    matched_ids: set[int],
    state: DeterrentState,
    night_mode: bool,
) -> np.ndarray:
    """Draw timestamp, zone outlines, and cat bounding boxes onto recorded clip frames."""
    out = frame.copy()
    h, w = out.shape[:2]

    # Subtle zone outlines on recorded clips
    for z in zones:
        if not z.enabled or len(z.points) < 3:
            continue
        pts = np.array([[int(p.x * w), int(p.y * h)] for p in z.points], dtype=np.int32)
        color = (120, 130, 145) if z.kind == "exclude" else _hex_to_bgr(z.color)
        cv2.polylines(out, [pts], True, color, 2, cv2.LINE_AA)

    for idx, det in enumerate(detections):
        x1, y1 = int(det.x1 * w), int(det.y1 * h)
        x2, y2 = int(det.x2 * w), int(det.y2 * h)
        is_hit = idx in matched_ids
        col = (68, 68, 239) if is_hit else (129, 185, 16)  # coral-red on trigger, emerald otherwise
        cv2.rectangle(out, (x1, y1), (x2, y2), col, 2, cv2.LINE_AA)
        tag = f"{det.label} {int(det.confidence * 100)}%"
        cv2.rectangle(out, (x1, max(0, y1 - 20)), (min(w, x1 + len(tag) * 8 + 10), y1), col, -1)
        cv2.putText(out, tag, (x1 + 4, max(14, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

    # Top timestamp + status pill
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mode_tag = "NIGHT" if night_mode else "DAY"
    status_tag = f"{stamp}  |  {mode_tag}  |  {state.value.upper()}"
    cv2.rectangle(out, (0, 0), (w, 26), (14, 18, 24), -1)
    text_col = (90, 105, 255) if state == DeterrentState.DETERRING else (220, 228, 236)
    cv2.putText(out, status_tag, (10, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.48, text_col, 1, cv2.LINE_AA)
    return out


class CatGuardEngine:
    """Thread-safe real-time engine driving detection, deterrence, clips, and live UI."""

    def __init__(
        self,
        *,
        data_dir: Path,
        mode: str = "auto",
        camera_source: str | int = 0,
        stackflow_host: str = "127.0.0.1",
        stackflow_port: int = 10001,
        stackflow_device: str = "axera_single_sc850sl",
        stackflow_model: str = "yolo11n-npu1",
        stackflow_axmodel: str | None = None,
        webcam_model: str = "yolo11n.pt",
        alsa_device: str | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.config_store = ConfigStore(self.data_dir)
        self.db = EventDatabase(self.data_dir / "catguard.db")
        self.audio = HissAudioPlayer(
            self.data_dir / "sounds",
            alsa_device=alsa_device,
            on_play=self._on_audio_played,
        )
        self.recorder = ClipRecorder(
            self.data_dir / "clips",
            target_fps=12.0,
            on_clip_saved=self._on_clip_saved,
        )
        self.webhook = WebhookNotifier()
        self.wifi = WiFiSignalMonitor(refresh_interval_s=5.0)
        self.controller = DeterrentController()
        self.backend: VisionBackend = self._create_backend(
            mode=mode,
            camera_source=camera_source,
            stackflow_host=stackflow_host,
            stackflow_port=stackflow_port,
            stackflow_device=stackflow_device,
            stackflow_model=stackflow_model,
            stackflow_axmodel=stackflow_axmodel,
            webcam_model=webcam_model,
        )
        self.backend.set_orientation_getter(lambda: self.config_store.get_settings().camera_orientation)

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._jpeg_lock = threading.Lock()
        self._latest_jpeg: bytes | None = None
        self._frame_cond = threading.Condition(self._jpeg_lock)
        self._frame_seq = 0

        # Telemetry state
        self._telemetry_lock = threading.Lock()
        self._telemetry_cond = threading.Condition(self._telemetry_lock)
        self._telemetry_seq = 0
        self._fps_times: deque[float] = deque(maxlen=30)
        self._active_event_id: int | None = None
        self._active_zone_id: str | None = None
        self._active_zone_name: str | None = None
        self._last_hiss_seq = 0
        self._last_hiss_profile = "compressed_air"
        self._last_hiss_volume = 0.85
        self._last_hiss_ts = 0.0
        self._last_event_update_seq = 0
        self._last_temp_ts = 0.0
        self._cached_soc_temp_c: float | None = read_soc_temp_c()
        init_settings = self.config_store.get_settings()
        self._telemetry: dict[str, Any] = {
            "state": DeterrentState.IDLE.value,
            "armed": init_settings.armed,
            "fps": 0.0,
            "inference_ms": 0.0,
            "ambient_luma": 0.0,
            "night_mode": False,
            "recording": False,
            "active_zone": None,
            "detections": [],
            "camera_orientation": init_settings.camera_orientation,
            "wifi": self.wifi.get_snapshot(),
            "soc_temp_c": self._cached_soc_temp_c,
            "hiss_seq": 0,
            "hiss_profile": "compressed_air",
            "hiss_volume": 0.85,
            "event_seq": 0,
            "backend": self.backend.name,
        }
        self._ws_listeners: list[Callable[[dict[str, Any]], None]] = []

    def _create_backend(
        self,
        *,
        mode: str,
        camera_source: str | int,
        stackflow_host: str,
        stackflow_port: int,
        stackflow_device: str,
        stackflow_model: str,
        stackflow_axmodel: str | None,
        webcam_model: str,
    ) -> VisionBackend:
        req = mode.lower().strip()
        if req == "auto":
            if probe_stackflow(stackflow_host, stackflow_port):
                logger.info("Auto-detected M5Stack LLM630 StackFlow service on %s:%s", stackflow_host, stackflow_port)
                req = "stackflow"
            else:
                # Check if a local V4L2/webcam device opens cleanly
                cap = cv2.VideoCapture(int(camera_source) if str(camera_source).isdigit() else camera_source)
                if cap.isOpened():
                    cap.release()
                    logger.info("Auto-detected local camera source: %s", camera_source)
                    req = "webcam"
                else:
                    cap.release()
                    logger.info("No hardware camera detected; starting in interactive Demo Mode")
                    req = "demo"

        if req == "stackflow":
            return StackFlowBackend(
                host=stackflow_host,
                port=stackflow_port,
                device=stackflow_device,
                model=stackflow_model,
                axmodel_path=stackflow_axmodel,
                models_dir=self.data_dir / "models",
            )
        if req == "webcam":
            return WebcamBackend(source=camera_source, model_name=webcam_model)
        return DemoBackend()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self.backend.start()
        self._thread = threading.Thread(target=self._loop, name="catguard-engine", daemon=True)
        self._thread.start()
        logger.info("CatGuard engine started using '%s' backend", self.backend.name)

    def stop(self) -> None:
        self._stop_event.set()
        with self._frame_cond:
            self._frame_cond.notify_all()
        with self._telemetry_cond:
            self._telemetry_cond.notify_all()
        if self._thread:
            self._thread.join(timeout=4.0)
            self._thread = None
        if self._active_event_id is not None:
            now_mono = time.monotonic()
            now_wall = time.time()
            outcome = self.controller._abort_if_deterring(now_mono, now_wall, DeterrentState.IDLE)
            if outcome.event_ended:
                self._complete_active_event(
                    outcome,
                    self.config_store.get_settings(),
                    night_mode=bool(self._telemetry.get("night_mode", False)),
                    sync_webhook=True,
                )
        self.recorder.force_finalize()
        self.audio.stop()
        self.webhook.stop()
        self.backend.stop()

    def _on_audio_played(self, profile: str, volume: float) -> None:
        with self._telemetry_cond:
            self._last_hiss_seq += 1
            self._last_hiss_profile = profile
            self._last_hiss_volume = volume
            self._last_hiss_ts = time.time()
            self._telemetry_seq += 1
            self._telemetry_cond.notify_all()
        self.backend.notify_hiss()

    def _on_clip_saved(self, event_id: int, clip_filename: str | None, thumb_filename: str | None) -> None:
        self.db.attach_clip(event_id, clip_filename, thumb_filename)
        settings = self.config_store.get_settings()
        removed = self.db.prune_old_clips(settings.max_clips_retained)
        for old_clip, old_thumb in removed:
            self.recorder.delete_files(old_clip, old_thumb)
        with self._telemetry_cond:
            self._last_event_update_seq += 1
            self._telemetry_seq += 1
            self._telemetry_cond.notify_all()

    def trigger_test_hiss(self, profile: str | None = None) -> dict[str, Any]:
        settings = self.config_store.get_settings()
        chosen = profile or settings.hiss_profile
        played_profile = self.audio.play(profile=chosen, volume=settings.hiss_volume)
        return {"played": True, "profile": played_profile, "volume": settings.hiss_volume}

    def trigger_test_webhook(self, url: str | None = None, bearer_token: str | None = None) -> dict[str, Any]:
        settings = self.config_store.get_settings()
        target_url = (url if url is not None else settings.webhook_url).strip()
        token = bearer_token if bearer_token is not None else settings.webhook_bearer_token
        return self.webhook.send_sync(
            target_url,
            {
                "event": "cat_detected",
                "test": True,
                "event_id": 0,
                "zone_id": "test",
                "zone_name": "Test Trigger",
                "confidence": 0.99,
                "night_mode": False,
                "hiss_bursts": 1,
            },
            bearer_token=token,
        )

    def get_latest_jpeg(self, last_seq: int = -1, timeout: float = 1.0) -> tuple[bytes | None, int]:
        with self._frame_cond:
            if self._frame_seq == last_seq:
                self._frame_cond.wait(timeout=timeout)
            return self._latest_jpeg, self._frame_seq

    def get_latest_jpeg_nowait(self, last_seq: int = -1) -> tuple[bytes | None, int]:
        """Return (jpeg_bytes, seq) immediately if newer than `last_seq`, else (None, seq)."""
        with self._jpeg_lock:
            if self._frame_seq == last_seq or self._latest_jpeg is None:
                return None, self._frame_seq
            return self._latest_jpeg, self._frame_seq

    def _snapshot_telemetry_locked(self) -> dict[str, Any]:
        snap = dict(self._telemetry)
        snap["hiss_seq"] = self._last_hiss_seq
        snap["hiss_profile"] = self._last_hiss_profile
        snap["hiss_volume"] = self._last_hiss_volume
        snap["event_seq"] = self._last_event_update_seq
        return snap

    def get_telemetry(self) -> dict[str, Any]:
        with self._telemetry_cond:
            return self._snapshot_telemetry_locked()

    def get_telemetry_nowait(self, last_seq: int = -1) -> tuple[dict[str, Any] | None, int]:
        """Return (telemetry, seq) immediately if newer than `last_seq`, else (None, seq)."""
        with self._telemetry_cond:
            if self._telemetry_seq == last_seq:
                return None, self._telemetry_seq
            return self._snapshot_telemetry_locked(), self._telemetry_seq

    def wait_telemetry(self, last_seq: int = -1, timeout: float = 0.25) -> tuple[dict[str, Any], int]:
        """Block until a newer telemetry snapshot is available or `timeout` expires."""
        with self._telemetry_cond:
            if self._telemetry_seq == last_seq:
                self._telemetry_cond.wait(timeout=timeout)
            return self._snapshot_telemetry_locked(), self._telemetry_seq

    def notify_settings_changed(self) -> None:
        """Immediately reflect settings changes (e.g. camera_orientation, armed) in telemetry."""
        settings = self.config_store.get_settings()
        with self._telemetry_cond:
            self._telemetry["armed"] = settings.armed
            self._telemetry["camera_orientation"] = settings.camera_orientation
            self._telemetry_seq += 1
            self._telemetry_cond.notify_all()

    def get_status(self) -> dict[str, Any]:
        settings = self.config_store.get_settings()
        return {
            "telemetry": self.get_telemetry(),
            "hardware": self.backend.info(),
            "wifi": self.wifi.get_snapshot(),
            "audio": {
                "backend": self.audio.backend_name,
                "has_custom_sound": self.audio.has_custom_sound(),
            },
            "webhook": {
                "enabled": settings.webhook_enabled,
                "configured": bool(settings.webhook_url.strip()),
                "last_result": self.webhook.last_status(),
            },
            "storage": {
                "clips_mb": self.recorder.storage_usage_mb(),
                "data_dir": str(self.data_dir),
            },
            "armed": settings.armed,
            "is_demo": isinstance(self.backend, DemoBackend),
        }

    def _complete_active_event(
        self,
        outcome: Any,
        settings: Any,
        *,
        night_mode: bool,
        sync_webhook: bool = False,
    ) -> None:
        if self._active_event_id is None:
            return
        ended_event_id = self._active_event_id
        zone_id = self._active_zone_id
        zone_name = self._active_zone_name
        self.db.finish_event(
            ended_event_id,
            ended_at=outcome.event_ended_wall,
            duration_s=outcome.duration_s,
            max_confidence=outcome.max_confidence,
            hiss_bursts=outcome.hiss_bursts,
            deterred=outcome.deterred,
        )
        self.recorder.mark_event_ended(post_roll_s=settings.post_roll_s)
        logger.info(
            "Event #%s cleared (zone=%s, duration=%.1fs, deterred=%s, webhook_on_clear=%s)",
            ended_event_id,
            zone_name,
            outcome.duration_s,
            outcome.deterred,
            bool(settings.webhook_enabled and settings.webhook_on_clear and settings.webhook_url.strip()),
        )
        if settings.webhook_enabled and settings.webhook_on_clear and settings.webhook_url.strip():
            payload = {
                "event": "cat_cleared",
                "event_id": ended_event_id,
                "zone_id": zone_id,
                "zone_name": zone_name,
                "duration_s": round(outcome.duration_s, 2),
                "confidence": round(outcome.max_confidence, 3),
                "hiss_bursts": outcome.hiss_bursts,
                "deterred": outcome.deterred,
                "night_mode": night_mode,
            }
            if sync_webhook:
                try:
                    self.webhook.send_sync(
                        settings.webhook_url,
                        payload,
                        bearer_token=settings.webhook_bearer_token,
                    )
                except Exception as exc:
                    logger.warning("Shutdown cat_cleared webhook failed: %s", exc)
            else:
                self.webhook.send_async(
                    settings.webhook_url,
                    payload,
                    bearer_token=settings.webhook_bearer_token,
                )
        self._active_event_id = None
        self._active_zone_id = None
        self._active_zone_name = None
        with self._telemetry_cond:
            self._telemetry["state"] = outcome.state.value
            self._telemetry["active_zone"] = None
            self._last_event_update_seq += 1
            self._telemetry_seq += 1
            self._telemetry_cond.notify_all()

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            pkt: FramePacket | None = self.backend.read()
            if pkt is None:
                # Even if camera stalls/reconnects mid-event, let leave_grace_s expire and emit cat_cleared
                if self.controller.state == DeterrentState.DETERRING and self._active_event_id is not None:
                    settings = self.config_store.get_settings()
                    outcome = self.controller.step(
                        [],
                        settings,
                        now_mono=time.monotonic(),
                        now_wall=time.time(),
                    )
                    if outcome.event_ended:
                        self._complete_active_event(
                            outcome,
                            settings,
                            night_mode=bool(self._telemetry.get("night_mode", False)),
                        )
                continue

            now_mono = time.monotonic()
            self._fps_times.append(now_mono)
            fps = 0.0
            if len(self._fps_times) >= 2:
                span = self._fps_times[-1] - self._fps_times[0]
                if span > 0:
                    fps = (len(self._fps_times) - 1) / span

            cfg = self.config_store.get()
            settings = cfg.settings
            zones = cfg.zones

            frame = pkt.frame
            frame_modified = False
            # Apply gentle software low-light boost in webcam mode when dark
            if settings.low_light_boost and pkt.night_mode and self.backend.name == "webcam":
                frame = _apply_low_light_boost(frame)
                frame_modified = True

            max_person_height: float | None = None
            if settings.target_classes == "cat":
                target_labels: tuple[str, ...] = ("cat",)
            elif settings.target_classes == "animals":
                target_labels = ANIMAL_LABELS
            elif settings.target_classes == "animals_and_small_person":
                target_labels = ANIMAL_LABELS + ("person",)
                max_person_height = 0.40
            else:
                target_labels = ANIMAL_LABELS + ("person",)

            visible_detections = filter_living_detections(pkt.detections)

            matches = evaluate_zones(
                visible_detections,
                zones,
                confidence_threshold=settings.confidence_threshold,
                trigger_mode=settings.trigger_mode,
                overlap_threshold=settings.overlap_threshold,
                target_labels=target_labels,
                max_person_height=max_person_height,
            )

            outcome = self.controller.step(matches, settings, now_mono=now_mono, now_wall=pkt.timestamp)

            if outcome.trigger_hiss:
                self.audio.play(profile=settings.hiss_profile, volume=settings.hiss_volume)

            matched_dets = {id(det) for det, _ in matches}
            matched_indices = {i for i, d in enumerate(visible_detections) if id(d) in matched_dets}

            # Publish compact camera JPEG immediately (reuse hardware JPEG when unmodified and <= 28 KB;
            # re-encoding oversized JPEGs at Q=62 cuts 2.4 GHz ESP32-C6 Wi-Fi bandwidth by 3-4x!)
            jpeg_bytes: bytes | None = None
            if pkt.raw_jpeg is not None and not frame_modified and len(pkt.raw_jpeg) <= 28_000:
                jpeg_bytes = pkt.raw_jpeg
            else:
                ok, jpg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 62])
                if ok:
                    jpeg_bytes = jpg.tobytes()

            if jpeg_bytes is not None:
                with self._frame_cond:
                    self._latest_jpeg = jpeg_bytes
                    self._frame_seq += 1
                    self._frame_cond.notify_all()

            # Push live telemetry in lockstep with the published JPEG frame (0 ms polling lag)
            det_dicts = []
            for idx, d in enumerate(visible_detections):
                item = d.to_dict()
                item["triggered"] = idx in matched_indices
                det_dicts.append(item)

            is_recording_now = self.recorder.is_recording or (
                outcome.event_started and outcome.active_zone is not None and settings.record_clips
            )
            wifi_snap = self.wifi.get_snapshot()
            if now_mono - self._last_temp_ts >= 3.0:
                self._cached_soc_temp_c = read_soc_temp_c()
                self._last_temp_ts = now_mono
            with self._telemetry_cond:
                self._telemetry = {
                    "state": outcome.state.value,
                    "armed": settings.armed,
                    "fps": round(fps, 1),
                    "inference_ms": round(pkt.inference_ms, 1),
                    "ambient_luma": round(pkt.ambient_luma, 1),
                    "night_mode": pkt.night_mode,
                    "recording": is_recording_now,
                    "active_zone": outcome.active_zone.name if outcome.active_zone else None,
                    "detections": det_dicts,
                    "camera_orientation": settings.camera_orientation,
                    "wifi": wifi_snap,
                    "soc_temp_c": self._cached_soc_temp_c,
                    "hiss_seq": self._last_hiss_seq,
                    "hiss_profile": self._last_hiss_profile,
                    "hiss_volume": self._last_hiss_volume,
                    "event_seq": self._last_event_update_seq,
                    "backend": self.backend.name,
                }
                self._telemetry_seq += 1
                self._telemetry_cond.notify_all()

            # Only render annotated clip frames when recording/pre-roll actually needs this frame
            need_clip_frame = (settings.record_clips or self.recorder.is_recording) and (
                outcome.event_started or self.recorder.should_accept_frame(now_mono)
            )
            clip_frame: np.ndarray | None = None
            if need_clip_frame:
                clip_frame = annotate_clip_frame(
                    frame,
                    zones=zones,
                    detections=visible_detections,
                    matched_ids=matched_indices,
                    state=outcome.state,
                    night_mode=pkt.night_mode,
                )

            if outcome.event_started and outcome.active_zone is not None:
                self._active_zone_id = outcome.active_zone.id
                self._active_zone_name = outcome.active_zone.name
                self._active_event_id = self.db.create_event(
                    started_at=outcome.event_started_wall,
                    zone_id=outcome.active_zone.id,
                    zone_name=outcome.active_zone.name,
                    max_confidence=outcome.max_confidence,
                    night_mode=pkt.night_mode,
                )
                with self._telemetry_cond:
                    self._last_event_update_seq += 1
                    self._telemetry_seq += 1
                    self._telemetry_cond.notify_all()
                if settings.record_clips:
                    self.recorder.start_clip(
                        event_id=self._active_event_id,
                        max_clip_s=settings.max_clip_s,
                        thumb_frame=clip_frame if clip_frame is not None else frame,
                    )
                logger.info(
                    "Event #%s started (zone=%s, conf=%.2f, webhook=%s)",
                    self._active_event_id,
                    outcome.active_zone.name,
                    outcome.max_confidence,
                    bool(settings.webhook_enabled and settings.webhook_url.strip()),
                )
                if settings.webhook_enabled and settings.webhook_url.strip():
                    self.webhook.send_async(
                        settings.webhook_url,
                        {
                            "event": "cat_detected",
                            "event_id": self._active_event_id,
                            "zone_id": outcome.active_zone.id,
                            "zone_name": outcome.active_zone.name,
                            "confidence": round(outcome.max_confidence, 3),
                            "night_mode": pkt.night_mode,
                            "hiss_bursts": outcome.hiss_bursts,
                        },
                        bearer_token=settings.webhook_bearer_token,
                    )

            if outcome.event_ended and self._active_event_id is not None:
                self._complete_active_event(outcome, settings, night_mode=pkt.night_mode)

            if clip_frame is not None:
                self.recorder.push_frame(
                    clip_frame,
                    pre_roll_s=settings.pre_roll_s,
                    ts=now_mono,
                    copy_frame=False,
                )

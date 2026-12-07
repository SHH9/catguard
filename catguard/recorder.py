"""Rolling pre-roll / post-roll clip recorder producing browser-playable H.264 MP4s."""

from __future__ import annotations

import logging
import shutil
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class BufferedFrame:
    ts: float
    frame: np.ndarray


class ClipRecorder:
    """Maintains a rolling RAM pre-roll buffer and saves MP4 clips asynchronously."""

    def __init__(
        self,
        clips_dir: Path,
        target_fps: float = 12.0,
        on_clip_saved: Callable[[int, str | None, str | None], None] | None = None,
    ) -> None:
        self.clips_dir = Path(clips_dir)
        self.clips_dir.mkdir(parents=True, exist_ok=True)
        self.target_fps = max(4.0, float(target_fps))
        self.on_clip_saved = on_clip_saved

        self._lock = threading.Lock()
        self._preroll: deque[BufferedFrame] = deque(maxlen=180)
        self._last_sample_ts = 0.0

        # Active recording state
        self._recording = False
        self._event_id: int | None = None
        self._clip_frames: list[np.ndarray] = []
        self._thumb_frame: np.ndarray | None = None
        self._record_started_ts = 0.0
        self._post_roll_until: float | None = None
        self._max_clip_s = 25.0

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._recording

    def should_accept_frame(self, ts: float | None = None) -> bool:
        """Return True if a frame at timestamp `ts` would be sampled (not throttled)."""
        now = ts if ts is not None else time.monotonic()
        min_interval = 1.0 / self.target_fps
        with self._lock:
            return (now - self._last_sample_ts) >= min_interval * 0.85

    def push_frame(
        self,
        frame: np.ndarray,
        pre_roll_s: float = 3.0,
        ts: float | None = None,
        *,
        copy_frame: bool = True,
    ) -> None:
        """Feed every annotated frame; internally throttled to `target_fps`."""
        now = ts if ts is not None else time.monotonic()
        min_interval = 1.0 / self.target_fps
        with self._lock:
            if now - self._last_sample_ts < min_interval * 0.85:
                return
            self._last_sample_ts = now
            stored = frame.copy() if copy_frame else frame

            max_pre_frames = max(6, int(pre_roll_s * self.target_fps))
            if self._preroll.maxlen != max_pre_frames:
                self._preroll = deque(self._preroll, maxlen=max_pre_frames)
            self._preroll.append(BufferedFrame(ts=now, frame=stored))

            if not self._recording:
                return

            self._clip_frames.append(stored)
            if self._thumb_frame is None:
                self._thumb_frame = stored

            elapsed = now - self._record_started_ts
            should_finish = elapsed >= self._max_clip_s or (
                self._post_roll_until is not None and now >= self._post_roll_until
            )
            if should_finish:
                self._finalize_locked()

    def start_clip(self, event_id: int, max_clip_s: float = 25.0, thumb_frame: np.ndarray | None = None) -> None:
        """Begin recording an event clip seeded with the rolling pre-roll buffer."""
        with self._lock:
            if self._recording:
                return
            self._recording = True
            self._event_id = event_id
            self._max_clip_s = max(5.0, float(max_clip_s))
            self._record_started_ts = time.monotonic()
            self._post_roll_until = None
            self._clip_frames = [bf.frame for bf in self._preroll]
            self._thumb_frame = thumb_frame.copy() if thumb_frame is not None else (
                self._clip_frames[-1] if self._clip_frames else None
            )

    def mark_event_ended(self, post_roll_s: float = 3.0) -> None:
        """Continue recording for `post_roll_s` seconds to capture the cat fleeing."""
        with self._lock:
            if not self._recording:
                return
            if self._post_roll_until is None:
                self._post_roll_until = time.monotonic() + max(0.5, float(post_roll_s))

    def force_finalize(self) -> None:
        with self._lock:
            if self._recording:
                self._finalize_locked()

    def _finalize_locked(self) -> None:
        event_id = self._event_id
        frames = self._clip_frames
        thumb = self._thumb_frame
        self._recording = False
        self._event_id = None
        self._clip_frames = []
        self._thumb_frame = None
        self._post_roll_until = None

        if event_id is None or not frames:
            return

        threading.Thread(
            target=self._encode_worker,
            args=(event_id, frames, thumb),
            name=f"catguard-encode-{event_id}",
            daemon=True,
        ).start()

    def _encode_worker(self, event_id: int, frames: list[np.ndarray], thumb: np.ndarray | None) -> None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        clip_name = f"event_{event_id}_{stamp}.mp4"
        thumb_name = f"event_{event_id}_{stamp}.jpg"
        clip_path = self.clips_dir / clip_name
        thumb_path = self.clips_dir / thumb_name

        saved_thumb: str | None = None
        if thumb is not None:
            try:
                cv2.imwrite(str(thumb_path), thumb, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
                saved_thumb = thumb_name
            except Exception as exc:
                logger.warning("Failed to save thumbnail: %s", exc)

        saved_clip: str | None = None
        try:
            if self._encode_with_pyav(clip_path, frames, self.target_fps):
                saved_clip = clip_name
            elif self._encode_with_opencv(clip_path, frames, self.target_fps):
                saved_clip = clip_name
        except Exception as exc:
            logger.exception("Clip encoding failed for event %s: %s", event_id, exc)

        if self.on_clip_saved:
            try:
                self.on_clip_saved(event_id, saved_clip, saved_thumb)
            except Exception:
                logger.exception("on_clip_saved callback failed")

    @staticmethod
    def _encode_with_pyav(path: Path, frames: list[np.ndarray], fps: float) -> bool:
        """Encode browser-compatible H.264 MP4 (yuv420p + faststart) via PyAV."""
        try:
            import av
        except ImportError:
            return False

        h, w = frames[0].shape[:2]
        # H.264 requires even dimensions
        out_w = w - (w % 2)
        out_h = h - (h % 2)
        fps_int = max(4, int(round(fps)))

        try:
            container = av.open(str(path), mode="w", options={"movflags": "faststart"})
            stream = container.add_stream("libx264", rate=fps_int)
            stream.width = out_w
            stream.height = out_h
            stream.pix_fmt = "yuv420p"
            stream.options = {"preset": "ultrafast", "crf": "25", "tune": "zerolatency"}

            for bgr in frames:
                if bgr.shape[1] != out_w or bgr.shape[0] != out_h:
                    bgr = cv2.resize(bgr, (out_w, out_h))
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
                for packet in stream.encode(vf):
                    container.mux(packet)

            for packet in stream.encode():
                container.mux(packet)
            container.close()
            return path.exists() and path.stat().st_size > 100
        except Exception as exc:
            logger.warning("PyAV libx264 encode failed (%s), falling back to OpenCV", exc)
            path.unlink(missing_ok=True)
            return False

    @staticmethod
    def _encode_with_opencv(path: Path, frames: list[np.ndarray], fps: float) -> bool:
        h, w = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        raw_path = path.with_suffix(".raw.mp4")
        writer = cv2.VideoWriter(str(raw_path), fourcc, fps, (w, h))
        if not writer.isOpened():
            return False
        for f in frames:
            if f.shape[1] != w or f.shape[0] != h:
                f = cv2.resize(f, (w, h))
            writer.write(f)
        writer.release()

        # Transcode to H.264 if ffmpeg CLI is available so HTML5 <video> plays everywhere
        if shutil.which("ffmpeg"):
            try:
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-i",
                        str(raw_path),
                        "-c:v",
                        "libx264",
                        "-pix_fmt",
                        "yuv420p",
                        "-movflags",
                        "+faststart",
                        "-preset",
                        "ultrafast",
                        str(path),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                    timeout=30,
                )
                raw_path.unlink(missing_ok=True)
                return path.exists()
            except Exception:
                pass

        raw_path.replace(path)
        return path.exists()

    def delete_files(self, clip_filename: str | None, thumb_filename: str | None) -> None:
        for name in (clip_filename, thumb_filename):
            if not name:
                continue
            target = (self.clips_dir / Path(name).name).resolve()
            if target.parent == self.clips_dir.resolve() and target.exists():
                try:
                    target.unlink()
                except Exception:
                    pass

    def storage_usage_mb(self) -> float:
        total = 0
        for p in self.clips_dir.iterdir():
            if p.is_file():
                total += p.stat().st_size
        return round(total / (1024 * 1024), 2)

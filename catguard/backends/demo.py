"""Interactive low-light kitchen counter simulator backend for hardware-free testing."""

from __future__ import annotations

import math
import random
import threading
import time
from typing import Any

import cv2
import numpy as np

from ..geometry import Detection
from .base import FramePacket, VisionBackend


class DemoBackend(VisionBackend):
    """Generates a realistic low-light night-vision kitchen counter scene with a reactive cat."""

    name = "demo"

    def __init__(self, width: int = 640, height: int = 360, fps: float = 15.0) -> None:
        self.width = width
        self.height = height
        self.fps = fps

        self._lock = threading.Lock()
        self._running = False
        self._night_vision = True
        self._auto_patrol = False
        self._next_patrol_ts = time.monotonic() + 8.0

        # Simulated cat state in normalized coords
        self._cat_active = False
        self._cat_x = 0.50
        self._cat_y = 0.67
        self._cat_vx = 0.0
        self._cat_vy = 0.0
        self._cat_fleeing = False
        self._cat_flee_dir = 1.0
        self._cat_spawn_ts = 0.0
        self._hiss_flash_until = 0.0
        self._frame_idx = 0

        self._bg_day = self._build_kitchen_scene(night=False)
        self._bg_night = self._build_kitchen_scene(night=True)

    def start(self) -> None:
        self._running = True

    def stop(self) -> None:
        self._running = False

    def info(self) -> dict[str, Any]:
        with self._lock:
            return {
                "backend": self.name,
                "hardware": "Simulated M5Stack LLM630 + SC850SL AI-ISP (Demo Mode)",
                "night_vision": self._night_vision,
                "auto_patrol": self._auto_patrol,
                "cat_present": self._cat_active,
            }

    # -- Interactive simulator controls ---------------------------------------------------

    def spawn_cat(self, x: float | None = None, y: float | None = None) -> dict[str, Any]:
        with self._lock:
            self._cat_active = True
            self._cat_fleeing = False
            self._cat_x = float(x) if x is not None else random.uniform(0.28, 0.72)
            self._cat_y = float(y) if y is not None else random.uniform(0.60, 0.73)
            self._cat_vx = random.uniform(-0.025, 0.025)
            self._cat_vy = 0.0
            self._cat_spawn_ts = time.monotonic()
            return {"cat_present": True, "x": self._cat_x, "y": self._cat_y}

    def move_cat(self, x: float, y: float) -> dict[str, Any]:
        with self._lock:
            self._cat_active = True
            self._cat_fleeing = False
            self._cat_x = max(0.08, min(0.92, float(x)))
            self._cat_y = max(0.18, min(0.92, float(y)))
            self._cat_vx = 0.0
            self._cat_vy = 0.0
            return {"cat_present": True, "x": self._cat_x, "y": self._cat_y}

    def clear_cat(self) -> dict[str, Any]:
        with self._lock:
            self._cat_active = False
            self._cat_fleeing = False
            return {"cat_present": False}

    def set_options(self, *, night_vision: bool | None = None, auto_patrol: bool | None = None) -> dict[str, Any]:
        with self._lock:
            if night_vision is not None:
                self._night_vision = bool(night_vision)
            if auto_patrol is not None:
                self._auto_patrol = bool(auto_patrol)
                if self._auto_patrol:
                    self._next_patrol_ts = time.monotonic() + 3.0
            return {
                "night_vision": self._night_vision,
                "auto_patrol": self._auto_patrol,
            }

    def notify_hiss(self) -> None:
        """Make the simulated cat startle and leap off the counter after a brief reaction."""
        with self._lock:
            now = time.monotonic()
            self._hiss_flash_until = now + 0.45
            if self._cat_active and not self._cat_fleeing:
                # Startle quickly (within ~0.6–1.4s of hiss)
                self._cat_fleeing = True
                self._cat_flee_dir = -1.0 if self._cat_x < 0.5 else 1.0
                self._cat_vx = self._cat_flee_dir * random.uniform(0.24, 0.34)
                self._cat_vy = random.uniform(0.12, 0.20)

    # -- Frame generator ------------------------------------------------------------------

    def read(self) -> FramePacket | None:
        if not self._running:
            return None
        time.sleep(1.0 / self.fps)

        now = time.monotonic()
        dt = 1.0 / self.fps

        with self._lock:
            self._frame_idx += 1
            if self._auto_patrol and not self._cat_active and now >= self._next_patrol_ts:
                self._cat_active = True
                self._cat_fleeing = False
                self._cat_x = random.uniform(0.26, 0.74)
                self._cat_y = random.uniform(0.61, 0.72)
                self._cat_vx = random.uniform(-0.03, 0.03)
                self._cat_vy = 0.0
                self._cat_spawn_ts = now

            if self._cat_active:
                self._cat_x += self._cat_vx * dt
                self._cat_y += self._cat_vy * dt
                if self._cat_fleeing:
                    self._cat_vy += 0.35 * dt  # leaping down off the counter
                    if self._cat_x < -0.05 or self._cat_x > 1.05 or self._cat_y > 1.06:
                        self._cat_active = False
                        self._cat_fleeing = False
                        self._next_patrol_ts = now + random.uniform(8.0, 14.0)
                else:
                    # Gentle prowling along the countertop
                    if self._cat_x < 0.18 or self._cat_x > 0.82:
                        self._cat_vx *= -1.0
                        self._cat_x = max(0.18, min(0.82, self._cat_x))

            night = self._night_vision
            cat_active = self._cat_active
            cx, cy = self._cat_x, self._cat_y
            fleeing = self._cat_fleeing
            flee_dir = self._cat_flee_dir
            hiss_flashing = now < self._hiss_flash_until
            frame_idx = self._frame_idx

        frame = (self._bg_night if night else self._bg_day).copy()

        # Subtle sensor grain (stronger in starlight low-light mode)
        sigma = 4.5 if night else 1.5
        noise = np.random.normal(0.0, sigma, frame.shape).astype(np.int16)
        frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        # Tiny hallway nightlight warm glow pulsing very softly in low-light mode
        if night:
            glow_x, glow_y = int(self.width * 0.90), int(self.height * 0.24)
            cv2.circle(frame, (glow_x, glow_y), 14, (45, 78, 108), -1)
            cv2.circle(frame, (glow_x, glow_y), 5, (110, 175, 220), -1)

        dets: list[Detection] = []
        if cat_active:
            bbox = self._draw_cat(frame, cx, cy, night=night, fleeing=fleeing, facing=flee_dir, tick=frame_idx)
            conf = 0.88 + 0.06 * math.sin(frame_idx * 0.3) - (0.04 if night else 0.0)
            dets.append(
                Detection(
                    label="cat",
                    confidence=max(0.72, min(0.97, conf)),
                    x1=bbox[0],
                    y1=bbox[1],
                    x2=bbox[2],
                    y2=bbox[3],
                )
            )

        if hiss_flashing:
            # Subtle acoustic wave indicator at top-left (simulates onboard speaker firing)
            cv2.putText(
                frame,
                "HISS ACTIVE",
                (14, self.height - 16),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (70, 90, 255),
                2,
                cv2.LINE_AA,
            )

        luma = float(np.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)))
        return FramePacket(
            frame=frame,
            detections=dets,
            timestamp=time.time(),
            inference_ms=random.uniform(38.0, 54.0),  # Mirrors AX630C YOLO11n-npu1 latency
            ambient_luma=luma,
            night_mode=night,
        )

    def _build_kitchen_scene(self, night: bool) -> np.ndarray:
        """Render a clean, believable kitchen countertop background."""
        w, h = self.width, self.height
        img = np.zeros((h, w, 3), dtype=np.uint8)

        if night:
            wall_top = np.array([28, 34, 40], dtype=np.float32)
            wall_bot = np.array([38, 46, 54], dtype=np.float32)
            tile_line = (46, 54, 62)
            counter_top = (56, 66, 76)
            counter_front = (34, 40, 46)
            cabinet = (26, 30, 36)
            appliance = (44, 52, 60)
        else:
            wall_top = np.array([158, 166, 174], dtype=np.float32)
            wall_bot = np.array([182, 188, 194], dtype=np.float32)
            tile_line = (145, 152, 160)
            counter_top = (196, 198, 200)
            counter_front = (132, 136, 140)
            cabinet = (92, 98, 104)
            appliance = (118, 124, 132)

        # Back wall gradient
        wall_h = int(h * 0.56)
        for y in range(wall_h):
            alpha = y / max(1, wall_h - 1)
            img[y, :] = (wall_top * (1 - alpha) + wall_bot * alpha).astype(np.uint8)

        # Subtle subway tile backsplash lines
        for y in range(int(h * 0.28), wall_h, 24):
            cv2.line(img, (0, y), (w, y), tile_line, 1)
            offset = 24 if ((y // 24) % 2 == 0) else 0
            for x in range(offset, w, 48):
                cv2.line(img, (x, y), (x, min(wall_h, y + 24)), tile_line, 1)

        # Upper cabinets
        cv2.rectangle(img, (0, 0), (w, int(h * 0.24)), cabinet, -1)
        for x in range(160, w, 160):
            cv2.line(img, (x, 0), (x, int(h * 0.24)), tile_line, 2)

        # Coffee maker & fruit bowl props on far edges
        cv2.rectangle(img, (24, int(h * 0.32)), (88, int(h * 0.56)), appliance, -1)
        cv2.rectangle(img, (34, int(h * 0.42)), (78, int(h * 0.54)), cabinet, -1)
        cv2.ellipse(img, (int(w * 0.87), int(h * 0.54)), (32, 14), 0, 0, 180, appliance, -1)

        # Countertop trapezoid (perspective surface)
        pts = np.array(
            [
                [int(w * 0.12), int(h * 0.54)],
                [int(w * 0.88), int(h * 0.54)],
                [int(w * 0.98), int(h * 0.82)],
                [int(w * 0.02), int(h * 0.82)],
            ],
            dtype=np.int32,
        )
        cv2.fillPoly(img, [pts], counter_top)
        cv2.polylines(img, [pts], True, tile_line, 1, cv2.LINE_AA)

        # Counter front lip & lower cabinets
        cv2.rectangle(img, (0, int(h * 0.82)), (w, int(h * 0.86)), counter_front, -1)
        cv2.rectangle(img, (0, int(h * 0.86)), (w, h), cabinet, -1)
        for x in range(140, w, 170):
            cv2.line(img, (x, int(h * 0.86)), (x, h), tile_line, 2)

        return img

    def _draw_cat(
        self,
        frame: np.ndarray,
        cx_norm: float,
        cy_norm: float,
        *,
        night: bool,
        fleeing: bool,
        facing: float,
        tick: int,
    ) -> tuple[float, float, float, float]:
        """Draw a stylized silhouette cat with glowing night-vision tapetum eyes."""
        w, h = self.width, self.height
        cx = int(cx_norm * w)
        cy = int(cy_norm * h)
        body_col = (72, 82, 92) if night else (58, 62, 70)
        stripe_col = (52, 60, 68) if night else (40, 44, 52)
        eye_col = (145, 245, 225) if night else (110, 210, 175)

        dir_sign = 1 if facing >= 0 else -1
        bob = int(math.sin(tick * 0.45) * (4 if fleeing else 1.5))
        cy += bob

        # Shadow under paws
        cv2.ellipse(frame, (cx, cy + 28), (44, 10), 0, 0, 360, (18, 22, 26) if night else (110, 114, 118), -1)

        # Curved tail
        tail_x = cx - dir_sign * 42
        tail_sway = int(math.sin(tick * 0.3) * 10)
        tail_pts = np.array(
            [
                [tail_x + dir_sign * 8, cy + 4],
                [tail_x - dir_sign * 10, cy - 16 + tail_sway // 2],
                [tail_x - dir_sign * 4, cy - 38 + tail_sway],
            ],
            dtype=np.int32,
        )
        cv2.polylines(frame, [tail_pts], False, body_col, 7, cv2.LINE_AA)

        # Torso
        cv2.ellipse(frame, (cx, cy + 2), (38, 22), 0, 0, 360, body_col, -1, cv2.LINE_AA)
        # Tabby stripes
        for sx in (-12, 0, 12):
            cv2.line(frame, (cx + sx, cy - 16), (cx + sx - 4, cy + 2), stripe_col, 3, cv2.LINE_AA)

        # Legs & paws
        leg_spread = 10 if fleeing else 0
        for lx in (-22 - leg_spread, -8, 10, 24 + leg_spread):
            cv2.line(frame, (cx + lx, cy + 12), (cx + lx, cy + 29), body_col, 7, cv2.LINE_AA)

        # Head
        hx = cx + dir_sign * 32
        hy = cy - 16
        cv2.circle(frame, (hx, hy), 18, body_col, -1, cv2.LINE_AA)

        # Pointed ears
        ear1 = np.array([[hx - 13, hy - 10], [hx - 17, hy - 30], [hx - 2, hy - 16]], dtype=np.int32)
        ear2 = np.array([[hx + 13, hy - 10], [hx + 17, hy - 30], [hx + 2, hy - 16]], dtype=np.int32)
        cv2.fillPoly(frame, [ear1, ear2], body_col)

        # Eyes (bright tapetum reflection in night vision!)
        cv2.circle(frame, (hx - 6 + dir_sign * 2, hy - 2), 3, eye_col, -1, cv2.LINE_AA)
        cv2.circle(frame, (hx + 6 + dir_sign * 2, hy - 2), 3, eye_col, -1, cv2.LINE_AA)

        # Return tight normalized bounding box
        x1 = max(0.0, (min(cx - 48, hx - 20)) / w)
        y1 = max(0.0, (hy - 32) / h)
        x2 = min(1.0, (max(cx + 48, hx + 20)) / w)
        y2 = min(1.0, (cy + 32) / h)
        return (x1, y1, x2, y2)

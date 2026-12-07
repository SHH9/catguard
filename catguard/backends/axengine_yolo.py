"""Direct AX630C / AX620E NPU YOLO detector via AXERA pyaxengine.

Runs high-resolution 640x640 W8A16 npu1 models (e.g. YOLOv8s / YOLOv8m from
AXERA-TECH/YOLOv8) directly on the LLM630 NPU alongside SC850SL AI-ISP,
supporting both 6-head ([box, cls] x 3 scales) and 3-head (concat x 3 scales)
Ultralytics DFL output layouts.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from ..geometry import Detection

logger = logging.getLogger(__name__)

COCO_NAMES: tuple[str, ...] = (
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck",
    "boat", "traffic light", "fire hydrant", "stop sign", "parking meter", "bench",
    "bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra",
    "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove",
    "skateboard", "surfboard", "tennis racket", "bottle", "wine glass", "cup",
    "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange",
    "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse",
    "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
)


def _infer_hw_layout(shape: list[Any]) -> tuple[int, int, str]:
    dims = [int(d) if isinstance(d, (int, np.integer)) and d > 0 else 0 for d in shape]
    if len(dims) == 4 and dims[-1] == 3:
        return dims[1] or 640, dims[2] or 640, "NHWC"
    if len(dims) == 4 and dims[1] == 3:
        return dims[2] or 640, dims[3] or 640, "NCHW"
    return 640, 640, "NHWC"


def _dfl_decode(box_pred: np.ndarray, reg_max: int = 16) -> np.ndarray:
    """Decode DFL box logits of shape (N, 4 * reg_max) to (N, 4) ltrb distances."""
    n = box_pred.shape[0]
    x = box_pred.reshape(n, 4, reg_max).astype(np.float32)
    x = x - np.max(x, axis=-1, keepdims=True)
    e = np.exp(x)
    probs = e / np.sum(e, axis=-1, keepdims=True)
    proj = np.arange(reg_max, dtype=np.float32)
    return np.sum(probs * proj, axis=-1)


def decode_yolo_outputs(
    outputs: list[np.ndarray],
    *,
    orig_w: int,
    orig_h: int,
    scale: float,
    score_threshold: float = 0.25,
    nms_threshold: float = 0.45,
    class_names: tuple[str, ...] = COCO_NAMES,
) -> list[Detection]:
    """Decode either 6-output ([box, cls] x 3) or 3-output (concat x 3) DFL heads."""
    strides = (8, 16, 32)
    p = max(1e-4, min(0.9999, float(score_threshold)))
    conf_raw = float(-np.log(1.0 / p - 1.0))

    raw_boxes: list[np.ndarray] = []
    raw_scores: list[np.ndarray] = []
    raw_ids: list[np.ndarray] = []

    if len(outputs) == 6:
        pairs = [(outputs[i * 2], outputs[i * 2 + 1]) for i in range(3)]
    elif len(outputs) == 3:
        pairs = []
        num_cls = len(class_names)
        for out in outputs:
            arr = np.asarray(out)
            if arr.ndim == 4 and arr.shape[-1] >= num_cls + 4:
                box_ch = arr.shape[-1] - num_cls
                pairs.append((arr[..., :box_ch], arr[..., box_ch:]))
            elif arr.ndim == 4 and arr.shape[1] >= num_cls + 4:
                arr_nhwc = np.transpose(arr, (0, 2, 3, 1))
                box_ch = arr_nhwc.shape[-1] - num_cls
                pairs.append((arr_nhwc[..., :box_ch], arr_nhwc[..., box_ch:]))
    else:
        logger.warning("Unexpected AXEngine YOLO output count: %d", len(outputs))
        return []

    for stride, (box_arr, cls_arr) in zip(strides, pairs):
        box_np = np.asarray(box_arr, dtype=np.float32)
        cls_np = np.asarray(cls_arr, dtype=np.float32)
        if box_np.ndim != 4 or cls_np.ndim != 4:
            continue

        # Convert NCHW -> NHWC if channel dim is axis 1
        if box_np.shape[1] in (4, 64) and box_np.shape[-1] not in (4, 64):
            box_np = np.transpose(box_np, (0, 2, 3, 1))
        if cls_np.shape[1] == len(class_names) and cls_np.shape[-1] != len(class_names):
            cls_np = np.transpose(cls_np, (0, 2, 3, 1))

        h_grid, w_grid = int(box_np.shape[1]), int(box_np.shape[2])
        box_ch = int(box_np.shape[-1])
        cls_ch = int(cls_np.shape[-1])

        flat_cls = cls_np[0].reshape(-1, cls_ch)
        max_logits = np.max(flat_cls, axis=1)
        valid_mask = max_logits >= conf_raw
        if not np.any(valid_mask):
            continue

        flat_box = box_np[0].reshape(-1, box_ch)[valid_mask]
        v_logits = max_logits[valid_mask]
        v_scores = 1.0 / (1.0 + np.exp(-v_logits))
        v_ids = np.argmax(flat_cls[valid_mask], axis=1)

        gy, gx = np.indices((h_grid, w_grid), dtype=np.float32)
        anchors = np.stack((gx.ravel(), gy.ravel()), axis=-1) + 0.5
        anchors = anchors[valid_mask]

        if box_ch > 4 and box_ch % 4 == 0:
            ltrb = _dfl_decode(flat_box, reg_max=box_ch // 4)
        else:
            ltrb = flat_box[:, :4]

        x1y1 = (anchors - ltrb[:, :2]) * stride
        x2y2 = (anchors + ltrb[:, 2:4]) * stride
        raw_boxes.append(np.hstack((x1y1, x2y2)))
        raw_scores.append(v_scores)
        raw_ids.append(v_ids)

    if not raw_boxes:
        return []

    all_boxes = np.vstack(raw_boxes)
    all_scores = np.concatenate(raw_scores)
    all_ids = np.concatenate(raw_ids)

    # Class-agnostic or class-offset NMS so overlapping boxes of different classes can survive
    xywh = all_boxes.copy()
    xywh[:, 2] = np.maximum(0.0, xywh[:, 2] - xywh[:, 0])
    xywh[:, 3] = np.maximum(0.0, xywh[:, 3] - xywh[:, 1])

    indices = cv2.dnn.NMSBoxes(
        xywh.tolist(),
        all_scores.tolist(),
        float(score_threshold),
        float(nms_threshold),
    )
    if len(indices) == 0:
        return []

    inv_scale = 1.0 / max(1e-6, float(scale))
    w_f = max(1.0, float(orig_w))
    h_f = max(1.0, float(orig_h))

    dets: list[Detection] = []
    for idx in np.asarray(indices).reshape(-1):
        x1, y1, x2, y2 = all_boxes[idx] * inv_scale
        cls_id = int(all_ids[idx])
        label = class_names[cls_id] if 0 <= cls_id < len(class_names) else str(cls_id)
        dets.append(
            Detection(
                label=label,
                confidence=float(all_scores[idx]),
                x1=max(0.0, min(1.0, float(x1) / w_f)),
                y1=max(0.0, min(1.0, float(y1) / h_f)),
                x2=max(0.0, min(1.0, float(x2) / w_f)),
                y2=max(0.0, min(1.0, float(y2) / h_f)),
            )
        )
    return dets


def _ensure_axera_libs_discoverable() -> None:
    """Ensure pyaxengine's ctypes.util.find_library locates /opt/lib/libax_*.so on M5Stack LLM630."""
    import ctypes.util

    if ctypes.util.find_library("ax_sys") and ctypes.util.find_library("ax_engine"):
        return

    search_dirs = (Path("/opt/lib"), Path("/soc/lib"), Path("/opt/m5stack/lib"), Path("/usr/lib"))
    overrides: dict[str, str] = {}
    for lib_key in ("ax_sys", "ax_engine"):
        for d in search_dirs:
            cand = d / f"lib{lib_key}.so"
            if cand.exists():
                overrides[lib_key] = str(cand)
                break

    if overrides:
        orig_find = ctypes.util.find_library

        def _patched_find(name: str) -> str | None:
            return orig_find(name) or overrides.get(name)

        ctypes.util.find_library = _patched_find  # type: ignore[assignment]


class _VnpuAwareEngineLib:
    """Proxy for axengine._axe_capi.engine_lib that retries AX_ENGINE_Init with VNPU1 when AI-ISP is active."""

    def __init__(self, real_lib: Any) -> None:
        self._real_lib = real_lib

    def AX_ENGINE_Init(self, attr: Any) -> int:
        ret = int(self._real_lib.AX_ENGINE_Init(attr))
        if ret != 0 and int(attr.eHardMode) == 0:
            # SC850SL AI-ISP initializes AX630C NPU in VNPU1 (eHardMode=1); match it
            attr.eHardMode = 1
            ret2 = int(self._real_lib.AX_ENGINE_Init(attr))
            logger.info(
                "AX_ENGINE_Init(mode=0) returned 0x%x; retried with VNPU1 (mode=1) -> 0x%x",
                ret & 0xFFFFFFFF,
                ret2 & 0xFFFFFFFF,
            )
            return ret2
        return ret

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real_lib, name)


class AxEngineYoloDetector:
    """Runs a compiled .axmodel YOLO detector directly on the AX630C NPU."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        score_threshold: float = 0.25,
        nms_threshold: float = 0.45,
    ) -> None:
        self.model_path = Path(model_path)
        self.score_threshold = score_threshold
        self.nms_threshold = nms_threshold

        _ensure_axera_libs_discoverable()
        import axengine as ort
        import axengine._axe_capi as axe_capi

        if not isinstance(axe_capi.engine_lib, _VnpuAwareEngineLib):
            axe_capi.engine_lib = _VnpuAwareEngineLib(axe_capi.engine_lib)

        t0 = time.monotonic()
        self._session = ort.InferenceSession(
            str(self.model_path),
            providers=["AxEngineExecutionProvider"],
        )
        load_ms = (time.monotonic() - t0) * 1000.0

        inp = self._session.get_inputs()[0]
        self._input_name: str = inp.name
        self.input_h, self.input_w, self.layout = _infer_hw_layout(list(inp.shape))
        self._pad_buf = np.full((self.input_h, self.input_w, 3), 114, dtype=np.uint8)
        self._last_fit_hw: tuple[int, int] | None = None
        logger.info(
            "Loaded AXEngine model %s (%dx%d %s, outputs=%d) in %.1f ms",
            self.model_path.name,
            self.input_w,
            self.input_h,
            self.layout,
            len(self._session.get_outputs()),
            load_ms,
        )

    def detect(self, bgr: np.ndarray) -> tuple[list[Detection], float]:
        """Run NPU inference on a BGR frame; return (detections, inference_ms)."""
        t0 = time.monotonic()
        orig_h, orig_w = bgr.shape[:2]
        scale = min(self.input_h / float(orig_h), self.input_w / float(orig_w))
        new_w = max(1, int(round(orig_w * scale)))
        new_h = max(1, int(round(orig_h * scale)))

        src = bgr if (new_w == orig_w and new_h == orig_h) else cv2.resize(
            bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR
        )
        if self._last_fit_hw != (new_h, new_w):
            self._pad_buf.fill(114)
            self._last_fit_hw = (new_h, new_w)
        if new_w == self.input_w:
            cv2.cvtColor(src, cv2.COLOR_BGR2RGB, dst=self._pad_buf[:new_h])
        else:
            self._pad_buf[:new_h, :new_w] = cv2.cvtColor(src, cv2.COLOR_BGR2RGB)

        if self.layout == "NHWC":
            inp_tensor = self._pad_buf[None, ...]
        else:
            inp_tensor = np.ascontiguousarray(np.transpose(self._pad_buf, (2, 0, 1))[None, ...])

        outputs = self._session.run(None, {self._input_name: inp_tensor})
        dets = decode_yolo_outputs(
            outputs,
            orig_w=orig_w,
            orig_h=orig_h,
            scale=scale,
            score_threshold=self.score_threshold,
            nms_threshold=self.nms_threshold,
        )
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        return dets, elapsed_ms

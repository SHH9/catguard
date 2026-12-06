"""CLI entrypoint for CatGuard."""

from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

import uvicorn

from .engine import CatGuardEngine
from .web.app import create_app


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="catguard",
        description="CatGuard — Low-latency edge AI cat deterrent for M5Stack LLM630 Compute Kit",
    )
    p.add_argument(
        "--mode",
        choices=("auto", "stackflow", "webcam", "demo"),
        default=os.environ.get("CATGUARD_MODE", "auto"),
        help="Vision backend mode (default: auto-detect StackFlow -> webcam -> demo)",
    )
    p.add_argument("--host", default=os.environ.get("CATGUARD_HOST", "0.0.0.0"), help="Web portal bind host")
    p.add_argument("--port", type=int, default=int(os.environ.get("CATGUARD_PORT", "8080")), help="Web portal port")
    p.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("CATGUARD_DATA_DIR", "./data")),
        help="Directory for config, SQLite DB, sounds, and MP4 clips",
    )
    p.add_argument(
        "--camera",
        default=os.environ.get("CATGUARD_CAMERA", "0"),
        help="Webcam index (0), device path (/dev/video0), RTSP URL, or video file for webcam mode",
    )
    p.add_argument(
        "--stackflow-host",
        default=os.environ.get("CATGUARD_STACKFLOW_HOST", "127.0.0.1"),
        help="M5Stack LLM630 StackFlow TCP host",
    )
    p.add_argument(
        "--stackflow-port",
        type=int,
        default=int(os.environ.get("CATGUARD_STACKFLOW_PORT", "10001")),
        help="M5Stack LLM630 StackFlow TCP port",
    )
    p.add_argument(
        "--stackflow-device",
        default=os.environ.get("CATGUARD_STACKFLOW_DEVICE", "axera_single_sc850sl"),
        help="StackFlow camera input ('axera_single_sc850sl' for SC850SL MIPI CSI, or '/dev/video0')",
    )
    p.add_argument(
        "--stackflow-model",
        default=os.environ.get("CATGUARD_STACKFLOW_MODEL", "yolo11n-npu1"),
        help="StackFlow YOLO model ('yolo11n-npu1' is required when SC850SL AI-ISP is active)",
    )
    p.add_argument(
        "--axmodel",
        default=os.environ.get("CATGUARD_AXMODEL"),
        help="Optional path to 640x640 npu1 .axmodel (e.g. yolov8m_640x640_npu1.axmodel) for direct pyaxengine NPU inference",
    )
    p.add_argument(
        "--webcam-model",
        default=os.environ.get("CATGUARD_WEBCAM_MODEL", "yolo11n.pt"),
        help="Ultralytics YOLO weights for webcam mode",
    )
    p.add_argument(
        "--alsa-device",
        default=os.environ.get("CATGUARD_ALSA_DEVICE"),
        help="Optional ALSA playback device (e.g. 'plughw:0,0' or 'plughw:1,0' for USB speaker)",
    )
    p.add_argument("--log-level", default="INFO", choices=("DEBUG", "INFO", "WARNING", "ERROR"))
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    engine = CatGuardEngine(
        data_dir=args.data_dir,
        mode=args.mode,
        camera_source=args.camera,
        stackflow_host=args.stackflow_host,
        stackflow_port=args.stackflow_port,
        stackflow_device=args.stackflow_device,
        stackflow_model=args.stackflow_model,
        stackflow_axmodel=args.axmodel,
        webcam_model=args.webcam_model,
        alsa_device=args.alsa_device,
    )
    app = create_app(engine, manage_lifecycle=True)
    uvicorn.run(app, host=args.host, port=args.port, log_level=args.log_level.lower())


if __name__ == "__main__":
    main()

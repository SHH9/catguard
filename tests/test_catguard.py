"""End-to-end automated test suite for CatGuard."""

from __future__ import annotations

import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from catguard.audio import BUILTIN_PROFILES, HissAudioPlayer
from catguard.config import ConfigStore, Point, RuntimeSettings, Zone
from catguard.database import EventDatabase
from catguard.deterrent import DeterrentController, DeterrentState, is_in_quiet_hours
from catguard.engine import CatGuardEngine
from catguard.geometry import Detection, evaluate_zones, point_in_polygon
from catguard.recorder import ClipRecorder
from catguard.web.app import create_app


def _counter_zone() -> Zone:
    return Zone(
        id="z1",
        name="Kitchen Counter",
        kind="deter",
        enabled=True,
        points=[
            Point(x=0.2, y=0.5),
            Point(x=0.8, y=0.5),
            Point(x=0.8, y=0.8),
            Point(x=0.2, y=0.8),
        ],
    )


def test_geometry_paw_anchor_and_exclusion() -> None:
    counter = _counter_zone()
    mask = Zone(
        id="m1",
        name="Cat Tree",
        kind="exclude",
        enabled=True,
        points=[
            Point(x=0.65, y=0.45),
            Point(x=0.85, y=0.45),
            Point(x=0.85, y=0.85),
            Point(x=0.65, y=0.85),
        ],
    )

    assert point_in_polygon(0.5, 0.65, counter.points)
    assert not point_in_polygon(0.1, 0.2, counter.points)

    # Cat standing on the counter
    cat_on = Detection(label="cat", confidence=0.88, x1=0.35, y1=0.42, x2=0.55, y2=0.68)
    matches = evaluate_zones([cat_on], [counter, mask], confidence_threshold=0.4)
    assert len(matches) == 1
    assert matches[0][1].id == "z1"

    # Cat standing on floor below counter (top of head overlaps bottom edge, paws outside)
    cat_floor = Detection(label="cat", confidence=0.90, x1=0.35, y1=0.76, x2=0.55, y2=0.96)
    assert evaluate_zones([cat_floor], [counter], confidence_threshold=0.4, trigger_mode="paws") == []

    # Cat inside exclusion mask should be ignored
    cat_masked = Detection(label="cat", confidence=0.92, x1=0.68, y1=0.52, x2=0.80, y2=0.72)
    assert evaluate_zones([cat_masked], [counter, mask], confidence_threshold=0.4) == []

    # Non-cat (person) ignored in strict cat mode
    person = Detection(label="person", confidence=0.95, x1=0.30, y1=0.30, x2=0.60, y2=0.75)
    assert evaluate_zones([person], [counter], confidence_threshold=0.4) == []

    # Backlit fluffy black cat mislabeled as "bear" or cat-sized "person"
    from catguard.geometry import ANIMAL_LABELS

    fluffy_as_bear = Detection(label="bear", confidence=0.55, x1=0.40, y1=0.44, x2=0.56, y2=0.70)
    assert len(evaluate_zones([fluffy_as_bear], [counter], confidence_threshold=0.4, target_labels=ANIMAL_LABELS)) == 1

    cat_sized_person = Detection(label="person", confidence=0.52, x1=0.42, y1=0.42, x2=0.56, y2=0.70)
    tall_adult = Detection(label="person", confidence=0.88, x1=0.25, y1=0.10, x2=0.65, y2=0.68)
    small_matches = evaluate_zones(
        [cat_sized_person, tall_adult],
        [counter],
        confidence_threshold=0.4,
        target_labels=ANIMAL_LABELS + ("person",),
        max_person_height=0.40,
    )
    assert len(small_matches) == 1
    assert small_matches[0][0] == cat_sized_person


def test_deterrent_state_machine_and_quiet_hours() -> None:
    ctrl = DeterrentController()
    zone = _counter_zone()
    cat = Detection(label="cat", confidence=0.85, x1=0.4, y1=0.45, x2=0.55, y2=0.68)
    settings = RuntimeSettings(
        confirm_frames=2,
        burst_interval_s=1.0,
        leave_grace_s=0.8,
        cooldown_s=1.5,
    )

    # Frame 1: confirming (no hiss yet)
    r1 = ctrl.step([(cat, zone)], settings, now_mono=10.0, now_wall=1000.0)
    assert r1.state == DeterrentState.CONFIRMING
    assert not r1.trigger_hiss

    # Frame 2: confirmed -> immediate hiss + event start
    r2 = ctrl.step([(cat, zone)], settings, now_mono=10.07, now_wall=1000.07)
    assert r2.state == DeterrentState.DETERRING
    assert r2.trigger_hiss
    assert r2.event_started
    assert r2.hiss_bursts == 1

    # Frame 3 (0.5s later): still present, waiting for burst interval
    r3 = ctrl.step([(cat, zone)], settings, now_mono=10.57, now_wall=1000.57)
    assert r3.state == DeterrentState.DETERRING
    assert not r3.trigger_hiss

    # Frame 4 (1.1s after first hiss): second burst fires
    r4 = ctrl.step([(cat, zone)], settings, now_mono=11.17, now_wall=1001.17)
    assert r4.trigger_hiss
    assert r4.hiss_bursts == 2

    # Cat leaves -> still within leave_grace_s
    r5 = ctrl.step([], settings, now_mono=11.50, now_wall=1001.50)
    assert r5.state == DeterrentState.DETERRING
    assert not r5.event_ended

    # Past leave_grace_s -> event ends & enters cooldown
    r6 = ctrl.step([], settings, now_mono=12.10, now_wall=1002.10)
    assert r6.event_ended
    assert r6.deterred
    assert r6.state == DeterrentState.COOLDOWN
    assert r6.duration_s >= 1.0

    # Quiet hours spanning midnight
    qh = RuntimeSettings(quiet_hours_enabled=True, quiet_start="23:00", quiet_end="06:30")
    assert is_in_quiet_hours(qh, datetime(2026, 11, 29, 23, 30))
    assert is_in_quiet_hours(qh, datetime(2026, 11, 29, 3, 15))
    assert not is_in_quiet_hours(qh, datetime(2026, 11, 29, 14, 0))


def test_hiss_wav_synthesis_and_custom_upload(tmp_path: Path) -> None:
    played: list[tuple[str, float]] = []
    player = HissAudioPlayer(tmp_path / "sounds", on_play=lambda p, v: played.append((p, v)))

    for profile in BUILTIN_PROFILES:
        wav_path = tmp_path / "sounds" / f"{profile}.wav"
        assert wav_path.exists()
        with wave.open(str(wav_path), "rb") as wf:
            assert wf.getnchannels() == 1
            assert wf.getframerate() == 48000
            assert wf.getnframes() > 18000

    # Verify quiet_high_hiss energy is concentrated in 11.5–19.5 kHz
    with wave.open(str(tmp_path / "sounds" / "quiet_high_hiss.wav"), "rb") as wf:
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64)
    freqs = np.fft.rfftfreq(len(pcm), d=1.0 / 48000)
    power = np.abs(np.fft.rfft(pcm)) ** 2
    in_band = power[(freqs >= 11500) & (freqs <= 19500)].sum() / (power.sum() or 1.0)
    assert in_band > 0.90, f"Expected >90% energy in 11.5–19.5 kHz, got {in_band:.2%}"

    # Verify near_ultrasonic energy is concentrated above 19.5 kHz (inaudible to adults)
    with wave.open(str(tmp_path / "sounds" / "near_ultrasonic.wav"), "rb") as wf:
        pcm_u = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64)
    freqs_u = np.fft.rfftfreq(len(pcm_u), d=1.0 / 48000)
    power_u = np.abs(np.fft.rfft(pcm_u)) ** 2
    ultra_band = power_u[freqs_u >= 19500].sum() / (power_u.sum() or 1.0)
    assert ultra_band > 0.95, f"Expected >95% energy above 19.5 kHz, got {ultra_band:.2%}"

    chosen = player.play(profile="near_ultrasonic", volume=0.75)
    assert chosen == "near_ultrasonic"
    assert played[-1] == ("near_ultrasonic", 0.75)

    # Save valid custom WAV
    valid_bytes = (tmp_path / "sounds" / "compressed_air.wav").read_bytes()
    player.save_custom_wav(valid_bytes)
    assert player.has_custom_sound()


def test_clip_recorder_produces_h264_mp4(tmp_path: Path) -> None:
    saved: list[tuple[int, str | None, str | None]] = []
    rec = ClipRecorder(
        tmp_path / "clips",
        target_fps=10.0,
        on_clip_saved=lambda eid, c, t: saved.append((eid, c, t)),
    )

    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    frame[:, :] = (40, 50, 60)

    # Feed 8 pre-roll frames
    t = 0.0
    for _ in range(8):
        rec.push_frame(frame, pre_roll_s=2.0, ts=t)
        t += 0.12

    rec.start_clip(event_id=7, max_clip_s=10.0, thumb_frame=frame)
    for _ in range(6):
        rec.push_frame(frame, pre_roll_s=2.0, ts=t)
        t += 0.12

    rec.force_finalize()
    deadline = time.monotonic() + 8.0
    while not saved and time.monotonic() < deadline:
        time.sleep(0.05)

    assert len(saved) == 1
    eid, clip_name, thumb_name = saved[0]
    assert eid == 7
    assert clip_name is not None and clip_name.endswith(".mp4")
    assert thumb_name is not None and thumb_name.endswith(".jpg")
    assert (tmp_path / "clips" / clip_name).stat().st_size > 1000
    assert (tmp_path / "clips" / thumb_name).stat().st_size > 500


def test_database_reports_and_csv(tmp_path: Path) -> None:
    db = EventDatabase(tmp_path / "test.db")
    now = time.time()
    eid = db.create_event(started_at=now - 5.0, zone_id="z1", zone_name="Kitchen Counter", max_confidence=0.91, night_mode=True)
    db.finish_event(eid, ended_at=now - 3.2, duration_s=1.8, max_confidence=0.93, hiss_bursts=2, deterred=True)
    db.attach_clip(eid, "event_1.mp4", "event_1.jpg")

    report = db.get_report(days=7)
    assert report["today_count"] == 1
    assert report["period_count"] == 1
    assert report["night_count"] == 1
    assert report["avg_deterrence_s"] == 1.8
    assert report["total_hiss_bursts"] == 2
    assert len(report["by_hour"]) == 24
    assert len(report["daily"]) == 7

    csv_text = db.export_csv()
    assert "Kitchen Counter" in csv_text
    assert "event_1.mp4" in csv_text


def test_fastapi_portal_end_to_end_demo_intrusion(tmp_path: Path) -> None:
    engine = CatGuardEngine(data_dir=tmp_path / "data", mode="demo")
    # Speed up timing slightly for crisp test execution
    engine.config_store.update_settings(
        {
            "confirm_frames": 2,
            "leave_grace_s": 0.4,
            "pre_roll_s": 1.0,
            "post_roll_s": 0.6,
            "cooldown_s": 0.5,
        }
    )
    app = create_app(engine, manage_lifecycle=True)

    with TestClient(app) as client:
        # Portal HTML & status
        r = client.get("/")
        assert r.status_code == 200
        assert "CatGuard" in r.text

        status = client.get("/api/status").json()
        assert status["is_demo"] is True

        # Verify sound audition & WAV streaming
        aud = client.post("/api/actions/test-hiss?profile=metal_clatter")
        assert aud.status_code == 200
        assert aud.json()["profile"] == "metal_clatter"
        wav_r = client.get("/api/sounds/angry_cat_spit.wav")
        assert wav_r.status_code == 200
        assert wav_r.content[:4] == b"RIFF"

        # Update zones
        zones = client.get("/api/zones").json()
        assert len(zones) == 1

        # Spawn cat directly on the default Kitchen Counter zone
        spawn = client.post("/api/demo/spawn", json={"x": 0.5, "y": 0.66})
        assert spawn.status_code == 200

        # Wait for cat detection -> hiss -> flee -> clip MP4 encoding
        clip_url = None
        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline:
            evs = client.get("/api/events").json()["events"]
            if evs and evs[0]["clip_url"]:
                clip_url = evs[0]["clip_url"]
                break
            time.sleep(0.2)

        assert clip_url is not None, "Expected demo cat intrusion to trigger hiss and save MP4 clip"

        # Verify Range-capable MP4 clip download
        clip_resp = client.get(clip_url, headers={"Range": "bytes=0-1023"})
        assert clip_resp.status_code == 206
        assert clip_resp.headers["content-type"] == "video/mp4"
        assert len(clip_resp.content) == 1024

        # Verify report reflects the intrusion
        rep = client.get("/api/reports?days=7").json()
        assert rep["today_count"] >= 1
        assert rep["total_hiss_bursts"] >= 1


def test_stackflow_320_defaults_and_box_parsing() -> None:
    from catguard.backends.stackflow import StackFlowBackend

    sf = StackFlowBackend()
    assert sf.frame_width == 320
    assert sf.frame_height == 320
    assert sf.pron_threshold <= 0.30
    info = sf.info()
    assert info["frame_size"] == "320x320"
    assert info["yolo_packets"] == 0

    # StackFlow main_yolo formats confidence & bbox coordinates as 2-decimal strings in 320x320 pixel space
    raw_items = [
        {"class": "cat", "confidence": "0.68", "bbox": ["64.00", "96.00", "192.00", "256.00"]},
        {"class": "person", "confidence": "0.82", "bbox": ["0.00", "0.00", "160.00", "320.00"]},
    ]
    dets = StackFlowBackend._parse_yolo_boxes(raw_items, 320, 320)
    assert len(dets) == 2
    assert dets[0].label == "cat"
    assert abs(dets[0].confidence - 0.68) < 1e-6
    assert abs(dets[0].x1 - 0.2) < 1e-6
    assert abs(dets[0].y1 - 0.3) < 1e-6
    assert abs(dets[0].x2 - 0.6) < 1e-6
    assert abs(dets[0].y2 - 0.8) < 1e-6


def test_axengine_yolo_6head_and_3head_decoding() -> None:
    from catguard.backends.axengine_yolo import COCO_NAMES, decode_yolo_outputs

    cat_idx = COCO_NAMES.index("cat")

    # Simulate a 640x360 camera frame letterboxed (scale=1.0) into 640x640:
    # Stride-32 grid is 20x20. Place a high-confidence "cat" at grid cell (gx=10, gy=5)
    # anchor=(10.5, 5.5), DFL bin=2 on all 4 sides -> ltrb=(2, 2, 2, 2) ->
    # x1=(10.5-2)*32=272, y1=(5.5-2)*32=112, x2=(10.5+2)*32=400, y2=(5.5+2)*32=240
    # Normalized on 640x360: x1=272/640=0.425, y1=112/360=0.3111, x2=400/640=0.625, y2=240/360=0.6667
    box8 = np.zeros((1, 80, 80, 64), dtype=np.float32)
    cls8 = np.full((1, 80, 80, 80), -10.0, dtype=np.float32)
    box16 = np.zeros((1, 40, 40, 64), dtype=np.float32)
    cls16 = np.full((1, 40, 40, 80), -10.0, dtype=np.float32)
    box32 = np.full((1, 20, 20, 64), -20.0, dtype=np.float32)
    cls32 = np.full((1, 20, 20, 80), -10.0, dtype=np.float32)

    # Peak DFL logit at bin=2 for each of the 4 sides (indices 2, 18, 34, 50)
    for side in range(4):
        box32[0, 5, 10, side * 16 + 2] = 20.0
    cls32[0, 5, 10, cat_idx] = 2.0  # sigmoid(2.0) ~= 0.8808

    # 1) 6-output layout (AXERA-TECH/YOLOv8)
    dets6 = decode_yolo_outputs(
        [box8, cls8, box16, cls16, box32, cls32],
        orig_w=640,
        orig_h=360,
        scale=1.0,
        score_threshold=0.25,
    )
    assert len(dets6) == 1
    assert dets6[0].label == "cat"
    assert dets6[0].confidence > 0.85
    assert abs(dets6[0].x1 - 272.0 / 640.0) < 0.01
    assert abs(dets6[0].y1 - 112.0 / 360.0) < 0.01
    assert abs(dets6[0].x2 - 400.0 / 640.0) < 0.01
    assert abs(dets6[0].y2 - 240.0 / 360.0) < 0.01

    # 2) 3-output concatenated layout (YOLO11 / StackFlow)
    c8 = np.concatenate([box8, cls8], axis=-1)
    c16 = np.concatenate([box16, cls16], axis=-1)
    c32 = np.concatenate([box32, cls32], axis=-1)
    dets3 = decode_yolo_outputs([c8, c16, c32], orig_w=640, orig_h=360, scale=1.0, score_threshold=0.25)
    assert len(dets3) == 1
    assert dets3[0].label == "cat"
    assert abs(dets3[0].x1 - dets6[0].x1) < 1e-4


def test_home_assistant_webhook_delivery(tmp_path: Path) -> None:
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    received: list[tuple[dict, str | None]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            received.append((json.loads(raw.decode("utf-8")), self.headers.get("Authorization")))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, _fmt: str, *_args) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    try:
        webhook_url = f"http://127.0.0.1:{port}/api/webhook/catguard"
        engine = CatGuardEngine(data_dir=tmp_path / "data", mode="demo")
        engine.config_store.update_settings(
            {
                "confirm_frames": 2,
                "leave_grace_s": 0.4,
                "cooldown_s": 0.5,
                "record_clips": False,
                "webhook_enabled": True,
                "webhook_url": webhook_url,
                "webhook_on_clear": True,
                "webhook_bearer_token": "ha-secret-token",
            }
        )
        app = create_app(engine, manage_lifecycle=True)

        with TestClient(app) as client:
            # 1) Test Webhook endpoint
            res = client.post("/api/actions/test-webhook", json={"url": webhook_url, "bearer_token": "ha-secret-token"})
            assert res.status_code == 200
            assert res.json()["ok"] is True
            assert res.json()["status_code"] == 200
            assert received[-1][0]["event"] == "cat_detected"
            assert received[-1][0]["test"] is True
            assert received[-1][1] == "Bearer ha-secret-token"

            received.clear()

            # 2) Trigger real demo intrusion -> should fire cat_detected AND cat_cleared
            assert client.post("/api/demo/spawn", json={"x": 0.5, "y": 0.66}).status_code == 200
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                events = [p.get("event") for p, _ in received]
                if "cat_detected" in events and "cat_cleared" in events:
                    break
                time.sleep(0.15)

            events = [p.get("event") for p, _ in received]
            assert "cat_detected" in events
            assert "cat_cleared" in events

            # 3) Verify bulk clear endpoint works too
            clr = client.delete("/api/events")
            assert clr.status_code == 200
            assert clr.json()["deleted_count"] >= 1
    finally:
        server.shutdown()
        server.server_close()


def test_parse_aplay_usb_device() -> None:
    from catguard.audio import parse_aplay_usb_device

    sample = """
**** List of PLAYBACK Hardware Devices ****
card 0: axeraaudio [axera-audio], device 0: axera-codec axera-codec-0 []
  Subdevices: 1/1
card 1: Device [USB PnP Sound Device], device 0: USB Audio [USB Audio]
  Subdevices: 1/1
"""
    assert parse_aplay_usb_device(sample) == (1, 0)
    assert parse_aplay_usb_device("card 0: axeraaudio [axera-audio], device 0: codec") is None


def test_libusb_uac_abi_and_pcm_prep(tmp_path: Path) -> None:
    import ctypes
    from catguard.audio import generate_hiss_wav
    from catguard.usb_audio import (
        ISO_DESC_OFFSET,
        LibusbUacSpeaker,
        _LibusbConfigDescriptor,
        _LibusbEndpointDescriptor,
        _LibusbInterface,
        _LibusbInterfaceDescriptor,
        _LibusbIsoPacketDescriptor,
        _LibusbTransferHeader,
        parse_uac_format_descriptor,
        prepare_uac_pcm,
    )

    # Exact 64-bit Linux LP64 libusb-1.0 ABI check
    assert ctypes.sizeof(_LibusbIsoPacketDescriptor) == 12
    assert ctypes.sizeof(_LibusbEndpointDescriptor) == 32
    assert ctypes.sizeof(_LibusbInterfaceDescriptor) == 40
    assert ctypes.sizeof(_LibusbInterface) == 16
    assert ctypes.sizeof(_LibusbConfigDescriptor) == 40
    assert _LibusbTransferHeader.num_iso_packets.offset == 56
    assert ISO_DESC_OFFSET == 60

    # Honkyob H002 (Jieli 3654:4755) UAC1 FORMAT_TYPE_I descriptor: 2ch, 16-bit, 48000 Hz
    desc = bytes([0x0B, 0x24, 0x02, 0x01, 0x02, 0x02, 0x10, 0x01, 0x80, 0xBB, 0x00])
    assert parse_uac_format_descriptor(desc) == (2, 16, [48000])

    # Prepare stereo 48 kHz PCM from mono 48 kHz WAV
    wav_path = generate_hiss_wav("air_canister_crack", tmp_path / "test.wav")
    pcm = prepare_uac_pcm(wav_path, volume=0.8, target_channels=2, target_rate=48000)
    # 0.62s + 0.04s lead + 0.07s tail = 0.73s * 48000 * 4 bytes/frame
    assert len(pcm) > 48000 * 4 * 0.7
    assert len(pcm) % 4 == 0

    # Real libusb init/discover should never crash even with zero USB speakers attached
    spk = LibusbUacSpeaker()
    if spk.available:
        assert spk.discover() is None


def test_ultrasonic_profiles_stay_above_20khz(tmp_path: Path) -> None:
    import wave
    import numpy as np
    from catguard.audio import generate_hiss_wav

    for profile in ("ultrasonic_sweep", "ultrasonic_chirp"):
        wav_path = generate_hiss_wav(profile, tmp_path / f"{profile}.wav")
        with wave.open(str(wav_path), "rb") as wf:
            sr = wf.getframerate()
            assert sr == 48000
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float64)
        spec = np.abs(np.fft.rfft(pcm)) ** 2
        freqs = np.fft.rfftfreq(len(pcm), d=1.0 / sr)
        total_energy = float(np.sum(spec))
        ultra_energy = float(np.sum(spec[freqs >= 19800.0]))
        assert total_energy > 0.0
        assert ultra_energy / total_energy > 0.999


def test_filter_living_detections() -> None:
    from catguard.geometry import Detection, filter_living_detections

    dets = [
        Detection("cat", 0.91, 0.1, 0.1, 0.3, 0.3),
        Detection("person", 0.88, 0.4, 0.1, 0.7, 0.8),
        Detection("dog", 0.62, 0.2, 0.2, 0.4, 0.4),
        Detection("bottle", 0.85, 0.5, 0.5, 0.6, 0.7),
        Detection("sink", 0.79, 0.1, 0.5, 0.4, 0.9),
        Detection("chair", 0.74, 0.6, 0.4, 0.9, 0.9),
        Detection("teddy bear", 0.65, 0.2, 0.3, 0.4, 0.5),
    ]
    kept = [d.label for d in filter_living_detections(dets)]
    assert kept == ["cat", "person", "dog"]


def test_stackflow_session_reader_drops_stale_frames() -> None:
    import json
    import socket
    from catguard.backends.stackflow import _StackFlowSessionReader

    srv_sock, cli_sock = socket.socketpair()
    reader = _StackFlowSessionReader(
        cli_sock,
        camera_work_id="camera.1000",
        yolo_work_id="yolo.1001",
    )
    reader.start()
    try:
        # Blast 25 camera frames and 3 YOLO packets back-to-back while consumer is busy
        for i in range(25):
            msg = {
                "work_id": "camera.1000",
                "object": "image.jpeg.base64",
                "data": f"frame_{i}",
            }
            srv_sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))
            if i in (5, 15, 24):
                ymsg = {
                    "work_id": "yolo.1001",
                    "object": "yolo.box",
                    "data": [{"class": "cat", "confidence": "0.91", "bbox": [10, 20, 100, 120]}],
                }
                srv_sock.sendall((json.dumps(ymsg) + "\n").encode("utf-8"))

        # Let reader thread drain all 25 frames
        deadline = time.monotonic() + 2.0
        while reader.dropped_frames < 24 and time.monotonic() < deadline:
            time.sleep(0.01)

        item = reader.pop_latest_frame(timeout=0.5)
        assert item is not None
        b64, _ts, yolo_items, _last_y, _y_ms, y_pkts, dropped = item
        assert b64 == "frame_24", f"Expected newest frame_24, got {b64}"
        assert dropped == 24
        assert y_pkts == 3
        assert len(yolo_items) == 1 and yolo_items[0]["class"] == "cat"

        # Confirm zero backlog remains
        assert reader.pop_latest_frame(timeout=0.05) is None
    finally:
        reader.stop()
        cli_sock.close()
        srv_sock.close()


def test_engine_raw_jpeg_passthrough_and_wait_telemetry(tmp_path: Path) -> None:
    from catguard.backends.base import FramePacket, VisionBackend

    sentinel_jpeg = b"\xff\xd8\xff\xe0RAW_HW_JPEG_SENTINEL\xff\xd9"

    class _StubBackend(VisionBackend):
        name = "stackflow"

        def __init__(self) -> None:
            self._emitted = False

        def start(self) -> None:
            return

        def stop(self) -> None:
            return

        def read(self) -> FramePacket | None:
            if self._emitted:
                time.sleep(0.05)
                return None
            self._emitted = True
            return FramePacket(
                frame=np.zeros((180, 320, 3), dtype=np.uint8),
                detections=[Detection("cat", 0.92, 0.2, 0.2, 0.4, 0.5)],
                timestamp=time.time(),
                inference_ms=42.0,
                ambient_luma=120.0,
                night_mode=False,
                raw_jpeg=sentinel_jpeg,
            )

    engine = CatGuardEngine(data_dir=tmp_path / "data", mode="demo")
    engine.backend = _StubBackend()
    engine.start()
    try:
        jpg, seq = engine.get_latest_jpeg(last_seq=0, timeout=2.0)
        assert seq >= 1
        assert jpg == sentinel_jpeg, "Expected engine to pass through raw hardware JPEG without CPU re-encoding"

        snap, tseq = engine.wait_telemetry(last_seq=0, timeout=2.0)
        assert tseq >= 1
        assert len(snap["detections"]) == 1
        assert snap["detections"][0]["label"] == "cat"
    finally:
        engine.stop()


def test_camera_orientation_transforms_and_api(tmp_path: Path) -> None:
    from catguard.backends.base import transform_detections, transform_frame

    img = np.zeros((4, 6, 3), dtype=np.uint8)
    img[0, 0] = (10, 20, 30)  # top-left sentinel pixel

    r180 = transform_frame(img, "180")
    assert tuple(r180[3, 5]) == (10, 20, 30)
    rh = transform_frame(img, "hflip")
    assert tuple(rh[0, 5]) == (10, 20, 30)
    rv = transform_frame(img, "vflip")
    assert tuple(rv[3, 0]) == (10, 20, 30)

    det = Detection("cat", 0.9, 0.1, 0.2, 0.3, 0.5)
    d180 = transform_detections([det], "180")[0]
    assert abs(d180.x1 - 0.7) < 1e-6 and abs(d180.y1 - 0.5) < 1e-6
    assert abs(d180.x2 - 0.9) < 1e-6 and abs(d180.y2 - 0.8) < 1e-6

    engine = CatGuardEngine(data_dir=tmp_path / "data", mode="demo")
    app = create_app(engine, manage_lifecycle=False)
    with TestClient(app) as client:
        resp = client.patch("/api/settings", json={"camera_orientation": "180"})
        assert resp.status_code == 200
        assert resp.json()["camera_orientation"] == "180"
        assert engine.backend.get_orientation() == "180"
        assert engine.get_telemetry()["camera_orientation"] == "180"

        js_resp = client.get("/static/app.js")
        assert js_resp.status_code == 200
        assert "no-store" in js_resp.headers.get("cache-control", "")


def test_wifi_signal_parsing() -> None:
    from catguard.wifi import parse_iw_link, parse_proc_net_wireless, rssi_to_quality

    proc_sample = (
        "Inter-| sta-|   Quality        |   Discarded packets               | Missed | WE\n"
        " face | tus | link level noise |  nwid  crypt   frag  retry   misc | beacon | 22\n"
        " wlan0: 0000   52.  -58.  -256        0      0      0      0      0        0\n"
    )
    w = parse_proc_net_wireless(proc_sample)
    assert w is not None
    assert w["interface"] == "wlan0"
    assert w["rssi_dbm"] == -58
    assert w["quality_pct"] == 80
    assert w["rating"] == "good"

    iw_sample = (
        "Connected to aa:bb:cc:dd:ee:ff (on wlan0)\n"
        "\tSSID: KitchenNet\n"
        "\tsignal: -78 dBm\n"
        "\ttx bitrate: 24.0 MBit/s\n"
    )
    iw = parse_iw_link(iw_sample)
    assert iw is not None
    assert iw["ssid"] == "KitchenNet"
    assert iw["rssi_dbm"] == -78
    assert iw["rating"] == "weak"
    assert rssi_to_quality(-50) == (100, "excellent")


def test_thermal_guard_inference_pacing() -> None:
    from catguard.backends.base import compute_inference_interval

    # Cool & idle -> ~4.5 FPS pacing (cuts heat ~50%)
    assert compute_inference_interval(65.0, active_detection=False) == 0.22
    # Cool & active cat/person -> full speed
    assert compute_inference_interval(65.0, active_detection=True) == 0.0
    # Warm (>= 82 C) -> thermal guard throttle
    assert compute_inference_interval(83.5, active_detection=True) == 0.40
    # Hot (>= 90 C) -> emergency cooldown
    assert compute_inference_interval(92.0, active_detection=True) == 0.80


def test_stackflow_read_no_stale_replay_and_cat_cleared_on_stall(tmp_path: Path) -> None:
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from catguard.backends.base import FramePacket, VisionBackend
    from catguard.backends.stackflow import StackFlowBackend

    # 1) StackFlowBackend.read() must return None on timeout rather than replaying stale detections
    sf = StackFlowBackend()
    sf._latest_packet = FramePacket(
        frame=np.zeros((60, 80, 3), dtype=np.uint8),
        detections=[Detection("cat", 0.9, 0.3, 0.5, 0.5, 0.7)],
    )
    assert sf.read() is None

    # 2) Even if camera stops producing frames right after cat_detected, cat_cleared must still fire!
    events_received: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            events_received.append(body.get("event", ""))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, _fmt: str, *_args) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    class _StallingCatBackend(VisionBackend):
        name = "stackflow"

        def __init__(self) -> None:
            self._count = 0

        def start(self) -> None:
            return

        def stop(self) -> None:
            return

        def read(self) -> FramePacket | None:
            if self._count < 2:
                self._count += 1
                return FramePacket(
                    frame=np.zeros((180, 320, 3), dtype=np.uint8),
                    detections=[Detection("cat", 0.92, 0.35, 0.45, 0.55, 0.70)],
                    timestamp=time.time(),
                )
            # Simulate camera stall / StackFlow TCP disconnect mid-event
            time.sleep(0.05)
            return None

    engine = CatGuardEngine(data_dir=tmp_path / "data", mode="demo")
    engine.backend = _StallingCatBackend()
    engine.config_store.update_settings(
        {
            "confirm_frames": 2,
            "leave_grace_s": 0.25,
            "record_clips": False,
            "webhook_enabled": True,
            "webhook_on_clear": True,
            "webhook_url": f"http://127.0.0.1:{port}/hook",
        }
    )
    engine.start()
    try:
        deadline = time.monotonic() + 4.0
        while len(events_received) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert events_received == ["cat_detected", "cat_cleared"], f"Got {events_received}"
    finally:
        engine.stop()
        server.shutdown()
        server.server_close()


def test_webhook_retries_on_transient_failure() -> None:
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from catguard.webhook import WebhookNotifier

    attempts = {"n": 0}

    class FlakyHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            attempts["n"] += 1
            if attempts["n"] == 1:
                self.send_response(503)
                self.end_headers()
                self.wfile.write(b"busy")
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

        def log_message(self, _fmt: str, *_args) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), FlakyHandler)
    port = server.server_address[1]
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()
    notifier = WebhookNotifier(timeout_s=2.0)
    try:
        notifier.send_async(f"http://127.0.0.1:{port}/hook", {"event": "cat_cleared"})
        deadline = time.monotonic() + 5.0
        while (notifier.last_status() is None or not notifier.last_status()["ok"]) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert attempts["n"] == 2
        st = notifier.last_status()
        assert st is not None and st["ok"] is True and st["event"] == "cat_cleared"
    finally:
        notifier.stop()
        server.shutdown()
        server.server_close()




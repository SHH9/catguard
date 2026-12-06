# CatGuard — Edge AI Cat Deterrent for M5Stack LLM630 Compute Kit

Low-latency night-vision cat deterrent built for the **M5Stack LLM630 Compute Kit (AX630C)** + **CamModule SC850SL**, with full local webcam testing and an interactive no-hardware Demo Simulator.

## Features

- **Near-Instant Detection (<150 ms):** Runs `yolo11n-npu1` on the AX630C NPU alongside **AI-ISP** low-light color night vision via M5Stack's official StackFlow TCP API (`localhost:10001`).
- **Interactive Web Portal Polygon Zone Editor:** Draw and drag countertop/table zones and exclusion masks directly over the live camera stream. Uses paw-anchor geometry so cats walking on the floor behind a counter do not trigger false alarms.
- **Anti-Habituation Acoustic Hiss:** Synthesizes 4 distinct high-frequency hiss / compressed-air bursts (or plays your own uploaded `.wav`), firing continuously in configurable pulses until the cat leaves the surface.
- **Rolling Pre/Post-Roll H.264 MP4 Clips:** Keeps a continuous RAM ring buffer so every saved MP4 captures the cat jumping up *and* fleeing, with automatic storage retention.
- **Analytics & Reports:** Daily/hourly intrusion charts, nighttime share, average time-to-leave, playable MP4 clip gallery, and CSV export.

---

## Quick Start

### 1. Interactive Demo Mode (No Hardware Needed)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m catguard --mode demo --port 8080
```

Open `http://localhost:8080`, click **Browser Audio: On**, and click **Spawn Cat on Counter** to watch instant zone detection, hiss audio, cat flee reaction, MP4 clip recording, and reports update live.

### 2. Test on a Laptop / USB Webcam (or RTSP Camera)

```bash
pip install -r requirements-webcam.txt
python -m catguard --mode webcam --camera 0 --port 8080
# Or with an RTSP camera / test video:
python -m catguard --mode webcam --camera rtsp://user:pass@192.168.1.50/stream1
```

### 3. Deploy to M5Stack LLM630 Compute Kit (AX630C + SC850SL)

1. Connect the **CamModule SC850SL (SKU `A157`)** to the LLM630 MIPI CSI port via the 200 mm FPC cable.
2. Plug in a **USB mini speaker** on the USB-C OTG port (or wire a 4 Ω 3 W speaker to `SPK+`/`SPK-` on the 5P 1.25 mm audio header).
3. Copy this directory to the LLM630 over SSH or ADB and run the installer:

```bash
scp -r catguard root@<llm630-ip>:/tmp/catguard
ssh root@<llm630-ip> "chmod +x /tmp/catguard/deploy/install_llm630.sh && /tmp/catguard/deploy/install_llm630.sh"
```

> **AI-ISP Night Vision Note:** The SC850SL uses the AX630C's AI-ISP low-light enhancer, which consumes half of the NPU. The installer automatically installs and selects `yolo11n-npu1` (the official half-NPU model) so both AI-ISP night vision and real-time YOLO run concurrently.
>
> **Selecting a USB Speaker:** Run `aplay -l` on the LLM630 to check card numbers. If your USB speaker is Card 1, uncomment `Environment=CATGUARD_ALSA_DEVICE=plughw:1,0` in `/etc/systemd/system/catguard.service` and restart (`systemctl restart catguard`).

---

## Running Tests

```bash
pytest -v
```

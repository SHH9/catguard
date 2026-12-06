#!/usr/bin/env bash
# CatGuard one-command installer for M5Stack LLM630 Compute Kit (AX630C)
set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-/opt/catguard}"
DATA_DIR="${DATA_DIR:-/var/lib/catguard}"

echo "==> [1/5] Configuring M5Stack StackFlow APT repository..."
mkdir -p /etc/apt/keyrings
if [ ! -f /etc/apt/keyrings/StackFlow.gpg ]; then
  wget -qO /etc/apt/keyrings/StackFlow.gpg \
    https://repo.llm.m5stack.com/m5stack-apt-repo/key/StackFlow.gpg
fi
echo 'deb [arch=arm64 signed-by=/etc/apt/keyrings/StackFlow.gpg] https://repo.llm.m5stack.com/m5stack-apt-repo jammy ax630c' \
  > /etc/apt/sources.list.d/StackFlow.list

echo "==> [2/5] Installing StackFlow AI-ISP camera + half-NPU YOLO11n + audio/video tools..."
apt-get update
apt-get install -y \
  lib-llm \
  llm-sys \
  llm-camera \
  llm-yolo \
  llm-model-yolo11n-npu1 \
  alsa-utils \
  ffmpeg \
  python3-venv \
  python3-pip

# Ensure StackFlow daemons are active
for svc in llm-sys llm-camera llm-yolo; do
  if systemctl list-unit-files | grep -q "^${svc}\.service"; then
    systemctl enable --now "${svc}.service" || true
  fi
done

echo "==> [3/5] Copying CatGuard files to ${INSTALL_DIR}..."
mkdir -p "${INSTALL_DIR}" "${DATA_DIR}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cp -r "${SCRIPT_DIR}/catguard" "${SCRIPT_DIR}/requirements.txt" "${SCRIPT_DIR}/pyproject.toml" "${INSTALL_DIR}/"

echo "==> [4/5] Creating Python virtual environment (preferring prebuilt ARM64 wheels)..."
python3 -m venv "${INSTALL_DIR}/.venv"
"${INSTALL_DIR}/.venv/bin/pip" install --upgrade pip
"${INSTALL_DIR}/.venv/bin/pip" install --prefer-binary -r "${INSTALL_DIR}/requirements.txt"
# Optional PyAV wheel for zero-CLI H.264 muxing (falls back cleanly to ffmpeg CLI if unavailable)
"${INSTALL_DIR}/.venv/bin/pip" install --only-binary=:all: av || true

echo "==> [5/5] Installing and enabling systemd service..."
cp "${SCRIPT_DIR}/deploy/catguard.service" /etc/systemd/system/catguard.service
systemctl daemon-reload
systemctl enable --now catguard.service

IP_ADDR="$(hostname -I | awk '{print $1}')"
echo ""
echo "============================================================"
echo "CatGuard is installed and running!"
echo "Open the Web Portal:  http://${IP_ADDR:-<device-ip>}:8080"
echo "Live logs:            journalctl -u catguard -f"
echo "============================================================"
echo ""
echo "Detected ALSA audio playback devices (aplay -l):"
aplay -l || true
echo ""
echo "When you plug in a USB speaker (e.g. Card 1, Device 0), set:"
echo "  Environment=CATGUARD_ALSA_DEVICE=plughw:1,0"
echo "in /etc/systemd/system/catguard.service and run:"
echo "  systemctl daemon-reload && systemctl restart catguard"

#!/usr/bin/env bash
# Upgrade CatGuard on M5Stack LLM630 to 640x640 W8A16 YOLOv8m (or YOLOv8s) npu1
# via AXERA pyaxengine — keeps SC850SL AI-ISP night vision enabled!
set -euo pipefail

VARIANT="${1:-yolov8m}"
case "${VARIANT}" in
  yolov8s|yolov8m|yolov8l) ;;
  *)
    echo "Usage: $0 [yolov8s|yolov8m|yolov8l]"
    echo "  yolov8m (default): 0.653 mAP50, ~80 ms (~12 FPS) — best accuracy"
    echo "  yolov8s:           0.599 mAP50, ~31 ms (~32 FPS) — fastest"
    echo "  yolov8l:           0.678 mAP50, ~143 ms (~7 FPS) — maximum accuracy"
    exit 1
    ;;
esac

INSTALL_DIR="${INSTALL_DIR:-/opt/catguard}"
DATA_DIR="${DATA_DIR:-/var/lib/catguard}"
MODELS_DIR="${DATA_DIR}/models"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

MODEL_FILE="${VARIANT}_640x640_npu1.axmodel"
MODEL_URL="https://huggingface.co/AXERA-TECH/YOLOv8/resolve/main/AX620E/${MODEL_FILE}"
WHEEL_URL="https://github.com/AXERA-TECH/pyaxengine/releases/download/0.1.3-frigate/axengine-0.1.3-py3-none-any.whl"

echo "==> [1/4] Installing pyaxengine + dependencies into ${INSTALL_DIR}/.venv..."
"${INSTALL_DIR}/.venv/bin/pip" install --prefer-binary cffi ml-dtypes
"${INSTALL_DIR}/.venv/bin/pip" install --no-deps --force-reinstall "${WHEEL_URL}"

# Ensure linker cache includes AX630C shared libraries
if [ -d /soc/lib ] && [ ! -f /etc/ld.so.conf.d/axera-soc.conf ]; then
  echo "/soc/lib" > /etc/ld.so.conf.d/axera-soc.conf
  ldconfig || true
fi

echo "==> [2/4] Downloading ${MODEL_FILE} (640x640 W8A16 npu1)..."
mkdir -p "${MODELS_DIR}"
# Remove any previously active npu1 model so the newly requested variant is selected
rm -f "${MODELS_DIR}"/yolov8*_640x640_npu1.axmodel
wget -q --show-progress -O "${MODELS_DIR}/${MODEL_FILE}.tmp" "${MODEL_URL}"
mv "${MODELS_DIR}/${MODEL_FILE}.tmp" "${MODELS_DIR}/${MODEL_FILE}"
ls -lh "${MODELS_DIR}/${MODEL_FILE}"

echo "==> [3/4] Syncing CatGuard code & systemd service..."
cp -r "${SCRIPT_DIR}/catguard" "${INSTALL_DIR}/"
cp "${SCRIPT_DIR}/deploy/catguard.service" /etc/systemd/system/catguard.service
systemctl daemon-reload
systemctl restart catguard.service

echo "==> [4/4] Waiting 6s and verifying active detector engine..."
sleep 6
if command -v curl >/dev/null 2>&1; then
  curl -s http://127.0.0.1:8080/api/status | python3 -m json.tool | grep -E '"detector_engine"|"model"|"frame_size"|"axengine_error"|"connected"' || true
fi

echo ""
echo "============================================================"
echo "Upgrade complete! Hard-refresh your CatGuard portal."
echo "Check live logs: journalctl -u catguard -n 40 --no-pager"
echo "============================================================"

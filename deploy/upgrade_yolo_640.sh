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

echo "==> [1/4] Ensuring pyaxengine & AX630C /opt/lib library registration..."
if ! "${INSTALL_DIR}/.venv/bin/python" -c "import cffi, ml_dtypes" 2>/dev/null; then
  "${INSTALL_DIR}/.venv/bin/pip" install --prefer-binary cffi ml-dtypes
fi
if ! "${INSTALL_DIR}/.venv/bin/python" -c "import importlib.util; assert importlib.util.find_spec('axengine')" 2>/dev/null; then
  "${INSTALL_DIR}/.venv/bin/pip" install --no-deps --force-reinstall "${WHEEL_URL}"
fi

# Register /opt/lib (and /soc/lib if present) with ldconfig so ctypes.util.find_library finds libax_sys.so
for libdir in /opt/lib /soc/lib; do
  if [ -d "${libdir}" ]; then
    conf="/etc/ld.so.conf.d/axera-$(basename "${libdir}").conf"
    if [ ! -f "${conf}" ]; then
      echo "${libdir}" > "${conf}"
    fi
  fi
done
ldconfig || true

echo "==> [2/4] Ensuring ${MODEL_FILE} (640x640 W8A16 npu1)..."
mkdir -p "${MODELS_DIR}"
# Remove other variants so the requested one is active
for f in "${MODELS_DIR}"/yolov8*_640x640_npu1.axmodel; do
  [ -e "${f}" ] || continue
  if [ "$(basename "${f}")" != "${MODEL_FILE}" ]; then
    rm -f "${f}"
  fi
done

if [ -s "${MODELS_DIR}/${MODEL_FILE}" ] && [ "$(stat -c%s "${MODELS_DIR}/${MODEL_FILE}")" -gt 1000000 ]; then
  echo "Model already downloaded: ${MODELS_DIR}/${MODEL_FILE}"
else
  wget -q --show-progress -O "${MODELS_DIR}/${MODEL_FILE}.tmp" "${MODEL_URL}"
  mv "${MODELS_DIR}/${MODEL_FILE}.tmp" "${MODELS_DIR}/${MODEL_FILE}"
fi
ls -lh "${MODELS_DIR}/${MODEL_FILE}"

echo "==> [3/4] Syncing CatGuard code & systemd service..."
cp -r "${SCRIPT_DIR}/catguard" "${INSTALL_DIR}/"
cp "${SCRIPT_DIR}/deploy/catguard.service" /etc/systemd/system/catguard.service
systemctl daemon-reload
systemctl restart catguard.service

echo "==> [4/4] Waiting for CatGuard + AXEngine to initialize..."
for i in $(seq 1 18); do
  sleep 1
  OUT="$(python3 -c '
import json, urllib.request
data = json.loads(urllib.request.urlopen("http://127.0.0.1:8080/api/status", timeout=2).read())
hw = data.get("hardware", {})
if hw.get("connected"):
    print(json.dumps({k: hw.get(k) for k in ("detector_engine", "model", "frame_size", "connected", "axengine_error")}, indent=2))
' 2>/dev/null || true)"
  if [ -n "${OUT}" ]; then
    echo "${OUT}"
    break
  fi
done

echo ""
echo "============================================================"
echo "Upgrade complete! Hard-refresh your CatGuard portal."
echo "Check live logs: journalctl -u catguard -n 40 --no-pager"
echo "============================================================"

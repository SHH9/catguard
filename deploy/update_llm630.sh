#!/usr/bin/env bash
# Fast 5-second CatGuard code update on M5Stack LLM630 (skips apt & venv rebuild)
set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-/opt/catguard}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> Copying updated CatGuard files to ${INSTALL_DIR}..."
cp -r "${SCRIPT_DIR}/catguard" "${SCRIPT_DIR}/requirements.txt" "${SCRIPT_DIR}/pyproject.toml" "${INSTALL_DIR}/"
cp "${SCRIPT_DIR}/deploy/catguard.service" /etc/systemd/system/catguard.service

echo "==> Restarting catguard service..."
systemctl daemon-reload
systemctl restart catguard.service

echo "Done! CatGuard restarted with the latest code and sound profiles."
echo "Logs: journalctl -u catguard -n 25 --no-pager"

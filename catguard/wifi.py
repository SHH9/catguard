"""Lightweight Linux Wi-Fi signal strength (RSSI / quality / SSID) monitor."""

from __future__ import annotations

import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

_PROC_WIRELESS = Path("/proc/net/wireless")


def rssi_to_quality(rssi_dbm: int) -> tuple[int, str]:
    """Convert Wi-Fi RSSI in dBm to (quality_pct 0..100, rating)."""
    pct = int(round(max(0.0, min(100.0, (rssi_dbm + 90) * 2.5))))
    if rssi_dbm >= -55:
        rating = "excellent"
    elif rssi_dbm >= -67:
        rating = "good"
    elif rssi_dbm >= -75:
        rating = "fair"
    else:
        rating = "weak"
    return pct, rating


def parse_proc_net_wireless(text: str) -> dict[str, Any] | None:
    """Parse Linux /proc/net/wireless text for the first active wireless interface."""
    for raw_line in text.splitlines()[2:]:
        line = raw_line.strip()
        if ":" not in line:
            continue
        iface, rest = line.split(":", 1)
        iface = iface.strip()
        parts = rest.split()
        if len(parts) < 3:
            continue
        try:
            link_val = float(parts[1].rstrip("."))
            level_val = float(parts[2].rstrip("."))
        except ValueError:
            continue

        rssi_dbm: int | None = None
        if level_val < 0:
            rssi_dbm = int(round(level_val))
        elif 128 < level_val <= 255:
            # Kernel drivers sometimes expose signed dBm as unsigned byte (val - 256)
            rssi_dbm = int(round(level_val - 256))

        if rssi_dbm is not None and -110 <= rssi_dbm <= -10:
            pct, rating = rssi_to_quality(rssi_dbm)
            return {
                "connected": True,
                "interface": iface,
                "rssi_dbm": rssi_dbm,
                "quality_pct": pct,
                "rating": rating,
            }

        if link_val > 0:
            pct = int(round(min(100.0, (link_val / 70.0) * 100.0 if link_val <= 70 else link_val)))
            est_rssi = int(round(-90.0 + pct / 2.5))
            _, rating = rssi_to_quality(est_rssi)
            return {
                "connected": True,
                "interface": iface,
                "rssi_dbm": est_rssi,
                "quality_pct": pct,
                "rating": rating,
            }
    return None


def parse_iw_link(text: str) -> dict[str, Any] | None:
    """Parse `iw dev <iface> link` output for SSID, RSSI dBm, and tx bitrate."""
    if not text or "Not connected." in text:
        return None
    ssid_m = re.search(r"SSID:\s*(.+)", text)
    sig_m = re.search(r"signal:\s*(-?\d+)\s*dBm", text)
    tx_m = re.search(r"tx bitrate:\s*([^\n]+)", text)
    if not sig_m and not ssid_m:
        return None
    out: dict[str, Any] = {"connected": True}
    if ssid_m:
        out["ssid"] = ssid_m.group(1).strip()
    if sig_m:
        rssi = int(sig_m.group(1))
        pct, rating = rssi_to_quality(rssi)
        out["rssi_dbm"] = rssi
        out["quality_pct"] = pct
        out["rating"] = rating
    if tx_m:
        out["tx_bitrate"] = tx_m.group(1).strip()
    return out


def _probe_iw_details(interface: str | None) -> dict[str, Any] | None:
    ifaces = [interface] if interface else ["wlan0", "wlan1", "wlp1s0"]
    for iface in ifaces:
        try:
            proc = subprocess.run(
                ["iw", "dev", iface, "link"],
                capture_output=True,
                text=True,
                timeout=0.8,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if proc.returncode == 0 and proc.stdout:
            parsed = parse_iw_link(proc.stdout)
            if parsed:
                parsed["interface"] = iface
                return parsed
    return None


def _probe_iwconfig(interface: str | None) -> dict[str, Any] | None:
    cmd = ["iwconfig", interface] if interface else ["iwconfig"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=0.8, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    sig_m = re.search(r"Signal level=\s*(-?\d+)\s*dBm", proc.stdout)
    essid_m = re.search(r'ESSID:"([^"]+)"', proc.stdout)
    if not sig_m:
        return None
    rssi = int(sig_m.group(1))
    pct, rating = rssi_to_quality(rssi)
    out: dict[str, Any] = {
        "connected": True,
        "rssi_dbm": rssi,
        "quality_pct": pct,
        "rating": rating,
    }
    if interface:
        out["interface"] = interface
    if essid_m:
        out["ssid"] = essid_m.group(1).strip()
    return out


class WiFiSignalMonitor:
    """Cached, thread-safe Wi-Fi RSSI monitor with zero per-frame overhead."""

    def __init__(self, refresh_interval_s: float = 5.0) -> None:
        self._refresh_interval_s = max(1.0, float(refresh_interval_s))
        self._lock = threading.Lock()
        self._last_ts = 0.0
        self._cached: dict[str, Any] = {
            "connected": False,
            "interface": None,
            "ssid": None,
            "rssi_dbm": None,
            "quality_pct": None,
            "rating": "unknown",
        }

    def get_snapshot(self, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            if not force and self._last_ts > 0.0 and (now - self._last_ts) < self._refresh_interval_s:
                return dict(self._cached)

        fresh = self._sample()
        with self._lock:
            self._cached = fresh
            self._last_ts = now
            return dict(fresh)

    @staticmethod
    def _sample() -> dict[str, Any]:
        info: dict[str, Any] = {
            "connected": False,
            "interface": None,
            "ssid": None,
            "rssi_dbm": None,
            "quality_pct": None,
            "rating": "unknown",
        }

        if _PROC_WIRELESS.is_file():
            try:
                parsed = parse_proc_net_wireless(_PROC_WIRELESS.read_text(encoding="utf-8", errors="ignore"))
                if parsed:
                    info.update(parsed)
            except OSError:
                pass

        iw_info = _probe_iw_details(info.get("interface"))
        if iw_info:
            info.update(iw_info)
        elif not info["connected"]:
            iwc = _probe_iwconfig(info.get("interface"))
            if iwc:
                info.update(iwc)

        return info

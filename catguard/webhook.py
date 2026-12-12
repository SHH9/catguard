"""Asynchronous Home Assistant / HTTP webhook notifier for CatGuard."""

from __future__ import annotations

import json
import logging
import queue
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


def _validate_url(url: str) -> str:
    cleaned = url.strip()
    if not cleaned:
        raise ValueError("Webhook URL is empty")
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise ValueError("Webhook URL must start with http:// or https://")
    return cleaned


class WebhookNotifier:
    """Non-blocking HTTP JSON webhook sender (zero latency impact on detection loop)."""

    def __init__(self, timeout_s: float = 5.0) -> None:
        self.timeout_s = timeout_s
        self._queue: queue.Queue[tuple[str, dict[str, Any], str] | None] = queue.Queue(maxsize=32)
        self._stop_event = threading.Event()
        self._worker = threading.Thread(target=self._run_worker, name="catguard-webhook", daemon=True)
        self._worker.start()

        self._status_lock = threading.Lock()
        self._last_result: dict[str, Any] | None = None

    def stop(self) -> None:
        self._stop_event.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        self._worker.join(timeout=2.0)

    def last_status(self) -> dict[str, Any] | None:
        with self._status_lock:
            return dict(self._last_result) if self._last_result else None

    def send_async(self, url: str, payload: dict[str, Any], *, bearer_token: str = "") -> None:
        """Queue a webhook POST to run in the background without blocking detection."""
        cleaned = url.strip()
        if not cleaned:
            return
        body = dict(payload)
        body.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
        try:
            self._queue.put_nowait((cleaned, body, bearer_token.strip()))
        except queue.Full:
            logger.warning("Webhook queue full; dropping event %s", body.get("event"))

    def send_sync(self, url: str, payload: dict[str, Any], *, bearer_token: str = "") -> dict[str, Any]:
        """Execute a webhook POST synchronously (used by the Test Webhook button)."""
        cleaned = _validate_url(url)
        body = dict(payload)
        body.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
        return self._dispatch(cleaned, body, bearer_token.strip(), max_attempts=1)

    def _run_worker(self) -> None:
        while not self._stop_event.is_set():
            try:
                item = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if item is None:
                break
            url, payload, token = item
            try:
                self._dispatch(url, payload, token, max_attempts=3)
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("Unexpected webhook worker error: %s", exc)

    def _dispatch(
        self,
        url: str,
        payload: dict[str, Any],
        bearer_token: str,
        *,
        max_attempts: int = 1,
    ) -> dict[str, Any]:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "CatGuard/1.0",
        }
        if bearer_token:
            headers["Authorization"] = f"Bearer {bearer_token}"

        result: dict[str, Any] = {
            "ok": False,
            "status_code": None,
            "latency_ms": 0.0,
            "event": payload.get("event"),
            "error": "not attempted",
            "at": datetime.now(timezone.utc).isoformat(),
        }

        for attempt in range(1, max(1, max_attempts) + 1):
            t0 = time.monotonic()
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            retryable = False
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                    code = int(getattr(resp, "status", 200))
                    latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
                    ok = 200 <= code < 300
                    result = {
                        "ok": ok,
                        "status_code": code,
                        "latency_ms": latency_ms,
                        "event": payload.get("event"),
                        "error": None if ok else f"HTTP {code}",
                        "at": datetime.now(timezone.utc).isoformat(),
                    }
                    logger.info("Webhook %s -> HTTP %d (%.1f ms)", payload.get("event"), code, latency_ms)
                    if ok:
                        break
                    retryable = code >= 500
            except urllib.error.HTTPError as exc:
                latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
                code = int(exc.code)
                result = {
                    "ok": False,
                    "status_code": code,
                    "latency_ms": latency_ms,
                    "event": payload.get("event"),
                    "error": f"HTTP {code}: {exc.reason}",
                    "at": datetime.now(timezone.utc).isoformat(),
                }
                retryable = code >= 500
                logger.warning(
                    "Webhook %s failed (attempt %d/%d): HTTP %d %s",
                    payload.get("event"),
                    attempt,
                    max_attempts,
                    code,
                    exc.reason,
                )
            except Exception as exc:
                latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
                result = {
                    "ok": False,
                    "status_code": None,
                    "latency_ms": latency_ms,
                    "event": payload.get("event"),
                    "error": str(exc),
                    "at": datetime.now(timezone.utc).isoformat(),
                }
                retryable = True
                logger.warning(
                    "Webhook %s failed (attempt %d/%d): %s",
                    payload.get("event"),
                    attempt,
                    max_attempts,
                    exc,
                )

            if retryable and attempt < max_attempts and not self._stop_event.is_set():
                backoff = 1.0 if attempt == 1 else 2.5
                self._stop_event.wait(timeout=backoff)
            else:
                break

        with self._status_lock:
            self._last_result = result
        return result

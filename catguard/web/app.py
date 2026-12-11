"""FastAPI REST API, MJPEG live stream, WebSocket telemetry, and clip server."""

from __future__ import annotations

import asyncio
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..backends.demo import DemoBackend
from ..config import Zone
from ..engine import CatGuardEngine

STATIC_DIR = Path(__file__).parent / "static"


class SettingsPatch(BaseModel):
    armed: bool | None = None
    confidence_threshold: float | None = Field(default=None, ge=0.1, le=0.95)
    confirm_frames: int | None = Field(default=None, ge=1, le=10)
    trigger_mode: str | None = None
    overlap_threshold: float | None = Field(default=None, ge=0.02, le=0.9)
    target_classes: str | None = None
    hiss_profile: str | None = None
    hiss_volume: float | None = Field(default=None, ge=0.0, le=1.0)
    burst_interval_s: float | None = Field(default=None, ge=0.4, le=5.0)
    leave_grace_s: float | None = Field(default=None, ge=0.2, le=5.0)
    cooldown_s: float | None = Field(default=None, ge=0.0, le=30.0)
    max_continuous_hiss_s: float | None = Field(default=None, ge=3.0, le=60.0)
    quiet_hours_enabled: bool | None = None
    quiet_start: str | None = None
    quiet_end: str | None = None
    low_light_boost: bool | None = None
    camera_orientation: str | None = None
    record_clips: bool | None = None
    pre_roll_s: float | None = Field(default=None, ge=0.5, le=10.0)
    post_roll_s: float | None = Field(default=None, ge=0.5, le=10.0)
    max_clip_s: float | None = Field(default=None, ge=5.0, le=60.0)
    max_clips_retained: int | None = Field(default=None, ge=10, le=2000)
    webhook_enabled: bool | None = None
    webhook_url: str | None = None
    webhook_on_clear: bool | None = None
    webhook_bearer_token: str | None = None


class DemoPoint(BaseModel):
    x: float | None = None
    y: float | None = None


class DemoOptions(BaseModel):
    night_vision: bool | None = None
    auto_patrol: bool | None = None


def create_app(engine: CatGuardEngine, manage_lifecycle: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if manage_lifecycle:
            engine.start()
        try:
            yield
        finally:
            if manage_lifecycle:
                engine.stop()

    app = FastAPI(title="CatGuard Portal", version="1.0.0", lifespan=lifespan)
    app.state.engine = engine

    @app.middleware("http")
    async def no_cache_ui_assets(request: Request, call_next):
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return response

    # -- Static UI ------------------------------------------------------------------------

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(
            STATIC_DIR / "index.html",
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # -- Live MJPEG Video Stream ----------------------------------------------------------

    @app.get("/api/stream")
    async def video_stream(request: Request) -> StreamingResponse:
        async def frame_generator():
            seq = -1
            while True:
                if await request.is_disconnected():
                    break
                jpg, new_seq = engine.get_latest_jpeg_nowait(seq)
                if jpg is None or new_seq == seq:
                    await asyncio.sleep(0.025)
                    continue
                seq = new_seq
                header = (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Content-Length: "
                    + str(len(jpg)).encode("ascii")
                    + b"\r\n"
                    b"Cache-Control: no-cache\r\n\r\n"
                )
                yield header + jpg + b"\r\n"

        return StreamingResponse(
            frame_generator(),
            media_type="multipart/x-mixed-replace; boundary=frame",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    # -- WebSocket Live Telemetry ---------------------------------------------------------

    @app.websocket("/api/ws")
    async def ws_telemetry(ws: WebSocket) -> None:
        await ws.accept()
        seq = -1
        last_sent = 0.0
        try:
            # Send initial snapshot right away
            snap, seq = engine.get_telemetry_nowait(-1)
            if snap is None:
                snap = engine.get_telemetry()
            await ws.send_json(snap)
            last_sent = asyncio.get_running_loop().time()

            while True:
                snap, new_seq = engine.get_telemetry_nowait(seq)
                now = asyncio.get_running_loop().time()
                if snap is not None and new_seq != seq:
                    seq = new_seq
                    await ws.send_json(snap)
                    last_sent = now
                elif now - last_sent >= 1.0:
                    await ws.send_json(engine.get_telemetry())
                    last_sent = now
                else:
                    await asyncio.sleep(0.04)
        except (WebSocketDisconnect, RuntimeError):
            pass

    # -- Status & Settings ----------------------------------------------------------------

    @app.get("/api/status")
    async def get_status() -> dict[str, Any]:
        return engine.get_status()

    @app.get("/api/settings")
    async def get_settings() -> dict[str, Any]:
        return engine.config_store.get_settings().model_dump()

    @app.patch("/api/settings")
    async def patch_settings(patch: SettingsPatch) -> dict[str, Any]:
        updates = patch.model_dump(exclude_none=True)
        try:
            updated = engine.config_store.update_settings(updates)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        engine.notify_settings_changed()
        return updated.model_dump()

    # -- Zones CRUD -----------------------------------------------------------------------

    @app.get("/api/zones")
    async def list_zones() -> list[dict[str, Any]]:
        return [z.model_dump() for z in engine.config_store.get_zones()]

    @app.put("/api/zones")
    async def replace_zones(zones: list[Zone]) -> list[dict[str, Any]]:
        saved = engine.config_store.set_zones(zones)
        return [z.model_dump() for z in saved]

    @app.post("/api/zones")
    async def upsert_zone(zone: Zone) -> dict[str, Any]:
        saved = engine.config_store.upsert_zone(zone)
        return saved.model_dump()

    @app.delete("/api/zones/{zone_id}")
    async def delete_zone(zone_id: str) -> dict[str, Any]:
        if not engine.config_store.delete_zone(zone_id):
            raise HTTPException(status_code=404, detail="Zone not found")
        return {"deleted": zone_id}

    # -- Actions & Custom Sound -----------------------------------------------------------

    @app.post("/api/actions/test-hiss")
    async def test_hiss(profile: str | None = Query(default=None)) -> dict[str, Any]:
        return engine.trigger_test_hiss(profile=profile)

    @app.get("/api/sounds/{profile}.wav")
    async def get_sound_wav(profile: str) -> FileResponse:
        safe = Path(profile).name
        wav_path = (engine.audio.sounds_dir / f"{safe}.wav").resolve()
        if wav_path.parent != engine.audio.sounds_dir.resolve() or not wav_path.exists():
            raise HTTPException(status_code=404, detail="Sound profile not found")
        return FileResponse(wav_path, media_type="audio/wav", headers={"Cache-Control": "no-store"})

    @app.post("/api/actions/arm")
    async def toggle_arm(armed: bool = Query(...)) -> dict[str, Any]:
        updated = engine.config_store.update_settings({"armed": armed})
        return {"armed": updated.armed}

    @app.post("/api/actions/test-webhook")
    async def test_webhook(payload: dict[str, Any] | None = Body(default=None)) -> dict[str, Any]:
        body = payload or {}
        try:
            return engine.trigger_test_webhook(
                url=body.get("url"),
                bearer_token=body.get("bearer_token"),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/sounds/custom")
    async def upload_custom_sound(file: UploadFile = File(...)) -> dict[str, Any]:
        data = await file.read()
        if len(data) > 5 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="WAV file must be under 5 MB")
        try:
            engine.audio.save_custom_wav(data)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        engine.config_store.update_settings({"hiss_profile": "custom"})
        return {"uploaded": True, "profile": "custom"}

    # -- Events, Reports & Clips ----------------------------------------------------------

    @app.get("/api/events")
    async def list_events(
        limit: int = Query(default=60, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
        zone_id: str | None = Query(default=None),
        days: int | None = Query(default=None, ge=1, le=365),
    ) -> dict[str, Any]:
        events = engine.db.list_events(limit=limit, offset=offset, zone_id=zone_id, days=days)
        return {"events": events, "count": len(events)}

    @app.delete("/api/events/{event_id}")
    async def delete_event(event_id: int) -> dict[str, Any]:
        removed = engine.db.delete_event(event_id)
        if not removed:
            raise HTTPException(status_code=404, detail="Event not found")
        engine.recorder.delete_files(removed.get("clip_filename"), removed.get("thumb_filename"))
        return {"deleted": event_id}

    @app.delete("/api/events")
    async def clear_all_events() -> dict[str, Any]:
        files = engine.db.clear_all_events()
        for clip_fn, thumb_fn in files:
            engine.recorder.delete_files(clip_fn, thumb_fn)
        return {"deleted_count": len(files)}

    @app.get("/api/reports")
    async def get_reports(days: int = Query(default=7, ge=1, le=90)) -> dict[str, Any]:
        return engine.db.get_report(days=days)

    @app.get("/api/reports/export.csv")
    async def export_csv(days: int | None = Query(default=None, ge=1, le=365)) -> PlainTextResponse:
        csv_text = engine.db.export_csv(days=days)
        return PlainTextResponse(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="catguard-report.csv"'},
        )

    @app.get("/api/clips/{filename}")
    async def serve_clip(filename: str, request: Request) -> Response:
        safe_name = Path(filename).name
        clip_path = (engine.recorder.clips_dir / safe_name).resolve()
        if clip_path.parent != engine.recorder.clips_dir.resolve() or not clip_path.exists():
            raise HTTPException(status_code=404, detail="Clip not found")

        content_type = mimetypes.guess_type(str(clip_path))[0] or "application/octet-stream"
        file_size = clip_path.stat().st_size
        range_header = request.headers.get("range")

        if not range_header:
            return FileResponse(clip_path, media_type=content_type, headers={"Accept-Ranges": "bytes"})

        # HTTP Range support for smooth HTML5 video seeking
        try:
            unit, rng = range_header.split("=", 1)
            if unit.strip() != "bytes":
                raise ValueError("Unsupported range unit")
            start_str, end_str = rng.split("-", 1)
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else file_size - 1
            start = max(0, min(start, file_size - 1))
            end = max(start, min(end, file_size - 1))
        except Exception as exc:
            raise HTTPException(status_code=416, detail="Invalid Range header") from exc

        chunk_size = end - start + 1
        with open(clip_path, "rb") as f:
            f.seek(start)
            data = f.read(chunk_size)

        return Response(
            content=data,
            status_code=206,
            media_type=content_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
            },
        )

    # -- Interactive Demo Simulator Controls ----------------------------------------------

    def _require_demo() -> DemoBackend:
        if not isinstance(engine.backend, DemoBackend):
            raise HTTPException(status_code=400, detail="Demo controls are only available in demo mode")
        return engine.backend

    @app.post("/api/demo/spawn")
    async def demo_spawn(pt: DemoPoint | None = None) -> dict[str, Any]:
        demo = _require_demo()
        return demo.spawn_cat(x=pt.x if pt else None, y=pt.y if pt else None)

    @app.post("/api/demo/move")
    async def demo_move(pt: DemoPoint) -> dict[str, Any]:
        demo = _require_demo()
        if pt.x is None or pt.y is None:
            raise HTTPException(status_code=400, detail="x and y are required")
        return demo.move_cat(pt.x, pt.y)

    @app.post("/api/demo/clear")
    async def demo_clear() -> dict[str, Any]:
        return _require_demo().clear_cat()

    @app.post("/api/demo/options")
    async def demo_options(opts: DemoOptions) -> dict[str, Any]:
        return _require_demo().set_options(night_vision=opts.night_vision, auto_patrol=opts.auto_patrol)

    return app

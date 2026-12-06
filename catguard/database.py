"""SQLite storage for cat intrusion events, clips, and analytics reports."""

from __future__ import annotations

import csv
import io
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


class EventDatabase:
    """Thread-safe SQLite store for intrusion events and clip metadata."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at REAL NOT NULL,
                    ended_at REAL,
                    duration_s REAL DEFAULT 0.0,
                    zone_id TEXT NOT NULL,
                    zone_name TEXT NOT NULL,
                    max_confidence REAL NOT NULL,
                    hiss_bursts INTEGER DEFAULT 0,
                    deterred INTEGER DEFAULT 1,
                    night_mode INTEGER DEFAULT 0,
                    clip_filename TEXT,
                    thumb_filename TEXT,
                    notes TEXT DEFAULT ''
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_started_at ON events(started_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_events_zone_id ON events(zone_id)")

    def create_event(
        self,
        *,
        started_at: float,
        zone_id: str,
        zone_name: str,
        max_confidence: float,
        night_mode: bool,
    ) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO events (started_at, zone_id, zone_name, max_confidence, hiss_bursts, deterred, night_mode)
                VALUES (?, ?, ?, ?, 0, 1, ?)
                """,
                (started_at, zone_id, zone_name, float(max_confidence), 1 if night_mode else 0),
            )
            return int(cur.lastrowid)

    def finish_event(
        self,
        event_id: int,
        *,
        ended_at: float,
        duration_s: float,
        max_confidence: float,
        hiss_bursts: int,
        deterred: bool,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE events
                SET ended_at = ?, duration_s = ?, max_confidence = ?, hiss_bursts = ?, deterred = ?
                WHERE id = ?
                """,
                (ended_at, round(duration_s, 2), float(max_confidence), int(hiss_bursts), 1 if deterred else 0, event_id),
            )

    def attach_clip(self, event_id: int, clip_filename: str | None, thumb_filename: str | None) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE events
                SET clip_filename = COALESCE(?, clip_filename),
                    thumb_filename = COALESCE(?, thumb_filename)
                WHERE id = ?
                """,
                (clip_filename, thumb_filename, event_id),
            )

    def list_events(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        zone_id: str | None = None,
        days: int | None = None,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if zone_id:
            clauses.append("zone_id = ?")
            params.append(zone_id)
        if days is not None and days > 0:
            cutoff = time.time() - days * 86400
            clauses.append("started_at >= ?")
            params.append(cutoff)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM events {where} ORDER BY started_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def get_event(self, event_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
            return self._row_to_dict(row) if row else None

    def delete_event(self, event_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
            return self._row_to_dict(row)

    def clear_all_events(self) -> list[tuple[str | None, str | None]]:
        """Delete all events and return their (clip_filename, thumb_filename) pairs for file cleanup."""
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT clip_filename, thumb_filename FROM events").fetchall()
            conn.execute("DELETE FROM events")
            return [(r["clip_filename"], r["thumb_filename"]) for r in rows]

    def prune_old_clips(self, max_retained: int) -> list[tuple[str | None, str | None]]:
        """Clear clip references beyond the newest `max_retained` clipped events.

        Returns list of (clip_filename, thumb_filename) removed from DB for file cleanup.
        """
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, clip_filename, thumb_filename
                FROM events
                WHERE clip_filename IS NOT NULL
                ORDER BY started_at DESC
                LIMIT -1 OFFSET ?
                """,
                (max_retained,),
            ).fetchall()
            removed: list[tuple[str | None, str | None]] = []
            for r in rows:
                removed.append((r["clip_filename"], r["thumb_filename"]))
                conn.execute(
                    "UPDATE events SET clip_filename = NULL, thumb_filename = NULL WHERE id = ?",
                    (r["id"],),
                )
            return removed

    def get_report(self, days: int = 7) -> dict[str, Any]:
        """Compute summary KPIs, hourly distribution, daily trend, and zone breakdown."""
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        period_start = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()

        with self._lock, self._connect() as conn:
            all_rows = conn.execute(
                "SELECT * FROM events WHERE started_at >= ? ORDER BY started_at ASC",
                (period_start,),
            ).fetchall()
            total_all_time = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

        today_count = 0
        period_count = len(all_rows)
        night_count = 0
        durations: list[float] = []
        total_bursts = 0
        by_hour = [0] * 24
        by_zone: dict[str, dict[str, Any]] = {}

        # Pre-populate daily buckets
        daily_map: dict[str, int] = {}
        for i in range(days):
            day_str = (now - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d")
            daily_map[day_str] = 0

        for r in all_rows:
            ts = float(r["started_at"])
            dt = datetime.fromtimestamp(ts)
            if ts >= today_start:
                today_count += 1
            if r["night_mode"]:
                night_count += 1
            dur = float(r["duration_s"] or 0.0)
            if dur > 0:
                durations.append(dur)
            total_bursts += int(r["hiss_bursts"] or 0)
            by_hour[dt.hour] += 1

            day_key = dt.strftime("%Y-%m-%d")
            if day_key in daily_map:
                daily_map[day_key] += 1

            zname = r["zone_name"]
            if zname not in by_zone:
                by_zone[zname] = {"zone_name": zname, "count": 0, "avg_duration_s": 0.0, "_sum": 0.0}
            by_zone[zname]["count"] += 1
            by_zone[zname]["_sum"] += dur

        zones_summary = []
        for item in sorted(by_zone.values(), key=lambda x: x["count"], reverse=True):
            cnt = item["count"]
            zones_summary.append(
                {
                    "zone_name": item["zone_name"],
                    "count": cnt,
                    "avg_duration_s": round(item["_sum"] / cnt, 2) if cnt else 0.0,
                }
            )

        avg_duration = round(sum(durations) / len(durations), 2) if durations else 0.0
        peak_hour = max(range(24), key=lambda h: by_hour[h]) if period_count > 0 else None

        return {
            "days": days,
            "today_count": today_count,
            "period_count": period_count,
            "total_all_time": int(total_all_time),
            "night_count": night_count,
            "night_pct": round((night_count / period_count) * 100, 1) if period_count else 0.0,
            "avg_deterrence_s": avg_duration,
            "total_hiss_bursts": total_bursts,
            "peak_hour": peak_hour,
            "by_hour": by_hour,
            "daily": [{"date": d, "count": c} for d, c in daily_map.items()],
            "by_zone": zones_summary,
        }

    def export_csv(self, days: int | None = None) -> str:
        events = self.list_events(limit=5000, days=days)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "started_iso",
                "ended_iso",
                "duration_s",
                "zone_name",
                "max_confidence",
                "hiss_bursts",
                "deterred",
                "night_mode",
                "clip_filename",
            ]
        )
        for ev in events:
            writer.writerow(
                [
                    ev["id"],
                    ev["started_iso"],
                    ev["ended_iso"] or "",
                    ev["duration_s"],
                    ev["zone_name"],
                    ev["max_confidence"],
                    ev["hiss_bursts"],
                    ev["deterred"],
                    ev["night_mode"],
                    ev["clip_filename"] or "",
                ]
            )
        return buf.getvalue()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        started = float(row["started_at"])
        ended = float(row["ended_at"]) if row["ended_at"] is not None else None
        return {
            "id": int(row["id"]),
            "started_at": started,
            "started_iso": datetime.fromtimestamp(started).isoformat(timespec="seconds"),
            "ended_at": ended,
            "ended_iso": datetime.fromtimestamp(ended).isoformat(timespec="seconds") if ended else None,
            "duration_s": float(row["duration_s"] or 0.0),
            "zone_id": row["zone_id"],
            "zone_name": row["zone_name"],
            "max_confidence": round(float(row["max_confidence"]), 3),
            "hiss_bursts": int(row["hiss_bursts"] or 0),
            "deterred": bool(row["deterred"]),
            "night_mode": bool(row["night_mode"]),
            "clip_filename": row["clip_filename"],
            "thumb_filename": row["thumb_filename"],
            "clip_url": f"/api/clips/{row['clip_filename']}" if row["clip_filename"] else None,
            "thumb_url": f"/api/clips/{row['thumb_filename']}" if row["thumb_filename"] else None,
        }

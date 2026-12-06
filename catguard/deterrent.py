"""Fast deterministic state machine for instant cat deterrence until departure."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from .config import RuntimeSettings, Zone
from .geometry import Detection


class DeterrentState(str, Enum):
    IDLE = "idle"
    CONFIRMING = "confirming"
    DETERRING = "deterring"
    COOLDOWN = "cooldown"
    DISARMED = "disarmed"
    QUIET = "quiet"


@dataclass
class StepOutcome:
    """Actions requested by the state machine on a single detection frame."""

    state: DeterrentState
    trigger_hiss: bool = False
    event_started: bool = False
    event_ended: bool = False
    active_zone: Zone | None = None
    max_confidence: float = 0.0
    event_started_wall: float = 0.0
    event_ended_wall: float = 0.0
    duration_s: float = 0.0
    hiss_bursts: int = 0
    deterred: bool = True


def is_in_quiet_hours(settings: RuntimeSettings, now_dt: datetime | None = None) -> bool:
    """Return True if quiet hours are enabled and current local time falls within them."""
    if not settings.quiet_hours_enabled:
        return False
    dt = now_dt or datetime.now()
    try:
        sh, sm = map(int, settings.quiet_start.split(":"))
        eh, em = map(int, settings.quiet_end.split(":"))
    except ValueError:
        return False

    cur_m = dt.hour * 60 + dt.minute
    start_m = sh * 60 + sm
    end_m = eh * 60 + em
    if start_m <= end_m:
        return start_m <= cur_m < end_m
    # Spans midnight (e.g. 23:00 -> 06:30)
    return cur_m >= start_m or cur_m < end_m


class DeterrentController:
    """Tracks cat presence in deterrent zones and schedules hiss bursts until departure."""

    def __init__(self) -> None:
        self.state: DeterrentState = DeterrentState.IDLE
        self._confirm_streak = 0
        self._active_zone: Zone | None = None
        self._max_conf = 0.0
        self._event_start_mono = 0.0
        self._event_start_wall = 0.0
        self._last_seen_mono = 0.0
        self._last_hiss_mono = 0.0
        self._cooldown_until_mono = 0.0
        self._hiss_bursts = 0

    def step(
        self,
        matches: list[tuple[Detection, Zone]],
        settings: RuntimeSettings,
        now_mono: float | None = None,
        now_wall: float | None = None,
        now_dt: datetime | None = None,
    ) -> StepOutcome:
        mono = now_mono if now_mono is not None else time.monotonic()
        wall = now_wall if now_wall is not None else time.time()

        # Disarmed or quiet hours check
        if not settings.armed:
            outcome = self._abort_if_deterring(mono, wall, DeterrentState.DISARMED)
            self.state = DeterrentState.DISARMED
            return outcome

        if is_in_quiet_hours(settings, now_dt=now_dt):
            outcome = self._abort_if_deterring(mono, wall, DeterrentState.QUIET)
            self.state = DeterrentState.QUIET
            return outcome

        if self.state in (DeterrentState.DISARMED, DeterrentState.QUIET):
            self.state = DeterrentState.IDLE

        has_cat = len(matches) > 0
        best_det: Detection | None = None
        best_zone: Zone | None = None
        if has_cat:
            best_det, best_zone = max(matches, key=lambda pair: pair[0].confidence)

        # Handle active cooldown
        if self.state == DeterrentState.COOLDOWN:
            if mono < self._cooldown_until_mono:
                return StepOutcome(state=DeterrentState.COOLDOWN)
            self.state = DeterrentState.IDLE

        # IDLE / CONFIRMING -> DETERRING
        if self.state in (DeterrentState.IDLE, DeterrentState.CONFIRMING):
            if has_cat and best_det and best_zone:
                self._confirm_streak += 1
                self._active_zone = best_zone
                self._max_conf = max(self._max_conf, best_det.confidence)
                if self._confirm_streak >= settings.confirm_frames:
                    # Immediate trigger!
                    self.state = DeterrentState.DETERRING
                    self._event_start_mono = mono
                    self._event_start_wall = wall
                    self._last_seen_mono = mono
                    self._last_hiss_mono = mono
                    self._hiss_bursts = 1
                    return StepOutcome(
                        state=self.state,
                        trigger_hiss=True,
                        event_started=True,
                        active_zone=self._active_zone,
                        max_confidence=self._max_conf,
                        event_started_wall=self._event_start_wall,
                        hiss_bursts=self._hiss_bursts,
                    )
                self.state = DeterrentState.CONFIRMING
                return StepOutcome(
                    state=self.state,
                    active_zone=self._active_zone,
                    max_confidence=self._max_conf,
                )
            else:
                self._confirm_streak = 0
                self._active_zone = None
                self._max_conf = 0.0
                self.state = DeterrentState.IDLE
                return StepOutcome(state=self.state)

        # DETERRING -> keep hissing until cat leaves (+ leave_grace_s) or safety cap reached
        if self.state == DeterrentState.DETERRING:
            if has_cat and best_det and best_zone:
                self._last_seen_mono = mono
                self._max_conf = max(self._max_conf, best_det.confidence)
                if self._active_zone is None:
                    self._active_zone = best_zone

            elapsed_total = mono - self._event_start_mono
            time_since_seen = mono - self._last_seen_mono

            cat_left = time_since_seen >= settings.leave_grace_s
            safety_cutoff = elapsed_total >= settings.max_continuous_hiss_s

            if cat_left or safety_cutoff:
                # Calculate actual time on surface (excluding trailing grace delay when cat left)
                effective_dur = max(0.2, (self._last_seen_mono - self._event_start_mono) if cat_left else elapsed_total)
                outcome = StepOutcome(
                    state=DeterrentState.COOLDOWN if settings.cooldown_s > 0 else DeterrentState.IDLE,
                    event_ended=True,
                    active_zone=self._active_zone,
                    max_confidence=self._max_conf,
                    event_started_wall=self._event_start_wall,
                    event_ended_wall=wall,
                    duration_s=effective_dur,
                    hiss_bursts=self._hiss_bursts,
                    deterred=cat_left,
                )
                self._reset_session()
                if settings.cooldown_s > 0:
                    self.state = DeterrentState.COOLDOWN
                    self._cooldown_until_mono = mono + settings.cooldown_s
                else:
                    self.state = DeterrentState.IDLE
                return outcome

            # Still present (or within brief grace period) — pulse hiss at burst_interval_s
            trigger = False
            if has_cat and (mono - self._last_hiss_mono) >= settings.burst_interval_s:
                self._last_hiss_mono = mono
                self._hiss_bursts += 1
                trigger = True

            return StepOutcome(
                state=self.state,
                trigger_hiss=trigger,
                active_zone=self._active_zone,
                max_confidence=self._max_conf,
                event_started_wall=self._event_start_wall,
                duration_s=elapsed_total,
                hiss_bursts=self._hiss_bursts,
            )

        return StepOutcome(state=self.state)

    def _abort_if_deterring(self, mono: float, wall: float, next_state: DeterrentState) -> StepOutcome:
        if self.state == DeterrentState.DETERRING:
            dur = max(0.1, mono - self._event_start_mono)
            outcome = StepOutcome(
                state=next_state,
                event_ended=True,
                active_zone=self._active_zone,
                max_confidence=self._max_conf,
                event_started_wall=self._event_start_wall,
                event_ended_wall=wall,
                duration_s=dur,
                hiss_bursts=self._hiss_bursts,
                deterred=False,
            )
            self._reset_session()
            return outcome
        self._confirm_streak = 0
        return StepOutcome(state=next_state)

    def _reset_session(self) -> None:
        self._confirm_streak = 0
        self._active_zone = None
        self._max_conf = 0.0
        self._event_start_mono = 0.0
        self._event_start_wall = 0.0
        self._last_seen_mono = 0.0
        self._last_hiss_mono = 0.0
        self._hiss_bursts = 0

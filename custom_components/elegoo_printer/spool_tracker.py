"""
Estimated filament remaining per Canvas tray.

The printer reports no spool weight, so remaining filament is worked out by
subtracting what each print uses. A print is billed as it runs: the file's
total grams (from the printer's file detail) times the rise in percent
complete, charged to whichever tray is feeding at that moment. The printer's
percent complete follows the G-code's extrusion closely (within about one
percent at the run-out points checked), so this works for stopped prints, for
auto-refill switching trays mid-print and for prints sent from any slicer.

This module has no Home Assistant imports, so it can be tested on its own.
The integration feeds it a ``TrackerInput`` after each status update and
persists ``as_dict()``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import monotonic
from typing import Any

TRAY_COUNT = 4
DEFAULT_SPOOL_WEIGHT = 1000.0
DEFAULT_USAGE_FACTOR = 1.0
STORAGE_VERSION = 1
# The printer can report the feeding tray empty for about 30 s mid-print while it
# carries on printing from it. Wait this long before calling that a run-out.
EMPTY_GRACE_SECONDS = 180.0


@dataclass
class TrackerInput:
    """One status snapshot, reduced to what the tracker needs."""

    # True while a job is running (printing, paused, levelling and so on).
    job_active: bool = False
    # True once the printer reports the job as complete.
    job_complete: bool = False
    # True once the printer reports the job as stopped or cancelled.
    job_stopped: bool = False
    # True while the printer is pausing or paused, as it is at a real run-out.
    job_paused: bool = False
    job_key: str | None = None
    filename: str | None = None
    percent: float | None = None
    # Planned grams for the whole file, None until the file detail arrives.
    total_grams: float | None = None
    # 0-based tray feeding the nozzle, None when unknown.
    active_tray: int | None = None
    # 0-based tray index -> filament present. Missing trays are unknown.
    trays_loaded: dict[int, bool] = field(default_factory=dict)


@dataclass
class TrayState:
    """Remaining filament for one tray."""

    remaining: float | None = None
    spool_weight: float | None = None
    used: float = 0.0
    loaded_at: str | None = None
    last_runout_used: float | None = None
    loaded: bool | None = None

    def as_dict(self) -> dict[str, Any]:
        """Serialise for storage."""
        return {
            "remaining": self.remaining,
            "spool_weight": self.spool_weight,
            "used": self.used,
            "loaded_at": self.loaded_at,
            "last_runout_used": self.last_runout_used,
            "loaded": self.loaded,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrayState:
        """Restore from storage."""
        return cls(
            remaining=data.get("remaining"),
            spool_weight=data.get("spool_weight"),
            used=float(data.get("used") or 0.0),
            loaded_at=data.get("loaded_at"),
            last_runout_used=data.get("last_runout_used"),
            loaded=data.get("loaded"),
        )


@dataclass
class JobState:
    """Billing progress of the current or last print."""

    key: str | None = None
    filename: str | None = None
    billed_percent: float = 0.0
    finished: bool = False
    # 0-based tray -> grams billed to it for this job
    per_tray: dict[int, float] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Serialise for storage."""
        return {
            "key": self.key,
            "filename": self.filename,
            "billed_percent": self.billed_percent,
            "finished": self.finished,
            "per_tray": {str(k): v for k, v in self.per_tray.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JobState:
        """Restore from storage."""
        return cls(
            key=data.get("key"),
            filename=data.get("filename"),
            billed_percent=float(data.get("billed_percent") or 0.0),
            finished=bool(data.get("finished", False)),
            per_tray={
                int(k): float(v) for k, v in (data.get("per_tray") or {}).items()
            },
        )


@dataclass
class TrackerEvents:
    """What happened in one update, for notifications."""

    changed: bool = False
    loaded: list[int] = field(default_factory=list)
    ran_out: list[int] = field(default_factory=list)
    # Trays that briefly read empty while still feeding (see EMPTY_GRACE_SECONDS)
    empty_reports: list[int] = field(default_factory=list)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class SpoolTracker:
    """Tracks estimated filament remaining in each Canvas tray."""

    def __init__(self) -> None:
        """Start with every tray unknown."""
        self.trays: list[TrayState] = [TrayState() for _ in range(TRAY_COUNT)]
        self.job = JobState()
        self.new_spool_weight: float = DEFAULT_SPOOL_WEIGHT
        self.usage_factor: float = DEFAULT_USAGE_FACTOR
        # Tray last seen feeding; the printer can stop naming it for a moment.
        self._feeding: int | None = None
        # 0-based tray -> when it was first reported empty while feeding
        self._empty_since: dict[int, float] = {}
        # 0-based tray -> brief empty reports during the current job
        self.empty_reports: dict[int, int] = {}

    # --- persistence -------------------------------------------------------

    def as_dict(self) -> dict[str, Any]:
        """Serialise everything for storage."""
        return {
            "trays": [t.as_dict() for t in self.trays],
            "job": self.job.as_dict(),
            "new_spool_weight": self.new_spool_weight,
            "usage_factor": self.usage_factor,
        }

    def load_dict(self, data: dict[str, Any] | None) -> None:
        """Restore from storage; unknown or missing data keeps defaults."""
        if not data:
            return
        trays = data.get("trays") or []
        for i in range(min(TRAY_COUNT, len(trays))):
            self.trays[i] = TrayState.from_dict(trays[i] or {})
        self.job = JobState.from_dict(data.get("job") or {})
        self.new_spool_weight = float(
            data.get("new_spool_weight") or DEFAULT_SPOOL_WEIGHT
        )
        self.usage_factor = float(data.get("usage_factor") or DEFAULT_USAGE_FACTOR)

    # --- user actions ------------------------------------------------------

    def set_remaining(
        self, tray: int, remaining: float, spool_weight: float | None = None
    ) -> None:
        """Set a tray's remaining grams, e.g. after weighing the spool."""
        state = self.trays[tray]
        state.remaining = max(0.0, float(remaining))
        if spool_weight is not None:
            state.spool_weight = float(spool_weight)
            state.used = max(0.0, state.spool_weight - state.remaining)
        elif state.spool_weight is None:
            state.spool_weight = state.remaining
            state.used = 0.0
        else:
            state.used = max(0.0, state.spool_weight - state.remaining)

    def new_spool(self, tray: int, weight: float | None = None) -> None:
        """Record a fresh spool in a tray."""
        w = float(weight if weight is not None else self.new_spool_weight)
        state = self.trays[tray]
        state.remaining = w
        state.spool_weight = w
        state.used = 0.0
        state.loaded_at = _now()

    # --- status updates ----------------------------------------------------

    def update(self, data: TrackerInput, now: float | None = None) -> TrackerEvents:
        """
        Apply one status snapshot. Returns what changed.

        ``now`` is a monotonic time in seconds, passed in by tests.
        """
        events = TrackerEvents()
        if not data.job_active:
            self._feeding = None
        elif data.active_tray is not None:
            self._feeding = data.active_tray
        self._update_trays(data, events, monotonic() if now is None else now)
        self._update_job(data, events)
        return events

    def _is_empty_blip(self, tray: int, data: TrackerInput, now: float) -> bool:
        """
        Whether an empty report for a tray may still be a sensor blip.

        At a real run-out the printer pauses, or moves on to another tray. While
        it keeps printing from the same tray, hold off for a short time.
        """
        if not data.job_active or data.job_paused or tray != self._feeding:
            return False
        since = self._empty_since.setdefault(tray, now)
        return now - since < EMPTY_GRACE_SECONDS

    def _update_trays(
        self, data: TrackerInput, events: TrackerEvents, now: float
    ) -> None:
        for tray, loaded in data.trays_loaded.items():
            if not 0 <= tray < TRAY_COUNT:
                continue
            state = self.trays[tray]
            previous = state.loaded
            if previous == loaded:
                self._empty_since.pop(tray, None)
                continue
            first_report = tray not in self._empty_since
            if previous is True and self._is_empty_blip(tray, data, now):
                if first_report:
                    self.empty_reports[tray] = self.empty_reports.get(tray, 0) + 1
                    events.empty_reports.append(tray)
                    events.changed = True
                continue
            self._empty_since.pop(tray, None)
            state.loaded = loaded
            events.changed = True
            if previous is False and loaded:
                # Empty -> loaded: assume a fresh spool until told otherwise.
                self.new_spool(tray)
                events.loaded.append(tray)
            elif previous is True and not loaded and data.job_active:
                # Emptied mid-print: the spool ran out, a known zero point.
                state.last_runout_used = round(state.used, 2)
                state.remaining = 0.0
                events.ran_out.append(tray)

    def _start_job(self, data: TrackerInput) -> None:
        self.job = JobState(key=data.job_key, filename=data.filename)
        self.empty_reports = {}

    def _update_job(self, data: TrackerInput, events: TrackerEvents) -> None:
        if not data.job_key:
            return
        same = data.job_key == self.job.key
        if data.job_active and (not same or self.job.finished):
            # A new print, or the same file printed again after finishing.
            self._start_job(data)
            events.changed = True
        elif not same:
            # Terminal status for a job never seen running: nothing to bill.
            return

        if self.job.finished:
            return

        target: float | None = None
        if data.job_complete:
            target = 100.0
        elif data.percent is not None:
            target = float(data.percent)

        if (
            target is not None
            and target > self.job.billed_percent
            and self._bill(data, target)
        ):
            events.changed = True

        # A completed job stays open until its total has been billed.
        if data.job_stopped or (
            data.job_complete and self.job.billed_percent >= 100.0  # noqa: PLR2004
        ):
            self.job.finished = True
            events.changed = True

    def _bill(self, data: TrackerInput, target: float) -> bool:
        """Charge the active tray for the progress since the last bill."""
        if data.total_grams is None or data.total_grams <= 0:
            return False
        tray = data.active_tray
        if tray is None or not 0 <= tray < TRAY_COUNT:
            return False
        delta = target - self.job.billed_percent
        grams = data.total_grams * delta / 100.0 * self.usage_factor
        self.job.billed_percent = target
        self.job.per_tray[tray] = round(self.job.per_tray.get(tray, 0.0) + grams, 3)
        state = self.trays[tray]
        state.used = round(state.used + grams, 3)
        if state.remaining is not None:
            state.remaining = round(max(0.0, state.remaining - grams), 3)
        return True

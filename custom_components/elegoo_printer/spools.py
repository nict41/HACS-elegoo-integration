"""Home Assistant glue for the Canvas spool tracker (see spool_tracker.py)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components import persistent_notification
from homeassistant.helpers.storage import Store

from .const import DOMAIN, LOGGER
from .sdcp.models.enums import ElegooPrintStatus
from .sdcp.models.status import _FDM_ACTIVE_STATUSES
from .spool_tracker import STORAGE_VERSION, SpoolTracker, TrackerInput

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from .sdcp.models.printer import PrinterData

SAVE_DELAY = 10
EVENT_SPOOL_LOADED = f"{DOMAIN}_spool_loaded"
EVENT_SPOOL_RAN_OUT = f"{DOMAIN}_spool_ran_out"
EVENT_SPOOL_EMPTY_REPORT = f"{DOMAIN}_spool_empty_report"


def tracker_input_from(printer_data: PrinterData) -> TrackerInput:
    """Reduce the integration's printer data to the tracker's input."""
    data = TrackerInput()
    status = getattr(printer_data, "status", None)
    info = getattr(status, "print_info", None)
    if info is not None:
        print_status = info.status
        data.job_complete = print_status == ElegooPrintStatus.COMPLETE
        data.job_stopped = print_status in (
            ElegooPrintStatus.STOPPED,
            ElegooPrintStatus.STOPPING,
        )
        data.job_active = print_status in _FDM_ACTIVE_STATUSES
        data.job_paused = print_status in (
            ElegooPrintStatus.PAUSING,
            ElegooPrintStatus.PAUSED,
        )
        data.filename = info.filename
        task_id = info.task_id
        # The client's fallback id hashes the filename with Python's hash(),
        # which changes every restart; the filename itself is stable.
        if not task_id or str(task_id).startswith("cc2_"):
            task_id = info.filename
        data.job_key = task_id
        data.percent = info.percent_complete

    filament = getattr(printer_data, "gcode_filament_data", None)
    if (
        filament is not None
        and filament.total_filament_used is not None
        and (not filament.filename or filament.filename == data.filename)
    ):
        data.total_grams = float(filament.total_filament_used)

    ams = getattr(printer_data, "ams_status", None)
    if ams is not None:
        active = ams.ams_current_enabled or {}
        tray_id = active.get("TrayId")
        if tray_id is not None and not str(tray_id).startswith("-"):
            try:
                data.active_tray = int(tray_id)
            except ValueError:
                data.active_tray = None
        for box in ams.ams_boxes:
            if box.id != "0":
                continue
            for tray in box.tray_list:
                if tray.id and not tray.id.startswith("-"):
                    data.trays_loaded[int(tray.id)] = tray.enabled
    return data


class SpoolManager:
    """Owns the tracker for one printer, saves it and tells entities."""

    def __init__(self, hass: HomeAssistant, entry_id: str, printer_name: str) -> None:
        """Set up storage for this config entry."""
        self.hass = hass
        self.printer_name = printer_name
        self.tracker = SpoolTracker()
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.spools")
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        """Restore saved state."""
        try:
            self.tracker.load_dict(await self._store.async_load())
        except (ValueError, TypeError, KeyError):
            LOGGER.warning("Spool tracker data unreadable, starting fresh")

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call listener whenever spool data changes. Returns a remover."""
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    def _changed(self) -> None:
        self._store.async_delay_save(self.tracker.as_dict, SAVE_DELAY)
        for listener in list(self._listeners):
            listener()

    def process(self, printer_data: PrinterData) -> None:
        """Feed one status snapshot to the tracker."""
        try:
            events = self.tracker.update(tracker_input_from(printer_data))
        except Exception:  # noqa: BLE001 - never break the coordinator
            LOGGER.exception("Spool tracker update failed")
            return
        for tray in events.loaded:
            self._notify_loaded(tray)
        for tray in events.ran_out:
            self._notify_ran_out(tray)
        for tray in events.empty_reports:
            self.hass.bus.async_fire(
                EVENT_SPOOL_EMPTY_REPORT,
                {"tray": tray + 1, "count": self.tracker.empty_reports.get(tray, 1)},
            )
        if events.changed:
            self._changed()

    # --- user actions ------------------------------------------------------

    def set_remaining(
        self, tray: int, remaining: float, spool_weight: float | None = None
    ) -> None:
        """Set a tray's remaining grams."""
        self.tracker.set_remaining(tray, remaining, spool_weight)
        self._changed()

    def new_spool(self, tray: int, weight: float | None = None) -> None:
        """Record a fresh spool."""
        self.tracker.new_spool(tray, weight)
        self._changed()

    def set_new_spool_weight(self, weight: float) -> None:
        """Set the weight assumed for spools loaded into an empty tray."""
        self.tracker.new_spool_weight = float(weight)
        self._changed()

    def set_usage_factor(self, factor: float) -> None:
        """Set the scale applied to the slicer's grams."""
        self.tracker.usage_factor = float(factor)
        self._changed()

    # --- notifications -----------------------------------------------------

    def _notify_loaded(self, tray: int) -> None:
        weight = self.tracker.trays[tray].remaining
        self.hass.bus.async_fire(
            EVENT_SPOOL_LOADED, {"tray": tray + 1, "assumed_grams": weight}
        )
        persistent_notification.async_create(
            self.hass,
            (
                f"Tray A{tray + 1} on {self.printer_name} was loaded. Its "
                f"remaining filament is set to {weight:.0f} g, as a new spool. "
                "If it is a part-used spool, use the action "
                "`elegoo_printer.set_spool_remaining` with its weight."
            ),
            title="Filament spool loaded",
            notification_id=f"{DOMAIN}_spool_loaded_{tray}",
        )

    def _notify_ran_out(self, tray: int) -> None:
        used = self.tracker.trays[tray].last_runout_used
        self.hass.bus.async_fire(
            EVENT_SPOOL_RAN_OUT, {"tray": tray + 1, "estimated_used": used}
        )

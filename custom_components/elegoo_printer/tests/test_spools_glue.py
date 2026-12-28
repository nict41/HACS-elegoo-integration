"""Tests for turning printer data into spool tracker input."""

from __future__ import annotations

from types import SimpleNamespace

from custom_components.elegoo_printer.sdcp.models.ams import AMSStatus
from custom_components.elegoo_printer.sdcp.models.enums import ElegooPrintStatus
from custom_components.elegoo_printer.sdcp.models.printer import FileFilamentData
from custom_components.elegoo_printer.spools import tracker_input_from

CANVAS = {
    "active_canvas_id": 0,
    "active_tray_id": 3,
    "auto_refill": True,
    "canvas_list": [
        {
            "canvas_id": 0,
            "connected": 1,
            "tray_list": [
                {"tray_id": 0, "status": 1, "filament_color": "#FFF242"},
                {"tray_id": 1, "status": 0, "filament_color": "#000000"},
                {"tray_id": 2, "status": 0, "filament_color": "#000000"},
                {"tray_id": 3, "status": 1, "filament_color": "#000000"},
            ],
        }
    ],
}


def _printer_data(
    status: ElegooPrintStatus,
    *,
    task_id: str | None = "uuid-1",
    grams_file: str | None = "horn.gcode",
) -> SimpleNamespace:
    info = SimpleNamespace(
        status=status, task_id=task_id, filename="horn.gcode", percent_complete=42.0
    )
    filament = FileFilamentData(total_filament_used=801.73, filename=grams_file)
    return SimpleNamespace(
        status=SimpleNamespace(print_info=info),
        gcode_filament_data=filament,
        ams_status=AMSStatus(CANVAS),
    )


def test_printing_snapshot() -> None:
    """A running print maps to an active job with grams and trays."""
    data = tracker_input_from(_printer_data(ElegooPrintStatus.PRINTING))
    assert data.job_active
    assert not data.job_complete
    assert data.job_key == "uuid-1"
    assert data.percent == 42.0
    assert data.total_grams == 801.73
    assert data.active_tray == 3
    assert data.trays_loaded == {0: True, 1: False, 2: False, 3: True}


def test_complete_and_stopped() -> None:
    """Terminal statuses are flagged."""
    assert tracker_input_from(_printer_data(ElegooPrintStatus.COMPLETE)).job_complete
    assert tracker_input_from(_printer_data(ElegooPrintStatus.STOPPED)).job_stopped


def test_hashed_task_id_falls_back_to_filename() -> None:
    """The client's hash()-based id changes per restart; use the filename."""
    data = tracker_input_from(
        _printer_data(ElegooPrintStatus.PRINTING, task_id="cc2_1234abcd")
    )
    assert data.job_key == "horn.gcode"


def test_grams_from_another_file_are_ignored() -> None:
    """File detail for a different file must not be billed to this print."""
    data = tracker_input_from(
        _printer_data(ElegooPrintStatus.PRINTING, grams_file="other.gcode")
    )
    assert data.total_grams is None


def test_pausing_and_paused_are_passed_on() -> None:
    """The tracker needs to know about pauses to confirm a run-out."""
    for status, paused in (
        (ElegooPrintStatus.PAUSING, True),
        (ElegooPrintStatus.PAUSED, True),
        (ElegooPrintStatus.PRINTING, False),
    ):
        data = tracker_input_from(_printer_data(status))
        assert data.job_active
        assert data.job_paused is paused

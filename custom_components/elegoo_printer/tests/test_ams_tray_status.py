"""Canvas tray status codes: 0 empty, 1 loaded, 2 loaded and feeding."""

import pytest

from custom_components.elegoo_printer.sdcp.models.ams import AMSTray


@pytest.mark.parametrize(
    ("status", "loaded"),
    [(0, False), (1, True), (2, True)],
)
def test_tray_enabled_by_status(status: int, *, loaded: bool) -> None:
    """A feeding tray (status 2) still holds a spool."""
    tray = AMSTray({"tray_id": 3, "filament_type": "PLA", "status": status})
    assert tray.enabled is loaded

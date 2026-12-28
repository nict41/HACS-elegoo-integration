"""Entities for the Canvas spool tracker: remaining grams, new spool, settings."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components.button import ButtonEntity
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfMass
from homeassistant.helpers import entity_platform

from .entity import ElegooPrinterEntity
from .spool_tracker import TRAY_COUNT

if TYPE_CHECKING:
    from .coordinator import ElegooDataUpdateCoordinator
    from .spools import SpoolManager

SERVICE_SET_SPOOL_REMAINING = "set_spool_remaining"
ATTR_REMAINING = "remaining"
ATTR_SPOOL_WEIGHT = "spool_weight"


class _SpoolEntity(ElegooPrinterEntity):
    """Base: reads the spool manager, stays available while the printer is off."""

    def __init__(
        self,
        coordinator: ElegooDataUpdateCoordinator,
        spools: SpoolManager,
        key: str,
    ) -> None:
        """Link the entity to the spool manager."""
        super().__init__(coordinator)
        self._spools = spools
        self._attr_unique_id = coordinator.generate_unique_id(key)

    @property
    def available(self) -> bool:
        """Spool data is kept locally, so it is there even when offline."""
        return True

    async def async_added_to_hass(self) -> None:
        """Refresh when the spool data changes."""
        await super().async_added_to_hass()
        self.async_on_remove(self._spools.add_listener(self.async_write_ha_state))


class SpoolRemainingSensor(_SpoolEntity, SensorEntity):
    """Estimated filament left on the spool in one Canvas tray."""

    _attr_icon = "mdi:printer-3d-nozzle-heat"
    _attr_native_unit_of_measurement = UnitOfMass.GRAMS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(
        self,
        coordinator: ElegooDataUpdateCoordinator,
        spools: SpoolManager,
        tray: int,
    ) -> None:
        """Set up the sensor for a 0-based tray."""
        super().__init__(coordinator, spools, f"a{tray + 1}_remaining")
        self._tray = tray
        self._attr_name = f"A{tray + 1} Remaining"

    @property
    def native_value(self) -> float | None:
        """Grams left, or None until the spool is known."""
        remaining = self._spools.tracker.trays[self._tray].remaining
        return None if remaining is None else round(remaining, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Spool details behind the estimate."""
        state = self._spools.tracker.trays[self._tray]
        attrs: dict[str, Any] = {
            "spool_weight": state.spool_weight,
            "used": round(state.used, 1),
            "loaded": state.loaded,
            "usage_factor": self._spools.tracker.usage_factor,
            "empty_reports": self._spools.tracker.empty_reports.get(self._tray, 0),
        }
        if state.loaded_at:
            attrs["loaded_at"] = state.loaded_at
        if state.last_runout_used is not None:
            attrs["used_at_last_runout"] = state.last_runout_used
        job = self._spools.tracker.job
        if job.filename and self._tray in job.per_tray:
            attrs["last_print"] = job.filename
            attrs["last_print_used"] = round(job.per_tray[self._tray], 1)
        return attrs

    async def async_set_remaining(
        self, remaining: float, spool_weight: float | None = None
    ) -> None:
        """Set this tray's remaining grams (entity action)."""
        self._spools.set_remaining(self._tray, remaining, spool_weight)


class NewSpoolButton(_SpoolEntity, ButtonEntity):
    """Mark a fresh spool in one tray."""

    _attr_icon = "mdi:new-box"

    def __init__(
        self,
        coordinator: ElegooDataUpdateCoordinator,
        spools: SpoolManager,
        tray: int,
    ) -> None:
        """Set up the button for a 0-based tray."""
        super().__init__(coordinator, spools, f"a{tray + 1}_new_spool")
        self._tray = tray
        self._attr_name = f"A{tray + 1} New Spool"

    async def async_press(self) -> None:
        """Reset the tray to the new spool weight."""
        self._spools.new_spool(self._tray)


class NewSpoolWeightNumber(_SpoolEntity, NumberEntity):
    """Grams assumed for a new spool."""

    _attr_icon = "mdi:weight-gram"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 100
    _attr_native_max_value = 5000
    _attr_native_step = 10
    _attr_native_unit_of_measurement = UnitOfMass.GRAMS
    _attr_mode = NumberMode.BOX
    _attr_name = "New Spool Weight"

    def __init__(
        self, coordinator: ElegooDataUpdateCoordinator, spools: SpoolManager
    ) -> None:
        """Set up the number."""
        super().__init__(coordinator, spools, "new_spool_weight")

    @property
    def native_value(self) -> float:
        """Current setting."""
        return self._spools.tracker.new_spool_weight

    async def async_set_native_value(self, value: float) -> None:
        """Store the setting."""
        self._spools.set_new_spool_weight(value)


class UsageFactorNumber(_SpoolEntity, NumberEntity):
    """Scale applied to the slicer's grams when billing a tray."""

    _attr_icon = "mdi:tune-variant"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0.5
    _attr_native_max_value = 1.5
    _attr_native_step = 0.01
    _attr_mode = NumberMode.BOX
    _attr_name = "Filament Usage Factor"

    def __init__(
        self, coordinator: ElegooDataUpdateCoordinator, spools: SpoolManager
    ) -> None:
        """Set up the number."""
        super().__init__(coordinator, spools, "filament_usage_factor")

    @property
    def native_value(self) -> float:
        """Current setting."""
        return self._spools.tracker.usage_factor

    async def async_set_native_value(self, value: float) -> None:
        """Store the setting."""
        self._spools.set_usage_factor(value)


def spool_sensors(
    coordinator: ElegooDataUpdateCoordinator, spools: SpoolManager
) -> list[SpoolRemainingSensor]:
    """Build the remaining sensors and register the set action."""
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_SET_SPOOL_REMAINING,
        {
            vol.Required(ATTR_REMAINING): vol.All(
                vol.Coerce(float), vol.Range(min=0, max=10000)
            ),
            vol.Optional(ATTR_SPOOL_WEIGHT): vol.All(
                vol.Coerce(float), vol.Range(min=0, max=10000)
            ),
        },
        "async_set_remaining",
    )
    return [SpoolRemainingSensor(coordinator, spools, t) for t in range(TRAY_COUNT)]


def spool_buttons(
    coordinator: ElegooDataUpdateCoordinator, spools: SpoolManager
) -> list[NewSpoolButton]:
    """Build the new-spool buttons."""
    return [NewSpoolButton(coordinator, spools, t) for t in range(TRAY_COUNT)]


def spool_numbers(
    coordinator: ElegooDataUpdateCoordinator, spools: SpoolManager
) -> list[NumberEntity]:
    """Build the tracker settings."""
    return [
        NewSpoolWeightNumber(coordinator, spools),
        UsageFactorNumber(coordinator, spools),
    ]

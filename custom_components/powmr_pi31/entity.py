"""Shared entity metadata."""
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODEL


class PowMrEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        entry = coordinator.entry
        serial = entry.data.get("serial")
        identity = entry.unique_id or entry.entry_id
        self.key = key
        self._attr_unique_id = f"{identity}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, identity)},
            manufacturer="PowMr",
            model=MODEL,
            name="PowMr",
            serial_number=serial,
            sw_version=entry.data.get("firmware"),
        )

    @property
    def available(self):
        return super().available and self.key in self.coordinator.data

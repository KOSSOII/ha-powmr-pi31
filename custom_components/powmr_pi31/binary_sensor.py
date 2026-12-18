"""Grid presence and reported mode/status binary sensors."""
from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass as DC, BinarySensorEntity, BinarySensorEntityDescription,
)
from .entity import PowMrEntity

BINARY_SENSORS = (
    BinarySensorEntityDescription(key="grid_present", name="Grid present", device_class=DC.POWER, icon="mdi:transmission-tower"),
    BinarySensorEntityDescription(key="line_mode", name="Line mode"),
    BinarySensorEntityDescription(key="battery_mode", name="Battery mode"),
    BinarySensorEntityDescription(key="fault_mode", name="Fault mode", device_class=DC.PROBLEM),
    BinarySensorEntityDescription(key="load_on", name="Load on", device_class=DC.POWER),
    BinarySensorEntityDescription(key="charging", name="Battery charging", device_class=DC.BATTERY_CHARGING),
    BinarySensorEntityDescription(key="ac_charging", name="AC charging", device_class=DC.BATTERY_CHARGING),
    BinarySensorEntityDescription(key="pv_charging", name="PV charging", device_class=DC.BATTERY_CHARGING),
    BinarySensorEntityDescription(key="float_charging", name="Float charging", device_class=DC.BATTERY_CHARGING),
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(PowMrBinarySensor(entry.runtime_data, d) for d in BINARY_SENSORS)


class PowMrBinarySensor(PowMrEntity, BinarySensorEntity):
    def __init__(self, coordinator, description):
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self):
        return self.coordinator.data.get(self.key)

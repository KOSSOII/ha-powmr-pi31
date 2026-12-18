"""PowMr measurement and read-only configuration sensors."""
from homeassistant.components.sensor import (
    SensorDeviceClass as DC, SensorEntity, SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory

from .entity import PowMrEntity


def measurement(key, name, unit, dc=None, enabled=True):
    return SensorEntityDescription(
        key=key, name=name, native_unit_of_measurement=unit, device_class=dc,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=enabled,
    )


def diagnostic(key, name, unit=None, dc=None, enabled=False):
    return SensorEntityDescription(
        key=key, name=name, native_unit_of_measurement=unit, device_class=dc,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=enabled,
    )


SENSORS = (
    measurement("grid_voltage", "Grid voltage", "V", DC.VOLTAGE),
    measurement("grid_frequency", "Grid frequency", "Hz", DC.FREQUENCY),
    measurement("output_voltage", "Output voltage", "V", DC.VOLTAGE),
    measurement("output_frequency", "Output frequency", "Hz", DC.FREQUENCY),
    measurement("output_active_power", "Output active power", "W", DC.POWER),
    measurement("output_apparent_power", "Output apparent power", "VA", DC.APPARENT_POWER),
    measurement("output_current", "Output current (estimated)", "A", DC.CURRENT),
    measurement("output_power_factor", "Output power factor", None, DC.POWER_FACTOR),
    measurement("output_load", "Output load", "%"),
    measurement("bus_voltage", "Bus voltage", "V", DC.VOLTAGE),
    measurement("battery_voltage", "Battery voltage", "V", DC.VOLTAGE),
    measurement("battery_charge_current", "Battery charge current", "A", DC.CURRENT),
    measurement("battery_discharge_current", "Battery discharge current", "A", DC.CURRENT),
    measurement("battery_current", "Battery net current", "A", DC.CURRENT),
    measurement("battery_power", "Battery net power (estimated)", "W", DC.POWER),
    measurement("battery_charge_power", "Battery charge power (estimated)", "W", DC.POWER),
    measurement("battery_discharge_power", "Battery discharge power (estimated)", "W", DC.POWER),
    measurement("battery_soc", "Battery SOC (inverter)", "%", DC.BATTERY),
    measurement("inverter_temperature", "Inverter heatsink temperature (reported)", "°C", DC.TEMPERATURE),
    measurement("pv_current", "PV current", "A", DC.CURRENT),
    measurement("pv_voltage", "PV voltage", "V", DC.VOLTAGE),
    measurement("pv_power", "PV charging power", "W", DC.POWER),
    measurement("scc_battery_voltage", "SCC battery voltage", "V", DC.VOLTAGE, False),
    SensorEntityDescription(key="mode", name="Operating mode", icon="mdi:power-settings"),
    diagnostic("mode_code", "Mode code"),
    diagnostic("status_flags", "Status flags"),
    diagnostic("extra_status_flags", "Extra status flags"),
    diagnostic("raw_qpigs", "Raw QPIGS"),
    diagnostic("raw_qpiri", "Raw QPIRI"),
    measurement("q1_fan_speed", "Fan speed (Q1, experimental)", "%", enabled=False),
    SensorEntityDescription(key="q1_charge_stage", name="Charge stage (Q1, experimental)",
                            entity_registry_enabled_default=False),
    SensorEntityDescription(key="pv_total_energy_wh", name="PV generated energy (QET)",
                            native_unit_of_measurement="Wh", device_class=DC.ENERGY,
                            state_class=SensorStateClass.TOTAL_INCREASING,
                            entity_registry_enabled_default=False),
    SensorEntityDescription(key="output_total_energy_wh", name="Output load energy (QLT)",
                            native_unit_of_measurement="Wh", device_class=DC.ENERGY,
                            state_class=SensorStateClass.TOTAL_INCREASING,
                            entity_registry_enabled_default=False),
    diagnostic("rated_grid_voltage", "Rated grid voltage", "V", DC.VOLTAGE),
    diagnostic("rated_grid_current", "Rated grid current", "A", DC.CURRENT),
    diagnostic("rated_output_voltage", "Rated output voltage", "V", DC.VOLTAGE),
    diagnostic("rated_output_frequency", "Rated output frequency", "Hz", DC.FREQUENCY),
    diagnostic("rated_output_current", "Rated output current", "A", DC.CURRENT),
    diagnostic("rated_output_apparent_power", "Rated output apparent power", "VA", DC.APPARENT_POWER),
    diagnostic("rated_output_active_power", "Rated output active power", "W", DC.POWER, True),
    diagnostic("rated_battery_voltage", "Rated battery voltage", "V", DC.VOLTAGE),
    diagnostic("battery_recharge_voltage", "Battery recharge voltage", "V", DC.VOLTAGE, True),
    diagnostic("battery_cutoff_voltage", "Battery cutoff voltage", "V", DC.VOLTAGE, True),
    diagnostic("battery_bulk_voltage", "Battery bulk voltage", "V", DC.VOLTAGE, True),
    diagnostic("battery_float_voltage", "Battery float voltage", "V", DC.VOLTAGE, True),
    diagnostic("battery_type_code", "Battery type code"),
    diagnostic("max_ac_charge_current", "Configured max AC charge current", "A", DC.CURRENT, True),
    diagnostic("max_total_charge_current", "Configured max total charge current", "A", DC.CURRENT, True),
    diagnostic("input_range_code", "Input range code"),
    diagnostic("output_priority_code", "Output priority code"),
    diagnostic("charger_priority_code", "Charger priority code"),
)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(PowMrSensor(entry.runtime_data, d) for d in SENSORS)


class PowMrSensor(PowMrEntity, SensorEntity):
    def __init__(self, coordinator, description):
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.coordinator.data.get(self.key)

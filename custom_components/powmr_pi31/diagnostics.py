"""Diagnostic export, useful for comparing PI31 variants."""
from homeassistant.components.diagnostics import async_redact_data


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = entry.runtime_data
    return {
        "config": async_redact_data(dict(entry.data), {"serial", "port"}),
        "options": dict(entry.options),
        "online": coordinator.last_update_success,
        "last_data": coordinator.data,
    }

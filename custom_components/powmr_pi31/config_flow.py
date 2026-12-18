"""Setup and reconfiguration: select the specific RS485 adapter."""
import logging
import os
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode

from .const import (
    DOMAIN, DEFAULT_BAUD, DEFAULT_INTERVAL, DEFAULT_GRID_THRESHOLD, MODEL,
    CONF_PORT, CONF_BAUD, CONF_INTERVAL, CONF_GRID_THRESHOLD, BAUD_RATES,
)
from .serial_ports import port_choices, single_physical_default, valid_path
from .transport import ConnectionError, probe

_LOGGER = logging.getLogger(__name__)


def polling_schema(values):
    return {
        vol.Required(CONF_INTERVAL, default=values.get(CONF_INTERVAL, DEFAULT_INTERVAL)):
            vol.All(vol.Coerce(int), vol.Range(min=2, max=300)),
        vol.Required(CONF_GRID_THRESHOLD, default=values.get(CONF_GRID_THRESHOLD, DEFAULT_GRID_THRESHOLD)):
            vol.All(vol.Coerce(int), vol.Range(min=10, max=230)),
    }


class PowMrConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _connection_schema(self, values, include_polling):
        current = values.get(CONF_PORT)
        available = await self.hass.async_add_executor_job(port_choices, current)
        default = current or await self.hass.async_add_executor_job(single_physical_default, available)
        port_field = vol.Required(CONF_PORT, default=default) if default else vol.Required(CONF_PORT)
        schema = {
            port_field: SelectSelector(SelectSelectorConfig(
                options=available, custom_value=True, mode=SelectSelectorMode.DROPDOWN)),
            vol.Required(CONF_BAUD, default=str(values.get(CONF_BAUD, DEFAULT_BAUD))):
                SelectSelector(SelectSelectorConfig(
                    options=[{"value": str(rate), "label": str(rate)} for rate in BAUD_RATES]
                    + [{"value": "0", "label": "Auto (QPI)"}],
                    mode=SelectSelectorMode.DROPDOWN)),
        }
        if include_polling:
            schema.update(polling_schema(values))
        return vol.Schema(schema)

    async def _check_connection(self, user_input, entry=None):
        """Check explicitly selected adapter only. No probing during discovery."""
        path = user_input[CONF_PORT].strip()
        baud = int(user_input[CONF_BAUD])
        if not valid_path(path) or baud not in (*BAUD_RATES, 0):
            return None, "invalid_config"

        canonical = await self.hass.async_add_executor_job(os.path.realpath, path)
        for existing in self._async_current_entries():
            if entry and existing.entry_id == entry.entry_id:
                continue
            if not existing.data.get(CONF_PORT):
                continue
            other = await self.hass.async_add_executor_job(os.path.realpath, existing.data[CONF_PORT])
            if canonical == other:
                return None, "port_in_use"

        # A loaded client may still be polling this adapter. Serialize the probe
        # with its existing polling lock so two transactions never overlap.
        coordinator = getattr(entry, "runtime_data", None) if entry else None
        check = coordinator.client.probe_connection if coordinator else probe
        try:
            info = await self.hass.async_add_executor_job(check, path, baud)
        except ConnectionError as err:
            _LOGGER.warning("PowMr connection test failed: %s", err)
            return None, "cannot_connect"
        if entry:
            old_serial = entry.data.get("serial")
            new_serial = info.get("serial")
            if old_serial and new_serial and old_serial != new_serial:
                return None, "different_device"
        return {
            **user_input, CONF_PORT: path, CONF_BAUD: info["baud"],
            "protocol": info["protocol"],
            "serial": info.get("serial") or (entry.data.get("serial") if entry else None),
            "firmware": info.get("firmware") or (entry.data.get("firmware") if entry else None),
        }, None

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            data, error = await self._check_connection(user_input)
            if not error:
                if data.get("serial"):
                    await self.async_set_unique_id(data["serial"])
                    self._abort_if_unique_id_configured()
                return self.async_create_entry(title=f"PowMr {MODEL}", data=data)
            errors["base"] = error
        return self.async_show_form(
            step_id="user",
            data_schema=await self._connection_schema(user_input or {}, True),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            data, error = await self._check_connection(user_input, entry)
            if not error:
                # Preserve entry identity and options; HA reloads in place.
                return self.async_update_reload_and_abort(entry, data_updates=data)
            errors["base"] = error
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=await self._connection_schema({**entry.data, **(user_input or {})}, False),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return PowMrOptionsFlow()


class PowMrOptionsFlow(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        values = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=vol.Schema(polling_schema(values)))

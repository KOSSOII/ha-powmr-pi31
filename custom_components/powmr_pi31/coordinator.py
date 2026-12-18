"""Home Assistant polling coordinator."""
from datetime import timedelta
import logging

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, CONF_PORT, CONF_BAUD, CONF_INTERVAL, CONF_GRID_THRESHOLD, DEFAULT_INTERVAL, DEFAULT_GRID_THRESHOLD
from .protocol import ProtocolError
from .transport import ConnectionError, InverterClient

_LOGGER = logging.getLogger(__name__)


class PowMrCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.entry = entry
        self.client = InverterClient(entry.data[CONF_PORT], entry.data[CONF_BAUD])
        self.grid_threshold = entry.options.get(CONF_GRID_THRESHOLD, entry.data.get(CONF_GRID_THRESHOLD, DEFAULT_GRID_THRESHOLD))
        interval = entry.options.get(CONF_INTERVAL, entry.data.get(CONF_INTERVAL, DEFAULT_INTERVAL))
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(seconds=interval), always_update=False)

    async def _async_update_data(self):
        try:
            data = await self.hass.async_add_executor_job(self.client.read)
        except (ConnectionError, ProtocolError) as err:
            raise UpdateFailed(str(err)) from err
        data["grid_present"] = data["grid_voltage"] >= self.grid_threshold
        return data

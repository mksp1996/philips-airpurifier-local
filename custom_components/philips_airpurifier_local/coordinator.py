"""Home Assistant bridge for the local CoAP connection."""
from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN
from .protocol import Status
from .transport import LocalConnection

_LOGGER = logging.getLogger(__name__)


class PhilipsCoordinator(DataUpdateCoordinator[Status]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, connection: LocalConnection):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(seconds=60))
        self.connection = connection

    async def _async_update_data(self) -> Status:
        try:
            return await self.connection.read()
        except Exception as exc:
            raise UpdateFailed(f"Local CoAP read failed ({type(exc).__name__})") from exc

    async def command(self, values: Status):
        try:
            status = await self.connection.write(values)
        except Exception as exc:
            self.async_set_update_error(UpdateFailed("Local CoAP command failed"))
            raise HomeAssistantError("Device command failed; check the local connection") from exc
        self.async_set_updated_data(status)
        if any(status.get(key) != value for key, value in values.items()):
            # Acknowledgement alone is not evidence that the appliance executed it.
            await self.async_request_refresh()

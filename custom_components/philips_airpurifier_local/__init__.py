"""Philips Air Purifier Local."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .const import CONF_DEVICE_ID, PLATFORMS
from .coordinator import PhilipsCoordinator
from .transport import LocalConnection


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    connection = LocalConnection(entry.data[CONF_HOST])
    connection.expected_id = entry.data[CONF_DEVICE_ID]
    coordinator = PhilipsCoordinator(hass, entry, connection)
    try:
        await coordinator.async_config_entry_first_refresh()
        entry.runtime_data = coordinator
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        await connection.close()
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.connection.close()
    return True

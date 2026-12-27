"""Privacy-preserving diagnostics: no raw values, IPs, names or device IDs."""
from .const import CONF_MODEL
from .protocol import READINGS, child_lock_for, modes_for, power_for


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = entry.runtime_data
    status = coordinator.data
    return {
        "model": entry.data[CONF_MODEL],
        "available": coordinator.last_update_success,
        "power_field": power_for(status).key,
        "presets": list(modes_for(status)),
        "sensor_fields": [r.entity for r in READINGS if r.key(status) is not None],
        "child_lock": child_lock_for(status) is not None,
    }

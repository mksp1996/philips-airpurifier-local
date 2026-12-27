"""Add a device by local IP address and verify its identity."""
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST

from .const import DOMAIN, CONF_DEVICE_ID, CONF_MODEL
from .protocol import identifier, local_host, model_for, name_for
from .transport import LocalConnection


class PhilipsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                host = local_host(user_input[CONF_HOST])
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            else:
                connection = LocalConnection(host)
                try:
                    status = await connection.read()
                except ValueError:
                    errors["base"] = "unsupported"
                except Exception:
                    errors["base"] = "cannot_connect"
                else:
                    device_id = identifier(status, host)
                    await self.async_set_unique_id(device_id)
                    self._abort_if_unique_id_configured()
                    if any(entry.data[CONF_HOST] == host for entry in self._async_current_entries()):
                        return self.async_abort(reason="already_configured")
                    return self.async_create_entry(
                        title=name_for(status),
                        data={CONF_HOST: host, CONF_DEVICE_ID: device_id, CONF_MODEL: model_for(status)},
                    )
                finally:
                    await connection.close()
        schema = vol.Schema({vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

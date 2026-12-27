"""Power and model-specific fan presets."""
from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.exceptions import HomeAssistantError

from .entity import PhilipsEntity
from .protocol import current_mode, modes_for, power_for


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PhilipsFan(entry.runtime_data, entry)])


class PhilipsFan(PhilipsEntity, FanEntity):
    _attr_name = None

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry, "fan")
        self.power = power_for(coordinator.data)
        self.modes = modes_for(coordinator.data)
        self._attr_supported_features = FanEntityFeature.TURN_ON | FanEntityFeature.TURN_OFF
        if self.modes:
            self._attr_supported_features |= FanEntityFeature.PRESET_MODE
            self._attr_preset_modes = list(self.modes)

    @property
    def is_on(self):
        return self.coordinator.data.get(self.power.key) == self.power.on

    @property
    def preset_mode(self):
        return current_mode(self.coordinator.data, self.modes)

    async def async_turn_on(self, percentage=None, preset_mode=None, **kwargs):
        if preset_mode is not None:
            await self.async_set_preset_mode(preset_mode)
            return
        if percentage == 0:
            await self.async_turn_off()
            return
        if percentage is not None:
            raise HomeAssistantError("Use a supported preset mode rather than a percentage")
        await self.coordinator.command({self.power.key: self.power.on})

    async def async_turn_off(self, **kwargs):
        await self.coordinator.command({self.power.key: self.power.off})

    async def async_set_preset_mode(self, preset_mode):
        if preset_mode not in self.modes:
            raise HomeAssistantError("Unsupported mode for this air purifier")
        await self.coordinator.command(self.modes[preset_mode])

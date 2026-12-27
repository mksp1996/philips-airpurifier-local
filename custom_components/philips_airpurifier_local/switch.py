"""Optional child-lock control."""
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from .entity import PhilipsEntity
from .protocol import child_lock_for


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    control = child_lock_for(coordinator.data)
    if control:
        async_add_entities([ChildLock(coordinator, entry, control)])


class ChildLock(PhilipsEntity, SwitchEntity):
    _attr_translation_key = "child_lock"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:lock"

    def __init__(self, coordinator, entry, control):
        super().__init__(coordinator, entry, "child_lock")
        self.control = control

    @property
    def is_on(self):
        return self.coordinator.data.get(self.control.key) == self.control.on

    async def async_turn_on(self, **kwargs):
        await self.coordinator.command({self.control.key: self.control.on})

    async def async_turn_off(self, **kwargs):
        await self.coordinator.command({self.control.key: self.control.off})

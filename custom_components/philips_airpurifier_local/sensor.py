"""Create sensors only for fields the appliance actually reports."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory

from .entity import PhilipsEntity
from .protocol import READINGS

CLASSES = {
    "pm25": SensorDeviceClass.PM25,
    "humidity": SensorDeviceClass.HUMIDITY,
    "temperature": SensorDeviceClass.TEMPERATURE,
    "signal": SensorDeviceClass.SIGNAL_STRENGTH,
    "prefilter_remaining": SensorDeviceClass.DURATION,
    "filter_remaining": SensorDeviceClass.DURATION,
    "carbon_filter_remaining": SensorDeviceClass.DURATION,
}


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities([
        PhilipsReading(coordinator, entry, reading)
        for reading in READINGS
        if reading.key(coordinator.data) is not None
    ])


class PhilipsReading(PhilipsEntity, SensorEntity):
    def __init__(self, coordinator, entry, reading):
        super().__init__(coordinator, entry, reading.entity)
        self.reading = reading
        self._attr_translation_key = reading.entity
        self._attr_native_unit_of_measurement = reading.unit
        self._attr_device_class = CLASSES.get(reading.entity)
        self._attr_state_class = SensorStateClass.MEASUREMENT
        if reading.entity.endswith("_remaining") or reading.entity == "signal":
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        return self.reading.value(self.coordinator.data)

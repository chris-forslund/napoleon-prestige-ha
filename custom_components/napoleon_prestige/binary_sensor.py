"""Read-only status flags. Lights are shown, never switched."""
from dataclasses import dataclass

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DSN, DOMAIN
from .parsing import flag


@dataclass(frozen=True, kw_only=True)
class NapoleonFlag(BinarySensorEntityDescription):
    prop: str | None = None


FLAGS = (
    NapoleonFlag(key="online", name="Connected to Napoleon cloud", device_class=BinarySensorDeviceClass.CONNECTIVITY, entity_category=EntityCategory.DIAGNOSTIC),
    NapoleonFlag(key="cabinet_light", name="Cabinet light", prop="CBNT_L"),
    NapoleonFlag(key="hood_light", name="Hood light", prop="HOOD_L"),
    NapoleonFlag(key="white_led", name="White LED", prop="WHITE_LED"),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(NapoleonFlagEntity(coordinator, entry, d) for d in FLAGS)


class NapoleonFlagEntity(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, description):
        super().__init__(coordinator)
        self.entity_description = description
        dsn = entry.data[CONF_DSN]
        self._attr_unique_id = f"{dsn}_{description.key}"
        self._attr_device_info = {"identifiers": {(DOMAIN, dsn)}, "name": entry.title, "manufacturer": "Napoleon", "model": "Prestige PRO"}

    @property
    def available(self):
        d = self.entity_description
        if d.prop is None:
            return super().available                     # the connectivity sensor stays available so it can say "off"
        return super().available and self.coordinator.data["online"] and flag(self.coordinator.data["props"], d.prop) is not None

    @property
    def is_on(self):
        d = self.entity_description
        return self.coordinator.data["online"] if d.prop is None else flag(self.coordinator.data["props"], d.prop)

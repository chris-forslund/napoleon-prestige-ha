"""Read-only sensors. Temperatures become unavailable (never a stale number) when the grill reports 0, nothing, or a reading older than STALE_SECONDS."""
from dataclasses import dataclass
from typing import Callable

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import EntityCategory, SIGNAL_STRENGTH_DECIBELS_MILLIWATT, UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DSN, DOMAIN, STALE_SECONDS
from .parsing import raw, reading


@dataclass(frozen=True, kw_only=True)
class NapoleonSensor(SensorEntityDescription):
    prop: str
    lo: float | None = None            # set for temperatures (°C bounds)
    hi: float | None = None
    zero_missing: bool = False
    text: bool = False


SENSORS = (
    NapoleonSensor(key="grill_temperature", name="Grill temperature", prop="PRB_TMP_MAIN", lo=-40, hi=450, zero_missing=True,
                   device_class=SensorDeviceClass.TEMPERATURE, state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfTemperature.CELSIUS),
    NapoleonSensor(key="probe_1", name="Probe 1", prop="PRB_TMP_ONE", lo=-40, hi=350, device_class=SensorDeviceClass.TEMPERATURE,
                   state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfTemperature.CELSIUS),
    NapoleonSensor(key="probe_2", name="Probe 2", prop="PRB_TMP_TWO", lo=-40, hi=350, device_class=SensorDeviceClass.TEMPERATURE,
                   state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfTemperature.CELSIUS),
    NapoleonSensor(key="probe_3", name="Probe 3", prop="PRB_TMP_THREE", lo=-40, hi=350, device_class=SensorDeviceClass.TEMPERATURE,
                   state_class=SensorStateClass.MEASUREMENT, native_unit_of_measurement=UnitOfTemperature.CELSIUS),
    # Raw values whose meaning or units are not confirmed. Diagnostic, and the uncertain ones are off until you enable them.
    NapoleonSensor(key="tank_weight_raw", name="Propane tank weight (raw)", prop="TNK_WGHT", entity_category=EntityCategory.DIAGNOSTIC),
    NapoleonSensor(key="signal", name="Wi-Fi signal", prop="RSSI", device_class=SensorDeviceClass.SIGNAL_STRENGTH,
                   native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT, entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False),
    NapoleonSensor(key="firmware", name="Firmware", prop="VERSION", text=True, entity_category=EntityCategory.DIAGNOSTIC),
    NapoleonSensor(key="wireless_4_raw", name="Wireless probe 4 (raw)", prop="PRB_TMP_FOUR", text=True, entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False),
    NapoleonSensor(key="wireless_5_raw", name="Wireless probe 5 (raw)", prop="PRB_TMP_FIVE", text=True, entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False),
    NapoleonSensor(key="smoker_mode_raw", name="Smoker mode (raw)", prop="SMKR_MODE", entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(NapoleonSensorEntity(coordinator, entry, d) for d in SENSORS)


class NapoleonSensorEntity(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, description):
        super().__init__(coordinator)
        self.entity_description = description
        dsn = entry.data[CONF_DSN]
        self._attr_unique_id = f"{dsn}_{description.key}"
        self._attr_device_info = {"identifiers": {(DOMAIN, dsn)}, "name": entry.title, "manufacturer": "Napoleon", "model": "Prestige PRO"}

    def _temp(self):
        d, props = self.entity_description, self.coordinator.data["props"]
        c, age = reading(props, d.prop, self.coordinator.data["at"], d.lo, d.hi, d.zero_missing)
        return c, age

    @property
    def available(self):
        if not super().available or not self.coordinator.data["online"]:
            return False
        d = self.entity_description
        if d.lo is None:
            return raw(self.coordinator.data["props"], d.prop) is not None
        c, age = self._temp()
        return c is not None and age is not None and age <= STALE_SECONDS

    @property
    def native_value(self):
        d = self.entity_description
        if d.lo is not None:
            return self._temp()[0]
        v = raw(self.coordinator.data["props"], d.prop)
        if d.text:
            return None if v is None else str(v)[:250]
        return v if type(v) in (int, float) else None

    @property
    def extra_state_attributes(self):
        d = self.entity_description
        if d.lo is None:
            return None
        age = self._temp()[1]
        return {"reading_age_seconds": None if age is None else round(age)}

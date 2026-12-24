"""Napoleon Prestige PRO grill, read-only. Shows temperatures and status. It cannot light, adjust or shut off the grill."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .api import NapoleonClient
from .const import CONF_DSN, CONF_EMAIL, CONF_PASSWORD, DOMAIN, PLATFORMS
from .coordinator import NapoleonCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    client = NapoleonClient(hass, entry.data[CONF_EMAIL], entry.data[CONF_PASSWORD], entry.data[CONF_DSN])
    coordinator = NapoleonCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return ok

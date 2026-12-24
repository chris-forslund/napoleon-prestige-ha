from homeassistant.components.diagnostics import async_redact_data

from .const import CONF_DSN, CONF_EMAIL, CONF_PASSWORD, DOMAIN

REDACT = {CONF_EMAIL, CONF_PASSWORD, CONF_DSN}


async def async_get_config_entry_diagnostics(hass, entry):
    c = hass.data[DOMAIN][entry.entry_id]
    d = c.data or {}
    # property names and whether they have a value; the values themselves can include account or device identifiers, so they are left out
    return {"entry": async_redact_data(dict(entry.data), REDACT), "online": d.get("online"),
            "properties": {n: {"has_value": p["value"] is not None, "has_timestamp": p["ts"] is not None} for n, p in (d.get("props") or {}).items()}}

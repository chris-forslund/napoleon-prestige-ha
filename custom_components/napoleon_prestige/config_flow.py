import voluptuous as vol
from homeassistant import config_entries

from .api import AuthError, CloudError, NapoleonClient, RateLimited
from .const import CONF_DSN, CONF_EMAIL, CONF_PASSWORD, DOMAIN


class NapoleonConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self._email = self._password = None
        self._devices = {}

    async def _sign_in(self, email, password):
        client = NapoleonClient(self.hass, email, password)
        await client.login()
        return await client.devices()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            self._email, self._password = user_input[CONF_EMAIL].strip(), user_input[CONF_PASSWORD]
            try:
                devs = await self._sign_in(self._email, self._password)
            except AuthError:
                errors["base"] = "invalid_auth"
            except RateLimited:
                errors["base"] = "rate_limited"
            except CloudError:
                errors["base"] = "cannot_connect"
            else:
                if not devs:
                    errors["base"] = "no_devices"
                else:
                    self._devices = {d["dsn"]: d for d in devs}
                    if len(devs) == 1:
                        return await self._create(devs[0]["dsn"])
                    return await self.async_step_device()
        return self.async_show_form(step_id="user", errors=errors,
                                    data_schema=vol.Schema({vol.Required(CONF_EMAIL): str, vol.Required(CONF_PASSWORD): str}))

    async def async_step_device(self, user_input=None):
        if user_input is not None:
            return await self._create(user_input[CONF_DSN])
        choices = {dsn: f"{d['name']} (…{dsn[-4:]})" for dsn, d in self._devices.items()}
        return self.async_show_form(step_id="device", data_schema=vol.Schema({vol.Required(CONF_DSN): vol.In(choices)}))

    async def _create(self, dsn):
        await self.async_set_unique_id(dsn)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=self._devices[dsn]["name"], data={CONF_EMAIL: self._email, CONF_PASSWORD: self._password, CONF_DSN: dsn})

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        errors = {}
        if user_input is not None:
            try:
                await self._sign_in(entry.data[CONF_EMAIL], user_input[CONF_PASSWORD])
            except AuthError:
                errors["base"] = "invalid_auth"
            except (CloudError, RateLimited):
                errors["base"] = "cannot_connect"
            else:
                self.hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]})
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
        return self.async_show_form(step_id="reauth_confirm", errors=errors, data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
                                    description_placeholders={"email": entry.data[CONF_EMAIL]})

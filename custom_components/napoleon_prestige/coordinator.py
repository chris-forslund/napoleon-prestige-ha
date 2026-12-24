import logging, time
from datetime import timedelta

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuthError, CloudError, NapoleonClient, RateLimited
from .const import BACKOFF_SECONDS, DOMAIN, SCAN_SECONDS

_LOGGER = logging.getLogger(__name__)


class NapoleonCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry, client: NapoleonClient):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=timedelta(seconds=SCAN_SECONDS))
        self.client = client

    async def _async_update_data(self):
        try:
            online, props = await self.client.snapshot()
        except AuthError:
            raise ConfigEntryAuthFailed("Napoleon rejected the sign-in") from None      # starts the re-authentication flow; polling stops
        except RateLimited:
            self.update_interval = timedelta(seconds=BACKOFF_SECONDS)
            raise UpdateFailed("Napoleon asked us to slow down; pausing for 15 minutes") from None
        except CloudError as e:
            raise UpdateFailed(str(e)) from None
        self.update_interval = timedelta(seconds=SCAN_SECONDS)
        return {"online": online, "props": props, "at": time.time()}

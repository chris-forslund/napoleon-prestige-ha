"""Read-only Napoleon (Ayla US cloud) client. Sign-in is the only POST; everything else is GET."""
import asyncio, hashlib, json, os
from pathlib import Path

import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .parsing import (DATA_URL, LOGIN_URL, PYPI_JSON, WHEEL_NAME, WHEEL_SHA256, WHEEL_HOST, allowed_request, extract_defaults, props_of)


class AuthError(Exception):
    """The account was rejected (wrong or changed password)."""


class RateLimited(Exception):
    """Ayla answered 429. Stop calling for a while."""


class CloudError(Exception):
    """Network trouble or an unusable response."""


class NapoleonClient:
    def __init__(self, hass, email, password, dsn=None):
        self.hass, self.email, self.password, self.dsn = hass, email, password, dsn
        self.session = async_get_clientsession(hass)
        self.token = None
        self._defaults = None
        self._cache = Path(hass.config.path(".storage", "napoleon_prestige_app.json"))

    async def _call(self, method, url, headers=None, body=None, binary=False):
        if not allowed_request(method, url):                  # belt and braces: no other request can leave this integration
            raise PermissionError("This integration is read-only")
        try:
            async with self.session.request(method, url, headers={"Accept": "application/json", **(headers or {})}, json=body,
                                            timeout=aiohttp.ClientTimeout(total=25), allow_redirects=False) as r:
                if r.status == 429:
                    raise RateLimited()
                if r.status in (401, 403, 422):
                    raise AuthError()
                if r.status != 200:
                    raise CloudError(f"HTTP {r.status}")
                chunks, size = [], 0
                async for chunk in r.content.iter_chunked(65536):      # read the whole body: a single read can return only part of it
                    size += len(chunk)
                    if size > 8_000_000:
                        raise CloudError("response too large")
                    chunks.append(chunk)
                data = b"".join(chunks)
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            raise CloudError(type(e).__name__) from None
        if binary:
            return data
        try:
            return json.loads(data) if data else {}
        except ValueError:
            raise CloudError("bad JSON") from None

    async def _app_defaults(self):
        """The public Ayla app id and secret, read once from the SHA-256-pinned pynapoleon wheel and cached in HA's .storage (mode 600)."""
        if self._defaults:
            return self._defaults
        try:
            d = json.loads(await self.hass.async_add_executor_job(self._cache.read_text))
            if isinstance(d.get("app_id"), str) and isinstance(d.get("app_secret"), str):
                self._defaults = d
                return d
        except (OSError, ValueError):
            pass
        meta = await self._call("GET", PYPI_JSON)
        url = next((f["url"] for f in meta.get("urls", []) if f.get("filename") == WHEEL_NAME), "")
        if not url.startswith(WHEEL_HOST):
            raise CloudError("unexpected package location")
        blob = await self._call("GET", url, binary=True)
        if hashlib.sha256(blob).hexdigest() != WHEEL_SHA256:
            raise CloudError("package checksum mismatch")
        d = extract_defaults(blob)

        def save():
            self._cache.parent.mkdir(exist_ok=True)
            fd = os.open(str(self._cache), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(d, f)
        await self.hass.async_add_executor_job(save)
        self._defaults = d
        return d

    async def login(self):
        app = await self._app_defaults()
        res = await self._call("POST", LOGIN_URL, body={"user": {"email": self.email, "password": self.password, "application": app}})
        tok = res.get("access_token") if isinstance(res, dict) else None
        if not isinstance(tok, str) or not tok:
            raise CloudError("no access token")
        self.token = tok

    async def _get(self, path):
        if not self.token:
            await self.login()
        try:
            return await self._call("GET", DATA_URL + path, headers={"Authorization": "auth_token " + self.token})
        except AuthError:
            self.token = None                               # token expired (they last about a day): sign in once and retry
            await self.login()
            return await self._call("GET", DATA_URL + path, headers={"Authorization": "auth_token " + self.token})

    async def devices(self):
        out = []
        for r in await self._get("devices.json") or []:
            d = r.get("device", r) if isinstance(r, dict) else {}
            if isinstance(d.get("dsn"), str):
                out.append({"dsn": d["dsn"], "name": str(d.get("product_name") or d.get("model") or "Napoleon grill")[:60],
                            "online": str(d.get("connection_status", "")).lower() == "online"})
        return out

    async def snapshot(self):
        """-> (online, props). If the grill is offline no properties are read, and nothing is invented."""
        dev = next((d for d in await self.devices() if d["dsn"] == self.dsn), None)
        if dev is None:
            raise CloudError("grill not found on this account")
        if not dev["online"]:
            return False, {}
        return True, props_of(await self._get(f"dsns/{self.dsn}/properties.json"))

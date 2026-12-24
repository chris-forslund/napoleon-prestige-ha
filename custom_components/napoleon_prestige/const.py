"""Constants. This integration is read-only: PLATFORMS contains only sensor and binary_sensor, never switch, light, number or button."""
DOMAIN = "napoleon_prestige"
PLATFORMS = ["sensor", "binary_sensor"]

CONF_EMAIL = "email"
CONF_PASSWORD = "password"
CONF_DSN = "dsn"

SCAN_SECONDS = 60          # normal polling
BACKOFF_SECONDS = 900      # after a 429 or a server error streak
STALE_SECONDS = 180        # a temperature older than this is reported unavailable, never as a current reading
LOGIN_MIN_GAP = 600        # never sign in more than once per 10 minutes after a failure

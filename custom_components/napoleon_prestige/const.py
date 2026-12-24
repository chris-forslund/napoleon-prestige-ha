"""Constants. This integration is read-only: PLATFORMS contains only sensor and binary_sensor, never switch, light, number or button."""
DOMAIN = "napoleon_prestige"
PLATFORMS = ["sensor", "binary_sensor"]

CONF_EMAIL = "email"
CONF_PASSWORD = "password"
CONF_DSN = "dsn"

SCAN_SECONDS = 60          # normal polling
BACKOFF_SECONDS = 900      # after a 429 or a server error streak
STALE_SECONDS = 900        # the grill only reports when a temperature changes (in 5 °C steps), so a steady grill can be quiet for 5-10 minutes.
                           # A reading older than this is unavailable, never shown as current.
LOGIN_MIN_GAP = 600        # never sign in more than once per 10 minutes after a failure

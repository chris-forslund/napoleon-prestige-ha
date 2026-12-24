# Napoleon Prestige PRO for Home Assistant (read-only)

Shows the temperatures and status of a Napoleon Prestige PRO grill (built and tested against a Prestige PRO 665 Elite, US cloud) in Home Assistant.

**Unofficial.** This project is not made, endorsed or supported by Napoleon. It talks to the same cloud service as the Napoleon Home app, which Napoleon could change at any time.

**Read-only by design.** It has no switches, lights, numbers or buttons, so nothing in Home Assistant can light, adjust or shut off the grill. Manufacturer alerts and the grill's own display remain the source of truth. Never rely on this integration for safety.

## Entities
| Entity | Notes |
|---|---|
| Grill temperature | Unavailable when the grill reports 0 (its way of saying "not measuring"), or the reading is older than 15 minutes (the grill only reports when the temperature changes, in 5 °C steps, so a steady grill can be quiet for several minutes). |
| Probe 1, 2, 3 | Wired probes. Unavailable when nothing is plugged in. Compare each with the grill display the first time you use it. |
| Connected to Napoleon cloud | On or off. |
| Cabinet light, Hood light, White LED | Status only, never switched. |
| Propane tank weight (raw) | The grill's raw number. Units are not confirmed, so there is no percentage. |
| Firmware | Diagnostic. |
| Wi-Fi signal, Wireless probe 4/5 (raw), Smoker mode (raw) | Diagnostic, off by default. Their meaning is not confirmed. |

Not available, because the grill does not send it to the cloud: burner on/off, infrared or rotisserie burner state, motor state and flame state.
Temperatures arrive in Celsius. Home Assistant shows them in your unit system.

## Install with HACS
1. HACS, three-dot menu, **Custom repositories**.
2. Add this repository's URL, category **Integration**.
3. Download **Napoleon Prestige PRO (read-only)** and restart Home Assistant.
4. Settings, Devices & services, Add integration, **Napoleon Prestige PRO (read-only)**.
5. Type your Napoleon Home email and password into Home Assistant's form.

Manual install: copy `custom_components/napoleon_prestige` into your Home Assistant `custom_components` folder and restart.

## How it works
- Polls once a minute. One sign-in when needed (cloud tokens last about a day), then the device list and the grill's property list. Only GET requests, plus the sign-in POST.
- A 429 pauses polling for 15 minutes. A rejected password stops polling and asks you to sign in again from the Home Assistant notification.
- The cloud's public application id and secret are read on first setup from the `pynapoleon` 0.0.5 package on PyPI (thanks to its authors). The integration downloads that exact file, checks its SHA-256, reads two text values from it without running it, and caches them in `.storage/napoleon_prestige_app.json` (mode 600). Nothing from that package is imported.
- Your email and password are kept in Home Assistant's config entry storage, because the cloud token expires daily. Diagnostics downloads hide the email, password and serial number and list property names only.
- If you also run another tool that polls the same Napoleon account, the combined request rate doubles. Turn one off if you see rate-limit messages.

## Known limits
- Only the US cloud has been tried.
- Wireless probe values, tank units and smoker mode are shown raw because their meaning has not been confirmed.
- The grill only sends a new temperature when it changes (in 5 °C steps). A steady grill can be quiet for 5-10 minutes, and the sensor keeps its last value for up to 15 minutes before becoming unavailable. The `reading_age_seconds` attribute shows how old it is.

## Privacy and safety
Credentials go only to Napoleon's cloud sign-in address. Nothing is sent anywhere else, and there is no telemetry.

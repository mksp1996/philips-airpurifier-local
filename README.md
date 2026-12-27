# Philips Air Purifier Local

**Experimental 0.1.0 — local encrypted CoAP only.** No Philips login, cloud API, token, or internet dependency for device communication. Installation and updates require the Home Assistant package repository / GitHub.

> **AC0650/10 (Series 600i): not currently supported over stock Wi-Fi.** Device reports show no CoAP response. This project will not pretend a cloud MQTT bridge is local control. See [AC0650 investigation](docs/ac0650.md) before installing for that model.

## Features

- Home Assistant configuration UI in English and German; add multiple devices by their private IPv4 addresses.
- Local fan power and model-specific presets (Auto, Sleep, Turbo, individual speeds where mapped).
- PM2.5, air/allergen index, humidity, temperature, filter remaining hours and signal sensors only when the device reports the corresponding fields.
- Child-lock control when reported with a known encoding.
- Periodic status updates, serialized commands, bounded timeouts, reconnection on the next poll and privacy-preserving diagnostics.

## Installation

1. Open HACS (or Marketplace, if your Home Assistant version includes it).
2. Open **Custom repositories**; enter `https://github.com/mksp1996/philips-airpurifier-local` and select **Integration**.
3. Download **Philips Air Purifier Local** and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and search for **Philips Air Purifier Local**.
5. Enter the purifier's private IPv4 address. A DHCP reservation is recommended.

Minimum intended HA version: 2025.10. Manual installation: copy `custom_components/philips_airpurifier_local` into the Home Assistant configuration's `custom_components` directory and restart.

## Compatibility

This release is a beta implementation; protocol mappings are based on published device reports, not a physical test of every model. Firmware matters: some units do not expose any local CoAP endpoint.

| Model / field family | Intended features (subject to firmware) |
| --- | --- |
| AC0850 / AC1715, D03 series | Power, model-specific presets, reported sensors |
| AC0950 / AC0951, AC22xx / AC32xx / AC42xx selected models, D03102 | Power, model-specific presets, reported sensors |
| AC2889 / AC2936 / AC2939 / AC2958 / AC2959 / AC3021 / AC3033 / AC3036 / AC3039 / AC3055 / AC3059 / AC4231 / AC4236 with classic fields | Power, model-specific presets, reported sensors |
| Other AC models with validated CoAP power fields | Experimental power and sensors; no guessed presets |
| AC0650/10 or AC0651/10 with stock firmware | **Not supported**; see investigation |
| Legacy HTTP-only or cloud-only models | Not supported |

## Troubleshooting

Home Assistant and the purifier must be able to reach each other over the trusted LAN (normally UDP port 5683). Do not expose the device's CoAP service to the internet. Disable any other integrations using the same device's CoAP connection. Check the IP, firmware, and network isolation. A missing sensor is not fabricated. If the IP changes, remove and re-add the integration or reserve the existing address.

If you open an issue, attach integration diagnostics and your model + firmware. Never upload full raw device IDs, Wi-Fi information, cloud credentials, or network captures without reviewing them.

## Development

```sh
python -m unittest discover -s tests -v
python -m compileall -q custom_components
```

The local tests exercise parsing, safe mode mappings, command serialization/reconnect, and manifest structure using mock transport; they do not prove compatibility on physical hardware.

This independent project uses the open-source [philips-airctrl](https://pypi.org/project/philips-airctrl/) encrypted-CoAP transport. Protocol field and model information was cross-checked against the community [Philips CoAP integration](https://github.com/kongo09/philips-airpurifier-coap) and [openHAB Philips binding](https://www.openhab.org/addons/bindings/philipsair/). Not affiliated with Philips or Versuni.

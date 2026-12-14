# myStrom Switch for Home Assistant

A custom integration for myStrom WiFi Switch smart plugs. It switches the plug and measures power, energy and temperature. It talks to the plug over your local network, so it needs no cloud.

This is not the built-in myStrom integration of Home Assistant (domain `mystrom`). This one has the domain `mystrom_switch` and only supports the myStrom WiFi Switch. Report problems with myStrom bulbs, LED strips or buttons to [Home Assistant Core](https://github.com/home-assistant/core/issues).

## Features

- Switch the plug on and off
- Power (W), energy (kWh) and temperature (°C) sensors
- Energy sensor ready for the Energy dashboard. It follows the plug's own energy counter, so it also counts while Home Assistant is offline
- Discovery through DHCP and Zeroconf, plus manual setup by IP address
- Follows the plug when its IP address changes
- Poll interval and IP address can be changed later
- Diagnostics download for bug reports

## Supported devices

- myStrom WiFi Switch CH
- myStrom WiFi Switch EU

Requires Home Assistant 2025.8 or later.

## Installation

### Home Assistant Marketplace (Home Assistant 2026.11 and later)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=proBieri&repository=HAmyStrom&category=integration)

1. Select the button above. You can also open **Settings > Marketplace** and add `https://github.com/proBieri/HAmyStrom` as a custom repository of type Integration. Adding a custom repository needs a GitHub connection.
2. Install **myStrom Switch**.
3. Restart Home Assistant.

<!-- ha-marketplace:exclude-start -->
### HACS (Home Assistant before 2026.11)

1. In HACS, open the menu at the top right and select **Custom repositories**.
2. Add `https://github.com/proBieri/HAmyStrom` with the type **Integration**.
3. Search for **myStrom Switch** and download it.
4. Restart Home Assistant.

### Manual

1. Download the latest [release](https://github.com/proBieri/HAmyStrom/releases).
2. Copy `custom_components/mystrom_switch` into the `custom_components` folder of your Home Assistant configuration.
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Setup

Plugs on your network are usually discovered automatically and show up under **Settings > Devices & services**. Select **Add**, then give the plug a name.

To add a plug by hand:

1. Go to **Settings > Devices & services > Add integration**.
2. Search for **myStrom Switch**.
3. Enter the IP address of the plug and, if you like, the poll interval (5 to 300 seconds, default 10).
4. Give the plug a name.

Each plug is its own entry with one device.

### Changing settings later

- **Poll interval:** open the entry and select **Configure**.
- **IP address:** open the entry's menu and select **Reconfigure**. Usually you do not need to: when the plug gets a new address from your router, discovery finds it and updates the entry.

## Entities

| Entity | Description |
|---|---|
| `switch.<name>` | Turns the plug on and off |
| `sensor.<name>_power` | Current power in W |
| `sensor.<name>_energy` | Total energy in kWh, for the Energy dashboard |
| `sensor.<name>_temperature` | Temperature measured by the plug in °C |

The sensor names follow the language of your Home Assistant, for example "Leistung", "Energie" and "Temperatur" in German.

### How the energy is measured

With current firmware (for example 4.0.x) the plug counts its energy since it last started. The energy sensor adds up this counter and keeps the total across restarts of Home Assistant and of the plug. Energy used while Home Assistant is offline is counted too. Only energy used between the last reading and a restart of the plug itself is lost.

Older firmware without this counter falls back to adding up the power readings over time. Gaps while the plug is unreachable are then left out.

To add the plug to the Energy dashboard, go to **Settings > Dashboards > Energy**, select **Add device** and choose its energy sensor.

## Example automation

```yaml
automation:
  - alias: "Turn off the coffee machine after 2 hours"
    triggers:
      - trigger: state
        entity_id: switch.coffee_machine
        to: "on"
        for:
          hours: 2
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.coffee_machine
```

## Troubleshooting

- **Plug not found:** check that it is on the same network as Home Assistant and that no firewall blocks HTTP to it. The myStrom app or your router shows its IP address.
- **Entities unavailable:** the plug did not answer. It becomes available again by itself when it answers. If its IP address changed and discovery did not pick it up, use **Reconfigure**.
- **Reporting a bug:** open the device, select **Download diagnostics** and attach the file to an [issue](https://github.com/proBieri/HAmyStrom/issues). The file leaves out IP addresses, MAC addresses and the WiFi name.

For more detail in the log, add this to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.mystrom_switch: debug
```

<!-- ha-marketplace:exclude-start -->
## Development

The integration uses the local REST API of the plug: `/report`, `/info`, `/relay` and `/toggle`.

Run the tests with Python 3.13 or later:

```bash
pip install -r requirements_test.txt
pytest
```

The HACS and hassfest checks run on every push through GitHub Actions.
<!-- ha-marketplace:exclude-end -->

## License

MIT. See [LICENSE](LICENSE).

"""Constants for the myStrom Switch integration."""
from __future__ import annotations

DOMAIN = "mystrom_switch"

# Default values
DEFAULT_SCAN_INTERVAL = 10

# Configuration
CONF_MAC = "mac"
CONF_SCAN_INTERVAL = "scan_interval"

# Attributes
ATTR_POWER = "power"
ATTR_TEMPERATURE = "temperature"
ATTR_RELAY = "relay"


def normalize_mac(value: str | None) -> str | None:
    """Return the MAC as 12 uppercase hex digits, or None if value is no MAC."""
    if not value:
        return None
    mac = value.replace(":", "").replace("-", "").replace(".", "").upper()
    if len(mac) == 12 and all(c in "0123456789ABCDEF" for c in mac):
        return mac
    return None

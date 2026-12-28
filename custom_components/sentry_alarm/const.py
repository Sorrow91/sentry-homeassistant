"""Feste Werte."""

from typing import Any

from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.util.hass_dict import HassKey

DOMAIN = "sentry_alarm"
EREIGNIS = "sentry_alarm"
# Unter diesem Schlüssel steht die laufende Anlage, und so erfahren Geräte von einer neuen
ANLAGE: HassKey[Any] = HassKey("sentry_alarm_anlage")
ANLAGE_NEU = "sentry_alarm_anlage_neu"

HA_ZUSTAND = {
    "abwesend": AlarmControlPanelState.ARMED_AWAY,
    "zuhause": AlarmControlPanelState.ARMED_HOME,
    "nacht": AlarmControlPanelState.ARMED_NIGHT,
    "urlaub": AlarmControlPanelState.ARMED_VACATION,
}
MODUS_NAME = {"abwesend": "Abwesend", "zuhause": "Zuhause", "nacht": "Nacht", "urlaub": "Urlaub"}

# Mit älterer Firmware läuft der Alarm, auf der Einstellungsseite des Geräts können aber Seiten fehlen
FIRMWARE_MIN = "2.3.0"

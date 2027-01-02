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

# Eigene Modi kennt Home Assistant nicht, Apple Home auch nicht. Dort gelten sie als einer von diesen
WIE = ("abwesend", "zuhause", "nacht")
# Namen aus den Material Design Icons. Formen stehen in www/pages.js, am Display in arming.cpp und sentry.yaml
SYMBOLE = (
    "dog", "cat", "baby-carriage", "account-group", "human-cane", "broom",
    "hammer-wrench", "laptop", "school", "bed", "sofa", "television",
    "silverware-fork-knife", "party-popper", "grill", "flower", "pool", "white-balance-sunny",
    "dumbbell", "run", "car", "key", "heart", "star",
)  # fmt: skip
# Ältere Firmware zeigt für unbekannte Modi „Abwesend“, sie erfährt nichts davon
FIRMWARE_EIGENE = "2.10.0"
# Ab hier leuchtet ein eigener Modus in seiner eigenen Farbe
FIRMWARE_FARBE = "2.11.0"

# Mit älterer Firmware läuft der Alarm, auf der Einstellungsseite des Geräts können aber Seiten fehlen
FIRMWARE_MIN = "2.3.0"

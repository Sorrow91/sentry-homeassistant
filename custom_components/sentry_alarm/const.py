"""Feste Werte."""

from homeassistant.components.alarm_control_panel import AlarmControlPanelState

DOMAIN = "sentry_alarm"
EREIGNIS = "sentry_alarm"

HA_ZUSTAND = {
    "abwesend": AlarmControlPanelState.ARMED_AWAY,
    "zuhause": AlarmControlPanelState.ARMED_HOME,
    "nacht": AlarmControlPanelState.ARMED_NIGHT,
    "urlaub": AlarmControlPanelState.ARMED_VACATION,
}
MODUS_NAME = {"abwesend": "Abwesend", "zuhause": "Zuhause", "nacht": "Nacht", "urlaub": "Urlaub"}

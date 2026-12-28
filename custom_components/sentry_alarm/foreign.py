"""Eine andere Alarmanlage am Gerät anzeigen und bedienen, etwa Ring oder Alarmo."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from . import names

_LOGGER = logging.getLogger(__name__)

# Modus: Bit in supported_features und Dienst
_MODI = {
    "abwesend": (2, "alarm_arm_away"),
    "zuhause": (1, "alarm_arm_home"),
    "nacht": (4, "alarm_arm_night"),
    "urlaub": (32, "alarm_arm_vacation"),
}
_LANGE = 604_800_000


def beobachte(hass: HomeAssistant, wahl: dict[str, Any], f: Callable[[], None]) -> CALLBACK_TYPE:
    alle = [wahl["alarm"], *(n for k in ("fenster", "tueren", "bewegung") for n in wahl.get(k, []))]
    return async_track_state_change_event(hass, alle, callback(lambda _e: f()))


def _ganz(wert: Any) -> int:
    try:
        return max(0, round(float(wert)))
    except (TypeError, ValueError, OverflowError):
        return 0


def _modi(hass: HomeAssistant, wahl: dict[str, Any]) -> list[str]:
    """Nur was die Alarmanlage auch kann."""
    z = hass.states.get(wahl["alarm"])
    kann = z.attributes.get("supported_features") if z else None
    return [m for m, (bit, _) in _MODI.items() if m in wahl.get("modi", []) and (kann is None or _ganz(kann) & bit)]


def stand(hass: HomeAssistant, wahl: dict[str, Any]) -> dict[str, Any]:
    alarm = hass.states.get(wahl["alarm"])
    zustand = alarm.state if alarm else "unavailable"
    at = alarm.attributes if alarm else {}
    seit = max(0.0, (dt_util.utcnow() - alarm.last_changed).total_seconds()) if alarm else 0.0

    def namen(was: str, *soll: str) -> list[str]:
        an, weg = [], []
        for n in wahl.get(was, []):
            z = hass.states.get(n)
            (an if z and z.state == "on" else weg if not z or z.state != "off" else []).append(names.name(hass, n))
        return list(dict.fromkeys(an if soll else weg))

    # Manche Alarmanlagen melden auch beim Rausgehen „pending“
    raus = zustand == "pending" and str(at.get("post_pending_state") or "").startswith("armed")
    gehen, kommen = _ganz(wahl.get("zeit_gehen")), _ganz(wahl.get("zeit_kommen"))
    # Alarmo nennt die ganze Zeit, Ring nur den Rest
    if rest := _ganz(at.get("exitSecondsLeft")):
        gehen = round(rest + seit)
    if rest := _ganz(at.get("entrySecondsLeft")):
        kommen = round(rest + seit)
    if ganz := _ganz(at.get("delay")):
        gehen = kommen = ganz
    schuld = list(at.get("open_sensors") or [])[:1] or [
        n for k in ("tueren", "fenster", "bewegung") for n in wahl.get(k, []) if hass.states.is_state(n, "on")
    ]
    return {
        "zustand": "arming" if raus else zustand,
        "seit": min(_LANGE, int(seit * 1000)),
        "dauer": gehen if raus or zustand == "arming" else kommen if zustand == "pending" else 0,
        "gehen": gehen,
        "fenster": namen("fenster", "on"),
        "tueren": namen("tueren", "on"),
        "bewegung": namen("bewegung", "on"),
        "unklar": list(dict.fromkeys(namen("fenster") + namen("tueren"))),
        "bewegung_unklar": namen("bewegung"),
        "modi": _modi(hass, wahl),
        "mit_offen": bool(wahl.get("fenster") or wahl.get("tueren")),
        "mit_bewegung": bool(wahl.get("bewegung")),
        "ausloeser": names.name(hass, schuld[0]) if schuld and zustand == "triggered" else "",
        "wer": "",
        "gefahren": [],
        "stoerungen": [],
    }


async def schalte(hass: HomeAssistant, wahl: dict[str, Any], modus: str | None) -> bool:
    """Ein- oder ausschalten. False: Es blieb aus, weil noch etwas offen ist."""
    if modus and modus not in _modi(hass, wahl):
        return True
    daten = {"entity_id": wahl["alarm"]}
    if wahl.get("code"):
        daten["code"] = wahl["code"]
    try:
        await hass.services.async_call(
            "alarm_control_panel", _MODI[modus][1] if modus else "alarm_disarm", daten, blocking=True
        )
    except HomeAssistantError:
        _LOGGER.warning("%s hat nicht geschaltet", wahl["alarm"], exc_info=True)
        return modus is None
    if modus is None:
        return True
    # Erst danach steht in Home Assistant, ob es geklappt hat
    await asyncio.sleep(0.3)
    z = hass.states.get(wahl["alarm"])
    return not (z and z.state == "disarmed" and z.attributes.get("open_sensors"))

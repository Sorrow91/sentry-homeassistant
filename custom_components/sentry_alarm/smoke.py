"""Rauchmelder, die Rauch nur als Ereignis melden, etwa bei Bosch Smart Home.

Dort ist nur das Hauptsystem ein Rauchsensor. Die einzelnen Melder schicken ein Ereignis und nennen damit den Raum.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from .hub import Anlage

# Dieser Melder hat den Rauch selbst erkannt. „secondary_alarm“ heult nur mit, „intrusion_alarm“ ist ein Einbruch.
_RAUCH = "primary_alarm"
_HAUPTSYSTEM = "SMOKE_DETECTION_SYSTEM"
_FRISCH = timedelta(minutes=1)


def ist_melder(z: State | None) -> bool:
    """Ob diese Entität ein Rauchmelder ist, der nur Ereignisse schickt."""
    return z is not None and z.domain == "event" and _RAUCH in (z.attributes.get("event_types") or ())


@callback
def hauptsystem(hass: HomeAssistant, entitaet: str) -> str | None:
    """Rauchsensor des Hauptsystems, zu dem ein Melder gehört, auch für das Hauptsystem selbst."""
    reg, geraete = er.async_get(hass), dr.async_get(hass)
    e = reg.async_get(entitaet)
    if not e or not e.config_entry_id:
        return None
    for n in er.async_entries_for_config_entry(reg, e.config_entry_id):
        if n.domain == "binary_sensor" and (n.device_class or n.original_device_class) == "smoke" and n.device_id:
            g = geraete.async_get(n.device_id)
            if g and g.model == _HAUPTSYSTEM:
                return n.entity_id
    return None


class Rauchmelder:
    """Macht aus den Ereignissen einen Zustand und fasst Melder mit ihrem Hauptsystem zusammen."""

    def __init__(self, anlage: Anlage) -> None:
        self._a = anlage
        # Zeitpunkt des Ereignisses, das schon vorbei ist, je Melder
        self._vorbei: dict[str, str] = {}

    def lage(self, z: State) -> str:
        """Offen heißt Rauch. Geht das Ende verloren, beendet das Hauptsystem den Rauch."""
        if z.state == STATE_UNAVAILABLE:
            return "unklar"
        wann = dt_util.parse_datetime(z.state)
        if z.attributes.get("event_type") != _RAUCH or wann is None or self._vorbei.get(z.entity_id) == z.state:
            return "zu"
        haupt = hauptsystem(self._a.hass, z.entity_id)
        h = self._a.hass.states.get(haupt) if haupt else None
        if h and h.state == "off" and h.last_changed > wann:
            self._vorbei[z.entity_id] = z.state
            return "zu"
        if haupt and (h is None or h.state not in ("on", "off")) and dt_util.utcnow() - wann > _FRISCH:
            # Nach einem Neustart steht noch das letzte Ereignis da, ob es noch gilt, weiß erst das Hauptsystem
            return "unklar"
        return "offen"

    def mit_hauptsystem(self) -> set[str]:
        """Hauptsysteme der aufgenommenen Melder. Sie werden mit beobachtet."""
        hass = self._a.hass
        melder = [n for n in self._a.einstellungen["sensoren"] if n.startswith("event.")]
        return {h for n in melder if (h := hauptsystem(hass, n))}

    def einzelne(self, haupt: str) -> list[str]:
        """Melder dieses Hauptsystems, die gerade Rauch melden."""
        return [n for n in self._a.zentrale.gefahren if n != haupt and self.gruppe(n) == haupt]

    def gruppe(self, entitaet: str) -> str | None:
        s = self._a.einstellungen["sensoren"].get(entitaet)
        return hauptsystem(self._a.hass, entitaet) if s and s["art"] == "rauch" else None

    def gefahren(self) -> list[str]:
        """Meldet ein einzelner Melder, sagt das Hauptsystem nichts Neues."""
        return [n for n in self._a.zentrale.gefahren if not (self.gruppe(n) == n and self.einzelne(n))]

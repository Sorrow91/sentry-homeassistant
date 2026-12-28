"""Leere Batterien und stumme Sensoren."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from homeassistant.helpers import entity_registry as er

if TYPE_CHECKING:
    from .hub import Anlage

BATTERIE_LEER = 15
STUMM_NACH = 1800


class Waechter:
    """Sieht nach, ob die Sensoren noch arbeiten."""

    def __init__(self, anlage: Anlage) -> None:
        self._a = anlage
        self.stoerungen: dict[str, str] = {}
        self._stumm_seit: dict[str, float] = {}

    def stand(self) -> dict[str, Any]:
        return {"stoerungen": self.stoerungen, "stumm_seit": self._stumm_seit}

    def laden(self, stand: dict[str, Any]) -> None:
        self.stoerungen = dict(stand.get("stoerungen", {}))
        self._stumm_seit = dict(stand.get("stumm_seit", {}))

    def batterie(self, entitaet: str) -> int | bool | None:
        """Ladung in Prozent, True für „leer“, None ohne Angabe."""
        reg = er.async_get(self._a.hass)
        e = reg.async_get(entitaet)
        if not e or not e.device_id:
            return None
        warnung: bool | None = None
        for n in er.async_entries_for_device(reg, e.device_id):
            if (n.device_class or n.original_device_class) != "battery":
                continue
            z = self._a.hass.states.get(n.entity_id)
            if z is None:
                continue
            if n.domain == "sensor":
                try:
                    return round(float(z.state))
                except (ValueError, OverflowError):
                    continue
            if n.domain == "binary_sensor" and z.state in ("on", "off"):
                warnung = z.state == "on"
        return True if warnung else None

    def sieh_nach(self) -> None:
        """Neue Störungen einmal melden, behobene vergessen."""
        if not self._a.gestartet:
            return
        jetzt, neu = time.time(), {}
        for n, s in self._a.einstellungen["sensoren"].items():
            if not s["an"]:
                continue
            if self._a.stumm(n):
                if jetzt - self._stumm_seit.setdefault(n, jetzt) >= STUMM_NACH:
                    neu[n] = "stumm"
                elif n in self.stoerungen:
                    neu[n] = self.stoerungen[n]
                continue
            self._stumm_seit.pop(n, None)
            b = self.batterie(n)
            if b is True or (b is not None and b <= BATTERIE_LEER):
                neu[n] = "batterie"
        frisch = {n: a for n, a in neu.items() if self.stoerungen.get(n) != a}
        self.stoerungen = neu
        self._stumm_seit = {n: t for n, t in self._stumm_seit.items() if n in self._a.einstellungen["sensoren"]}
        for n, art in frisch.items():
            self._a.melde("stoerung", sensor=n, grund=art)

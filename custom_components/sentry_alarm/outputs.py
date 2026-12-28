"""Sirene und Licht bei Alarm."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers.event import async_call_later

from .core import ALARM

if TYPE_CHECKING:
    from .hub import Anlage


class Ausgaben:
    """Schaltet ein, was bei Alarm an sein soll, und danach nur das wieder aus."""

    def __init__(self, anlage: Anlage) -> None:
        self._a = anlage
        self._an: list[str] = []  # von uns eingeschaltet
        self._alarm = False
        self._gefahr_seit: float | None = None
        self._gefahr_stumm = False
        self._gefahren: set[str] = set()
        self._ablauf: CALLBACK_TYPE | None = None

    def stand(self) -> dict[str, Any]:
        return {
            "an": self._an,
            "alarm": self._alarm,
            "gefahr_seit": self._gefahr_seit,
            "gefahr_stumm": self._gefahr_stumm,
            "gefahren": sorted(self._gefahren),
        }

    def laden(self, stand: dict[str, Any]) -> None:
        self._an = list(stand.get("an", []))
        self._alarm = stand.get("alarm", False)
        self._gefahr_seit = stand.get("gefahr_seit")
        self._gefahr_stumm = stand.get("gefahr_stumm", False)
        self._gefahren = set(stand.get("gefahren", self._a.zentrale.gefahren))

    def stop(self) -> None:
        if self._ablauf:
            self._ablauf()
            self._ablauf = None

    def gefahr_stumm(self) -> None:
        """Ausschalten beendet auch die Sirene bei Rauch oder Wasser."""
        self._gefahr_stumm = True

    def _gefahr_laut(self) -> bool:
        a = self._a.einstellungen["alarm"]
        gefahren = set(self._a.zentrale.gefahren)
        frisch, self._gefahren = gefahren - self._gefahren, gefahren
        if not gefahren:
            self._gefahr_seit, self._gefahr_stumm = None, False
            self.stop()
            return False
        if frisch or self._gefahr_seit is None:
            # Jeder weitere Melder macht wieder Lärm, auch wenn der erste schon stumm ist
            self.stop()
            self._gefahr_seit = time.time()
            self._gefahr_stumm = False
        if not a["sirene_bei_gefahr"] or self._gefahr_stumm:
            return False
        rest = self._gefahr_seit + (a["dauer"] or 180) - time.time()
        if rest <= 0:
            return False
        if not self._ablauf:
            self._ablauf = async_call_later(self._a.hass, rest, self._abgelaufen)
        return True

    @callback
    def _abgelaufen(self, _jetzt: Any) -> None:
        self._ablauf = None
        self.angleichen()

    @callback
    def angleichen(self) -> None:
        """Einschalten, was fehlt, ausschalten, was nicht mehr sein soll."""
        if not self._a.gestartet:
            return
        e = self._a.einstellungen["alarm"]
        alarm = self._a.zentrale.zustand == ALARM
        neu_alarm = alarm and not self._alarm
        self._alarm = alarm
        # Auch bei Alarm nachsehen, sonst gilt Rauch danach als neu und das Ausschalten macht ihn nicht still
        gefahr = self._gefahr_laut()
        soll = list(e["sirenen"]) if alarm or gefahr else []
        if alarm:
            soll += e["lichter"]
        for n in soll:
            if n in self._an:
                continue
            z = self._a.hass.states.get(n)
            if z and z.state == "on":
                # War schon an, bleibt danach auch an
                continue
            if n in e["lichter"] and not neu_alarm:
                # Von Hand ausgemachtes Licht nicht wieder einschalten
                continue
            self._an.append(n)
            self._schalte(n, True)
        for n in [n for n in self._an if n not in soll]:
            self._an.remove(n)
            self._schalte(n, False)

    def _schalte(self, entitaet: str, an: bool) -> None:
        daten: dict[str, Any] = {"entity_id": entitaet}
        if an and entitaet.startswith("light."):
            daten["brightness_pct"] = 100
        bereich = entitaet.split(".")[0]
        if not self._a.hass.services.has_service(bereich, "turn_on"):
            bereich = "homeassistant"
        self._a.hass.async_create_task(
            self._a.ruf(bereich, "turn_on" if an else "turn_off", daten)
        )

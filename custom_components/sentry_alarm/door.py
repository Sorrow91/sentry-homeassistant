"""Hängt das Türschloss an die Alarmanlage."""

from __future__ import annotations

import logging
import re
import time
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.core import CALLBACK_TYPE, Event, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from . import names
from .lock import Schloss, lies_nuki

if TYPE_CHECKING:
    from .hub import Anlage

_LOGGER = logging.getLogger(__name__)

_LAGE = {"locked": "zu", "unlocked": "auf", "open": "auf"}
_ANZEIGE = {**_LAGE, "jammed": "klemmt"}
_DREHT = ("locking", "unlocking", "opening")


class Tuerschloss:
    """Beobachtet Schloss und Tür."""

    def __init__(self, anlage: Anlage) -> None:
        self._a = anlage
        self._logik: Schloss | None = None
        self._ab: list[CALLBACK_TYPE] = []
        self._wecker: CALLBACK_TYPE | None = None
        self._zuletzt = "unklar"

    def nuki_kennung(self, entitaet: str | None) -> str | None:
        """Kennung eines Nuki, das über MQTT verbunden ist."""
        e = er.async_get(self._a.hass).async_get(entitaet) if entitaet else None
        if not e or e.platform != "mqtt" or not e.device_id:
            return None
        g = dr.async_get(self._a.hass).async_get(e.device_id)
        if not g or "nuki" not in (g.manufacturer or "").lower():
            return None
        for bereich, wert in g.identifiers:
            if bereich == "mqtt" and (m := re.search(r"[0-9A-Fa-f]{6,8}", wert)):
                return m[0]
        return None

    def stop(self) -> None:
        for ab in self._ab:
            ab()
        self._ab.clear()
        if self._wecker:
            self._wecker()
            self._wecker = None
        self._logik = None
        self._zuletzt = "unklar"

    async def async_start(self) -> None:
        """Beobachten, bei geänderter Auswahl neu."""
        self.stop()
        k = self._a.einstellungen["schloss"]
        if not k["entitaet"]:
            return
        kennung = self.nuki_kennung(k["entitaet"])
        z = self._a.zentrale
        self._logik = Schloss(
            k, kennung is not None, time.time, self._a.minuten, lambda: (z.zustand, z.modus), self._tu
        )
        hass = self._a.hass
        for n in filter(None, (k["tuer"], k["entitaet"])):
            if s := hass.states.get(n):
                self._neu(n, s.state)
                if n == k["entitaet"]:
                    self._merke(s.state)
        self._ab.append(
            async_track_state_change_event(
                hass, [n for n in (k["entitaet"], k["tuer"]) if n], self._zustand
            )
        )
        if kennung and not await self._hoere(kennung):
            # Ohne das Schloss muss die Alarmanlage trotzdem laufen
            _LOGGER.warning("MQTT ist aus, das Türschloss schaltet den Alarm erst, wenn MQTT läuft")
            self._warte(kennung)

    async def _hoere(self, kennung: str) -> bool:
        """Bedienung am Nuki über MQTT mitbekommen."""
        from homeassistant.components import mqtt  # noqa: PLC0415

        try:
            ab = await mqtt.async_subscribe(
                self._a.hass, f"nuki/{kennung}/lockActionEvent", self._nachricht
            )
        except HomeAssistantError:
            return False
        self._ab.append(ab)
        return True

    def _warte(self, kennung: str) -> None:
        """Verbinden, sobald MQTT läuft."""

        async def versuche() -> None:
            if warten in self._ab and await self._hoere(kennung):
                self._ab.remove(warten)
                warten()

        @callback
        def geaendert(_art: ConfigEntryChange, eintrag: ConfigEntry[Any]) -> None:
            if eintrag.domain == "mqtt" and eintrag.state is ConfigEntryState.LOADED:
                self._a.hass.async_create_task(versuche())

        warten = async_dispatcher_connect(self._a.hass, SIGNAL_CONFIG_ENTRY_CHANGED, geaendert)
        self._ab.append(warten)

    def anzeige(self) -> dict[str, str] | None:
        """Lage und Name für das Display. Solange das Schloss dreht, gilt die alte Lage."""
        k = self._a.einstellungen["schloss"]
        if not k["entitaet"]:
            return None
        namen = [names.name(self._a.hass, n) for n in (k["tuer"], k["entitaet"]) if n]
        return {
            "lage": self._zuletzt,
            "name": next((n for n in namen if "tür" in n.lower() or "door" in n.lower()), "Tür"),
        }

    def _merke(self, zustand: str | None) -> None:
        if zustand not in _DREHT:
            self._zuletzt = _ANZEIGE.get(zustand or "", "unklar")

    @callback
    def _zustand(self, event: Event[Any]) -> None:
        n, neu = event.data["entity_id"], event.data["new_state"]
        if neu:
            self._neu(n, neu.state)
        if n == self._a.einstellungen["schloss"]["entitaet"]:
            vorher = self._zuletzt
            self._merke(neu.state if neu else None)
            if vorher == "auf" and self._zuletzt == "zu":
                self._a.lichter.abgeschlossen()
            # Erst nach dem Schalten, sonst sieht das Display kurz den alten Alarm
            self._a.schloss_bewegt()

    def _neu(self, entitaet: str, zustand: str) -> None:
        if not self._logik:
            return
        if entitaet == self._a.einstellungen["schloss"]["entitaet"]:
            if l := _LAGE.get(zustand):
                self._logik.schloss(l)
        else:
            self._logik.tuer({"on": True, "off": False}.get(zustand))
        self._stelle_wecker()

    @callback
    def _nachricht(self, msg: Any) -> None:
        # Gemerkte Nachrichten sind alt, danach darf nichts mehr schalten
        if self._logik and not msg.retain and (a := lies_nuki(str(msg.payload))):
            self._logik.aktion(*a)
            self._stelle_wecker()

    def _stelle_wecker(self) -> None:
        if self._wecker:
            self._wecker()
            self._wecker = None
        if self._logik and (f := self._logik.faellig) is not None:
            self._wecker = async_call_later(self._a.hass, max(0, f - time.time()), self._geweckt)

    @callback
    def _geweckt(self, _jetzt: Any) -> None:
        self._wecker = None
        if self._logik:
            self._logik.tick()
            self._stelle_wecker()

    def _tu(self, was: str, modus: str | None = None) -> None:
        if was == "hinweis":
            self._a.melde("hinweis", sensor=self._a.einstellungen["schloss"]["entitaet"], raum="")
        elif was == "aus":
            self._a.hass.async_create_task(self._a.async_ausschalten(geprueft=True, wer="Schloss"))
        elif modus:
            self._a.hass.async_create_task(
                self._a.async_einschalten(modus, geprueft=True, wer="Schloss")
            )

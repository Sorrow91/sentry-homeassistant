"""Licht je Modus: alles aus bis auf ausgewählte, bei Dunkelheit an oder abwechselnd."""

from __future__ import annotations

from datetime import datetime, timedelta
import random
import time
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, State, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.sun import get_astral_event_next, is_up
from homeassistant.util import dt as dt_util

from .core import AN, AUS
from .settings import licht

if TYPE_CHECKING:
    from .hub import Anlage

WECHSEL = (20 * 60, 60 * 60)
SCHUTZ = 5  # So lange kann eine Gruppe ein ausgenommenes Licht noch mitnehmen
PRUEFEN = 60  # Dann sind Szenen durch, die beim Abschließen alles ausschalten


def ist_gruppe(z: State) -> bool:
    """Gruppen nehmen beim Ausschalten auch ausgenommene Lichter mit."""
    a = z.attributes
    return bool(a.get("entity_id") or a.get("is_deconz_group") or a.get("is_hue_group"))


def licht_geregelt(einstellungen: dict[str, Any], modus: str) -> bool:
    """Schaltet dieser Modus alles aus? Dann können andere Automationen das Licht in Ruhe lassen."""
    return licht(einstellungen, modus)["aus"]


def mit_mitgliedern(hass: HomeAssistant, lichter: list[str]) -> set[str]:
    """Die Lichter und alles, was in ihren Gruppen steckt."""
    alle, offen = set(), list(lichter)
    while offen:
        n = offen.pop()
        if n not in alle:
            alle.add(n)
            if z := hass.states.get(n):
                offen += z.attributes.get("entity_id") or []
    return alle


def abend_bis(bis: str, jetzt: datetime) -> datetime:
    """Ende des laufenden Abends. Zeiten vor 12 Uhr gehören zum nächsten Morgen."""
    stunde, minute = map(int, bis.split(":"))
    tag = jetzt.date() - timedelta(days=jetzt.hour < 12) + timedelta(days=stunde < 12)
    return datetime(tag.year, tag.month, tag.day, stunde, minute, tzinfo=jetzt.tzinfo)


class Lichter:
    """Schaltet nur, wenn der Modus beginnt oder es dunkel oder hell wird. Dazwischen gilt, was jemand von Hand macht.

    Eine Minute nach dem Beginn und nach dem Abschließen wird einmal nachgesehen.
    """

    def __init__(self, anlage: Anlage) -> None:
        self._a = anlage
        self._modus: str | None = None  # Für ihn ist schon geschaltet
        self._laeuft = False  # Es ist dunkel und die ausgewählten Lichter sind an der Reihe
        self._an: list[str] = []  # Gehen aus, wenn es hell wird
        self._wechsel: float | None = None
        self._warten: dict[str, bool] = {}  # Nicht erreichbar, wird nachgeholt
        self._schutz = 0.0
        self._wecker: CALLBACK_TYPE | None = None
        self._pruefer: CALLBACK_TYPE | None = None
        self._soll_an: set[str] = set()  # Waren an, als die Prüfung bestellt wurde
        self._soll_aus: dict[str, float] = {}  # Ausgeschaltet, und wann
        self._ab: CALLBACK_TYPE | None = None
        self._belauscht: list[str] = []

    def stand(self) -> dict[str, Any]:
        return {
            "modus": self._modus,
            "laeuft": self._laeuft,
            "an": self._an,
            "wechsel": self._wechsel,
            "warten": self._warten,
        }

    def laden(self, stand: dict[str, Any]) -> None:
        self._modus = stand.get("modus")
        self._laeuft = stand.get("laeuft", False)
        self._an = list(stand.get("an", []))
        self._wechsel = stand.get("wechsel")
        self._warten = dict(stand.get("warten", {}))

    def stop(self) -> None:
        for ab in (self._wecker, self._ab, self._pruefer):
            if ab:
                ab()
        self._wecker = self._ab = self._pruefer = None
        self._soll_an, self._soll_aus = set(), {}
        self._belauscht = []

    @callback
    def angleichen(self) -> None:
        if not self._a.gestartet:
            return
        z = self._a.zentrale
        if z.zustand == AUS:
            if self._modus is not None:
                # Das Licht bleibt, wie es gerade ist
                self.stop()
                self.laden({})
            return
        if z.zustand != AN or z.modus is None:
            # Beim Gehen noch nicht, und bei Alarm gehört das Licht dem Alarm
            return
        k = self._licht(z.modus)
        aus: list[str] = []
        an: list[str] = []
        if neu := z.modus != self._modus:
            self.stop()
            self.laden({"modus": z.modus})
            if k["aus"]:
                aus = self._alle_ausser(k["bis_auf"])
                self._schutz = time.time() + SCHUTZ
                self._soll_aus = dict.fromkeys(aus, time.time())
            self._pruefe_spaeter(k)
        if not k["bis_auf"] or k["dunkel"] == "nichts":
            self._lausche(k["bis_auf"] if k["aus"] else [])
            self._schalte(aus, an)
            return
        self._lausche(k["bis_auf"])
        jetzt = dt_util.now()
        ende = abend_bis(k["bis"], jetzt) if k["dunkel"] == "wechsel" else None
        laeuft = not is_up(self._a.hass) and (ende is None or jetzt < ende)
        if k["dunkel"] == "wechsel":
            if neu:
                aus += [n for n in k["bis_auf"] if self._ist(n, STATE_ON)]
            if laeuft and (not self._laeuft or self._wechsel is None or time.time() >= self._wechsel):
                vorher = self._an
                self._an = self._naechstes(k["bis_auf"])
                self._wechsel = time.time() + random.uniform(*WECHSEL)
                an = list(self._an)
                aus += [n for n in vorher if n not in an]
        elif laeuft and not self._laeuft:
            an = self._an = list(k["bis_auf"])
        if self._pruefer:
            self._soll_an.update(an)
        if self._laeuft and not laeuft:
            aus += self._an
            self._soll_an.difference_update(self._an)
            self._an, self._wechsel = [], None
            self._schutz = 0.0
        self._laeuft = laeuft
        self._schalte([n for n in dict.fromkeys(aus) if n not in an], an)
        self._stelle(ende if laeuft else None)

    def _licht(self, modus: str) -> dict[str, Any]:
        k, nie = licht(self._a.einstellungen, modus), self._a.einstellungen["licht"]["nie"]
        return {**k, "bis_auf": [n for n in k["bis_auf"] if n not in nie]}

    def _naechstes(self, lichter: list[str]) -> list[str]:
        """Ein anderes als eben, möglichst ein erreichbares. Ein einzelnes wechselt mit Dunkelheit ab."""
        andere = [n for n in lichter if n not in self._an]
        da = [n for n in andere if not self._weg(n)]
        return [random.choice(da or andere)] if andere else []

    def _alle_ausser(self, bis_auf: list[str]) -> list[str]:
        hass = self._a.hass
        ausgenommen = mit_mitgliedern(hass, [*bis_auf, *self._a.einstellungen["licht"]["nie"]])
        register = er.async_get(hass)
        return [
            z.entity_id
            for z in hass.states.async_all("light")
            if z.state == STATE_ON
            and z.entity_id not in ausgenommen
            and not ist_gruppe(z)
            # Schalter in den Einstellungen eines Geräts sind keine Lampen
            and not ((e := register.async_get(z.entity_id)) and e.entity_category)
        ]

    # ---- Einmal nachsehen

    @callback
    def abgeschlossen(self) -> None:
        """Die Tür wurde abgeschlossen, oft geht damit in der ganzen Wohnung das Licht aus."""
        z = self._a.zentrale
        if z.zustand == AN and z.modus is not None and z.modus == self._modus:
            self._pruefe_spaeter(self._licht(z.modus))

    def _pruefe_spaeter(self, k: dict[str, Any]) -> None:
        if not k["aus"] and k["dunkel"] == "nichts":
            return
        if self._pruefer:
            self._pruefer()
        self._soll_an.update(n for n in k["bis_auf"] if self._ist(n, STATE_ON))
        self._pruefer = async_call_later(self._a.hass, PRUEFEN, self._pruefe)

    @callback
    def _pruefe(self, _jetzt: Any) -> None:
        self._pruefer = None
        soll_an, soll_aus = self._soll_an, self._soll_aus
        self._soll_an, self._soll_aus = set(), {}
        z = self._a.zentrale
        if z.zustand != AN or z.modus is None or z.modus != self._modus:
            return
        k = self._licht(z.modus)
        erlaubt = self._an if k["dunkel"] == "wechsel" else k["bis_auf"]
        an = [n for n in erlaubt if n in soll_an and self._ist(n, STATE_OFF)]
        # Ging es aus und wieder an, war es jemand von Hand
        alle = self._alle_ausser(k["bis_auf"]) if k["aus"] else []
        aus = [
            n for n in alle
            if n in soll_aus and self._a.hass.states.get(n).last_changed.timestamp() <= soll_aus[n]
        ]
        if an or aus:
            self._schalte(aus, an)
            self._a.licht_geschaltet()

    # ---- Wecker und Lichter, die gerade fehlen

    def _stelle(self, ende: datetime | None) -> None:
        if self._wecker:
            self._wecker()
        hass = self._a.hass
        zeiten = [get_astral_event_next(hass, e).timestamp() for e in ("sunrise", "sunset")]
        if ende:
            zeiten.append(ende.timestamp())
        if self._wechsel:
            zeiten.append(self._wechsel)
        # Eine Sekunde danach, sonst gilt der Augenblick selbst noch als vorher
        self._wecker = async_call_later(hass, max(0, min(zeiten) - time.time()) + 1, self._geweckt)

    @callback
    def _geweckt(self, _jetzt: Any) -> None:
        self._wecker = None
        self.angleichen()
        self._a.licht_geschaltet()

    def _lausche(self, lichter: list[str]) -> None:
        if lichter == self._belauscht:
            return
        if self._ab:
            self._ab()
        self._belauscht = lichter
        self._ab = async_track_state_change_event(self._a.hass, lichter, self._licht_neu) if lichter else None

    @callback
    def _licht_neu(self, event: Event[Any]) -> None:
        n, alt, neu = (event.data[k] for k in ("entity_id", "old_state", "new_state"))
        if not neu or neu.state in (STATE_UNAVAILABLE, STATE_UNKNOWN) or self._a.zentrale.zustand != AN:
            return
        if n in self._warten:
            self._schalte(*(([], [n]) if self._warten[n] else ([n], [])))
            self._a.licht_geschaltet()
        elif alt and alt.state == STATE_ON and neu.state == STATE_OFF and time.time() < self._schutz:
            # Nicht jede Gruppe gibt sich zu erkennen, dann ging es mit ihr aus
            k = self._licht(self._a.zentrale.modus)
            if n in self._an or (k["aus"] and k["dunkel"] != "wechsel"):
                self._schalte([], [n])

    def _ist(self, n: str, zustand: str) -> bool:
        z = self._a.hass.states.get(n)
        return z is not None and z.state == zustand

    def _weg(self, n: str) -> bool:
        z = self._a.hass.states.get(n)
        return z is None or z.state == STATE_UNAVAILABLE

    def _schalte(self, aus: list[str], an: list[str]) -> None:
        for liste, wert in ((aus, False), (an, True)):
            for n in liste:
                self._warten.pop(n, None)
                if self._weg(n):
                    self._warten[n] = wert
        aus, an = ([n for n in liste if n not in self._warten] for liste in (aus, an))
        if aus or an:
            self._a.hass.async_create_task(self._rufe(aus, an))

    async def _rufe(self, aus: list[str], an: list[str]) -> None:
        # Erst aus, dann an: Nimmt eine Gruppe ein Licht mit, geht es danach wieder an
        if aus:
            await self._a.ruf("light", "turn_off", {"entity_id": aus})
        if an:
            await self._a.ruf("light", "turn_on", {"entity_id": an})

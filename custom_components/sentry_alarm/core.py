"""Alarmlogik von Sentry Alarm.

Kennt weder Home Assistant noch eine echte Uhr: Zustände der Sensoren kommen über
`sensor()`, die Zeit über `jetzt()`, Ergebnisse gehen über `melde()` hinaus. Wer die
Zentrale benutzt, ruft `tick()` auf, sobald `faellig` erreicht ist.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

MODI = ("abwesend", "zuhause", "nacht", "urlaub")
KONTAKTE = ("fenster", "tuer", "sonstige")
GEFAHREN = ("rauch", "wasser", "gas")
ARTEN = (*KONTAKTE, "bewegung", *GEFAHREN, "manipulation")

AUS, GEHT, AN, KOMMT, ALARM = "aus", "geht", "an", "kommt", "alarm"

# Melder bleiben nach einer Bewegung noch an, wenn der Saugroboter schon steht
NACH_DEM_SAUGEN = 60


@dataclass
class Ergebnis:
    """Antwort auf einen Befehl."""

    ok: bool
    grund: str = ""
    offen: list[str] = field(default_factory=list)


class Zentrale:
    """Eine Alarmanlage."""

    def __init__(
        self,
        konfig: dict[str, Any],
        jetzt: Callable[[], float],
        melde: Callable[[str, dict[str, Any]], None],
    ) -> None:
        self.konfig = konfig
        self._jetzt = jetzt
        self._melde = melde

        self.zustand = AUS
        self.modus: str | None = None
        self.seit = jetzt()
        self.dauer = 0
        self.ablauf: float | None = None
        self.umgangen: list[str] = []
        self.ausloeser: list[str] = []
        self.gefahren: list[str] = []
        self.wer: str | None = None

        # Wohin es zurückgeht, wenn das Einschalten nicht klappt oder der Alarm endet
        self._zurueck: tuple[str | None, list[str]] = (None, [])
        self._trotzdem = False
        self._bereit = False
        self._lage: dict[str, str] = {}  # letzter klarer Zustand je Sensor
        self._bewegt: dict[str, tuple[float, str]] = {}  # Raum: wann, welcher Melder
        self._bewegt_an: dict[str, str] = {}  # Melder, die noch Bewegung sehen: Raum
        self._saugt = False
        self._pause_bis = 0.0

    # ---- Befehle

    def einschalten(
        self,
        modus: str,
        *,
        sofort: bool = False,
        trotzdem: bool = False,
        wer: str | None = None,
    ) -> Ergebnis:
        """Einschalten oder den Modus wechseln."""
        m = self.konfig["modi"].get(modus)
        if not m or not m["an"]:
            return Ergebnis(False, "modus")
        if self.zustand in (KOMMT, ALARM):
            return Ergebnis(False, "alarm")
        if self.modus == modus and not (self.zustand == GEHT and sofort):
            return Ergebnis(True)

        if self.zustand == AN:
            self._zurueck = (self.modus, self.umgangen)
        elif self.zustand == AUS:
            self._zurueck = (None, [])
        self.modus, self.wer, self._trotzdem = modus, wer, trotzdem
        self.umgangen, self.ausloeser = [], []
        self._bewegung_vergessen()

        if sofort or not m["gehen"]:
            return self._fertig_eingeschaltet()
        self._setze(GEHT, m["gehen"])
        self._melde("geht", {"modus": modus, "dauer": self.dauer, "wer": wer})
        return Ergebnis(True)

    def ausschalten(self, wer: str | None = None) -> Ergebnis:
        """Ausschalten, egal in welchem Zustand."""
        if self.zustand == AUS:
            return Ergebnis(True)
        vorher, modus, ausloeser = self.zustand, self.modus, self.ausloeser
        self.modus, self.wer = None, wer
        self.umgangen, self.ausloeser = [], []
        self._zurueck = (None, [])
        self._bewegung_vergessen()
        self._setze(AUS)
        self._melde(
            "ausgeschaltet",
            {"vorher": vorher, "modus": modus, "wer": wer, "ausloeser": ausloeser},
        )
        return Ergebnis(True)

    def ausloesen(self) -> None:
        """Alarm von Hand, auch bei ausgeschalteter Anlage."""
        self._alarm([])

    def saugt(self, laeuft: bool) -> None:
        """Bewegungsmelder anhalten, solange ein Saugroboter fährt."""
        if self._saugt and not laeuft:
            self._pause_bis = self._jetzt() + NACH_DEM_SAUGEN
        self._saugt = laeuft

    # ---- Sensoren

    def sensor(self, name: str, neu: str) -> None:
        """Neuer Zustand eines Sensors: offen, zu oder unklar."""
        s = self._sensor(name)
        if s is None or neu == "unklar":
            # Bei Funklöchern gilt der letzte klare Zustand weiter
            return
        alt = self._lage.get(name)
        self._lage[name] = neu
        art = s["art"]
        if art in GEFAHREN:
            self._gefahr(name, art, neu)
        elif art == "manipulation":
            if neu == "offen" and alt == "zu" and self._bereit:
                self._melde("manipulation", {"sensor": name})
        elif art == "bewegung":
            self._bewegung(name, s, alt, neu)
        elif neu == "zu":
            if name in self.umgangen:
                self.umgangen = [n for n in self.umgangen if n != name]
        elif alt != "offen":
            self._offen(name)

    def sensoren_geaendert(self) -> None:
        """Ein Melder, den es nicht mehr gibt, kann seine Gefahr nie beenden.

        Ohne Entwarnung: Ob der Rauch weg ist, weiß dann niemand.
        """
        self.gefahren = [
            n for n in self.gefahren if (s := self._sensor(n)) and s["art"] in GEFAHREN
        ]

    def bereit(self) -> None:
        """Home Assistant ist gestartet, die Zustände der Sensoren sind da."""
        self._bereit = True
        for name in list(self.gefahren):
            if self._lage.get(name) == "zu" or self._sensor(name) is None:
                self._entwarnung(name)
        for name, lage in list(self._lage.items()):
            s = self._sensor(name)
            if s and s["art"] in GEFAHREN:
                self._gefahr(name, s["art"], lage)
        self.tick()
        for name in self._offene():
            self._offen(name)

    def tick(self) -> None:
        """Abgelaufene Zeiten abarbeiten."""
        if not self._bereit or self.ablauf is None or self._jetzt() < self.ablauf:
            return
        if self.zustand == GEHT:
            self._fertig_eingeschaltet()
        elif self.zustand == KOMMT:
            self._alarm([])
        elif self.zustand == ALARM:
            self._alarm_ende()

    @property
    def faellig(self) -> float | None:
        """Wann `tick()` das nächste Mal etwas zu tun hat."""
        return self.ablauf

    def offen_fuer(self, modus: str) -> list[str]:
        """Offene Fenster und Türen, die in diesem Modus überwacht würden."""
        return self._offene(modus)

    # ---- Stand über einen Neustart retten

    def stand(self) -> dict[str, Any]:
        """Alles, was einen Neustart überleben muss."""
        return {
            "zustand": self.zustand,
            "modus": self.modus,
            "seit": self.seit,
            "dauer": self.dauer,
            "ablauf": self.ablauf,
            "umgangen": list(self.umgangen),
            "ausloeser": list(self.ausloeser),
            "gefahren": list(self.gefahren),
            "wer": self.wer,
            "zurueck": [self._zurueck[0], list(self._zurueck[1])],
            "trotzdem": self._trotzdem,
        }

    def laden(self, stand: dict[str, Any]) -> None:
        """Den Stand von vor dem Neustart übernehmen."""
        zustand, modus = stand.get("zustand"), stand.get("modus")
        self.gefahren = list(stand.get("gefahren", []))
        if zustand not in (GEHT, AN, KOMMT, ALARM):
            return
        if modus not in self.konfig["modi"] and not (zustand == ALARM and modus is None):
            return
        self.zustand, self.modus = zustand, modus
        self.seit = stand.get("seit", self.seit)
        self.dauer = stand.get("dauer", 0)
        self.ablauf = stand.get("ablauf")
        self.umgangen = list(stand.get("umgangen", []))
        self.ausloeser = list(stand.get("ausloeser", []))
        self.wer = stand.get("wer")
        zurueck = stand.get("zurueck") or [None, []]
        self._zurueck = (zurueck[0], list(zurueck[1]))
        self._trotzdem = bool(stand.get("trotzdem"))

    # ---- Innenleben

    def _setze(self, zustand: str, dauer: int = 0) -> None:
        self.zustand = zustand
        self.seit = self._jetzt()
        self.dauer = dauer
        self.ablauf = self.seit + dauer if dauer else None

    def _sensor(self, name: str) -> dict[str, Any] | None:
        s = self.konfig["sensoren"].get(name)
        return s if s and s.get("an", True) else None

    def _offene(self, modus: str | None = None) -> list[str]:
        modus = modus or self.modus
        return [
            n
            for n, lage in self._lage.items()
            if lage == "offen"
            and (s := self._sensor(n))
            and s["art"] in KONTAKTE
            and modus in s["modi"]
        ]

    def _fertig_eingeschaltet(self) -> Ergebnis:
        offen = self._offene()
        im_weg = [
            n
            for n in offen
            if not self._trotzdem and not self.konfig["sensoren"][n].get("umgehen")
        ]
        if im_weg:
            gewollt = self.modus
            self.modus, self.umgangen = self._zurueck
            if self.modus:
                # Was gerade offen ist, soll beim alten Modus nicht gleich auslösen
                self.umgangen = self._offene()
            self._setze(AN if self.modus else AUS)
            self._melde(
                "fehlgeschlagen",
                {"modus": gewollt, "offen": im_weg, "jetzt": self.modus, "wer": self.wer},
            )
            return Ergebnis(False, "offen", im_weg)
        self.umgangen = offen
        self._zurueck = (None, [])
        self._bewegung_vergessen()
        self._setze(AN)
        self._melde("eingeschaltet", {"modus": self.modus, "umgangen": offen, "wer": self.wer})
        return Ergebnis(True)

    def _offen(self, name: str) -> None:
        """Ein Fenster oder eine Tür ist aufgegangen."""
        s = self.konfig["sensoren"][name]
        if (
            not self._bereit
            or self.zustand not in (AN, KOMMT, ALARM)
            or name in self.umgangen
            or self.modus not in s["modi"]
        ):
            return
        if self.zustand == ALARM:
            self._weiterer(name)
        elif s.get("sofort", True):
            self._alarm([name])
        elif self.zustand == AN:
            kommen = self.konfig["modi"][self.modus]["kommen"]
            if not kommen:
                self._alarm([name])
                return
            self.ausloeser = [name]
            self._setze(KOMMT, kommen)
            self._melde("kommt", {"modus": self.modus, "sensor": name, "dauer": kommen})

    def _weiterer(self, name: str) -> None:
        if name not in self.ausloeser:
            self.ausloeser = [*self.ausloeser, name]
            self._melde("weiterer_ausloeser", {"sensor": name, "ausloeser": self.ausloeser})

    def _alarm(self, sensoren: list[str]) -> None:
        if self.zustand == ALARM:
            return
        if self.zustand == GEHT:
            # Von Hand ausgelöst, während jemand geht: danach ist die Anlage an
            self._zurueck = (None, [])
        vorher = self.ausloeser if self.zustand == KOMMT else []
        self.ausloeser = [*vorher, *(s for s in sensoren if s not in vorher)]
        self._setze(ALARM, self.konfig["alarm"]["dauer"])
        self._melde("alarm", {"modus": self.modus, "ausloeser": self.ausloeser})

    def _alarm_ende(self) -> None:
        """Sirene aus, die Anlage überwacht weiter."""
        ausloeser = self.ausloeser
        self.ausloeser = []
        self._bewegung_vergessen()
        if self.modus:
            self.umgangen = self._offene()
        self._setze(AN if self.modus else AUS)
        self._melde("alarm_ende", {"modus": self.modus, "ausloeser": ausloeser})

    def _bewegung_vergessen(self) -> None:
        self._bewegt = {}
        self._bewegt_an = {}

    def _bewegung(self, name: str, s: dict[str, Any], alt: str | None, neu: str) -> None:
        if neu == "zu":
            if raum := self._bewegt_an.pop(name, None):
                self._bewegt[raum] = (self._jetzt(), name)
            return
        if (
            alt != "zu"
            or not self._bereit
            or self.zustand not in (AN, ALARM)
            or self.modus not in s["modi"]
            or self._saugt
            or self._jetzt() < self._pause_bis
        ):
            return
        if self.zustand == ALARM:
            self._weiterer(name)
            return

        raum = s.get("raum") or name
        jetzt, zeit = self._jetzt(), self.konfig["bewegung"]["zeit"]
        frisch = {r: n for r, (wann, n) in self._bewegt.items() if jetzt - wann <= zeit}
        frisch.update({r: n for n, r in self._bewegt_an.items()})
        self._bewegt[raum] = (jetzt, name)
        self._bewegt_an[name] = raum
        andere = [n for r, n in frisch.items() if r != raum]
        if self.konfig["bewegung"]["regel"] == "eins" or andere:
            self._alarm([*andere, name])
        elif raum not in frisch:
            self._melde("hinweis", {"sensor": name, "raum": raum})

    def _gefahr(self, name: str, art: str, neu: str) -> None:
        if not self._bereit:
            return
        if neu == "offen" and name not in self.gefahren:
            self.gefahren = [*self.gefahren, name]
            self._melde("gefahr", {"sensor": name, "art": art})
        elif neu == "zu" and name in self.gefahren:
            self._entwarnung(name)

    def _entwarnung(self, name: str) -> None:
        self.gefahren = [n for n in self.gefahren if n != name]
        art = (self.konfig["sensoren"].get(name) or {}).get("art")
        self._melde("entwarnung", {"sensor": name, "art": art})

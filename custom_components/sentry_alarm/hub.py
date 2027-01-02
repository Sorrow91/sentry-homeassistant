"""Verbindet die Alarmlogik mit Home Assistant."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
from functools import partial
import logging
import time
from typing import Any, NoReturn
import uuid

import voluptuous as vol

from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import codes, names
from .const import DOMAIN, EREIGNIS, HA_ZUSTAND, MODUS_NAME
from .core import AUS, Ergebnis, Zentrale
from .door import Tuerschloss
from .lights import Lichter
from .messages import Mitteilungen
from .outputs import Ausgaben
from .settings import EIGENE_ANGABEN, EIGENE_MAX, SCHEMA, aendere, ist_eigen
from .smoke import Rauchmelder, ist_melder
from .watch import Waechter

_LOGGER = logging.getLogger(__name__)

_OFFEN = {"on", "open", "opening", "unlocked"}
_ZU = {"off", "closed", "locked"}
_SAUGT = {"cleaning", "returning", "on"}
_SAUGER = {
    "cleaning": "saugt",
    "on": "saugt",
    "returning": "zurueck",
    "docked": "station",
    "paused": "pause",
    "error": "stoerung",
}
_NACHSEHEN = timedelta(minutes=10)
OFFEN_BLEIBT = 300


def lage(zustand: str | None) -> str:
    """Zustand einer Entität als offen, zu oder unklar."""
    return "offen" if zustand in _OFFEN else "zu" if zustand in _ZU else "unklar"


class Anlage:
    """Die Alarmanlage in Home Assistant."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._speicher: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.einstellungen", private=True, atomic_writes=True
        )
        self._stand: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.stand", private=True, atomic_writes=True
        )
        self.einstellungen: dict[str, Any] = SCHEMA({})
        self.buch: dict[str, Any] = {"salz": codes.neues_salz(), "personen": []}
        self._konfig: dict[str, Any] = {}
        self.zentrale = Zentrale(self._konfig, time.time, self._gemeldet)
        self.pruefer = codes.Pruefer(self.buch, time.time)
        # Zählt Codes, die niemand verlangt hat. Sie sperren sonst das Ausschalten
        self._ungefragt = codes.Pruefer(self.buch, time.time)
        self._pruefung = asyncio.Lock()
        self._offen: dict[str, tuple[float, str]] = {}
        self.mitteilungen = Mitteilungen(self)
        self.ausgaben = Ausgaben(self)
        self.lichter = Lichter(self)
        self.waechter = Waechter(self)
        self.rauchmelder = Rauchmelder(self)
        self.schloss = Tuerschloss(self)
        self._zuhoerer: list[Callable[[], None]] = []
        self._ereignis_zuhoerer: list[Callable[[str, dict[str, Any]], None]] = []
        self._beenden: list[CALLBACK_TYPE] = []
        self._sensoren_ab: CALLBACK_TYPE | None = None
        self._wecker: CALLBACK_TYPE | None = None
        self.gestartet = False

    # ---- Start und Ende

    async def async_start(self) -> None:
        if gespeichert := await self._speicher.async_load():
            self.einstellungen = SCHEMA(gespeichert["einstellungen"])
            self.buch = gespeichert["buch"]
        self.pruefer = codes.Pruefer(self.buch, time.time)
        self._ungefragt = codes.Pruefer(self.buch, time.time)
        self._baue_konfig()
        if stand := await self._stand.async_load():
            self.zentrale.laden(stand.get("zentrale", {}))
            self.pruefer.laden(stand.get("codes", {}))
            self._ungefragt.laden(stand.get("ungefragt", {}))
            self.ausgaben.laden(stand.get("ausgaben", {}))
            self.lichter.laden(stand.get("lichter", {}))
            self.waechter.laden(stand.get("waechter", {}))
            self.mitteilungen.laden(stand.get("mitteilungen", {}))
        self._beobachte()
        self._beenden.append(async_at_started(self.hass, self._bereit))
        self._beenden.append(
            async_track_time_interval(self.hass, self._sieh_nach, _NACHSEHEN)
        )

    async def async_stop(self) -> None:
        for ab in self._beenden:
            ab()
        self._beenden.clear()
        if self._sensoren_ab:
            self._sensoren_ab()
        if self._wecker:
            self._wecker()
        self._sensoren_ab = self._wecker = None
        self.schloss.stop()
        self.ausgaben.stop()
        self.lichter.stop()
        await self._stand.async_save(self._stand_daten())

    async def _bereit(self, _hass: HomeAssistant) -> None:
        self._lies_sensoren()
        self.zentrale.bereit()
        self.gestartet = True
        await self.schloss.async_start()
        self.waechter.sieh_nach()
        self._geaendert()

    @callback
    def _sieh_nach(self, _jetzt: Any) -> None:
        self.waechter.sieh_nach()
        self._sage_bescheid()

    # ---- Einstellungen

    async def async_aendere(self, teil: dict[str, Any]) -> None:
        """Einstellungen ändern, nur bei ausgeschaltetem Alarm."""
        self.nur_ausgeschaltet()
        neu = aendere(self.einstellungen, teil)
        schloss_neu = neu["schloss"] != self.einstellungen["schloss"]
        self.einstellungen = neu
        self._baue_konfig()
        self._beobachte()
        self.zentrale.sensoren_geaendert()
        self._lies_sensoren()
        self.waechter.sieh_nach()
        if schloss_neu and self.gestartet:
            await self.schloss.async_start()
        await self._async_sichere()
        self._geaendert()

    def nur_ausgeschaltet(self) -> None:
        """Bei eingeschaltetem Alarm soll niemand Sensoren abwählen können."""
        if self.zentrale.zustand != AUS:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="erst_ausschalten"
            )

    async def _async_sichere(self) -> None:
        e = self.einstellungen
        if not e["licht"]["nie"]:
            # Ältere Versionen kennen das nicht und könnten die Datei sonst nicht lesen
            e = {k: w for k, w in e.items() if k != "licht"}
        await self._speicher.async_save({"einstellungen": e, "buch": self.buch})

    def _baue_konfig(self) -> None:
        e = self.einstellungen
        self._konfig.clear()
        self._konfig.update({k: e[k] for k in ("modi", "bewegung", "alarm")})
        self._konfig["sensoren"] = {
            n: {**s, "raum": self._zaehlt_als(n)} for n, s in e["sensoren"].items()
        }

    # ---- Eigene Modi

    @property
    def eigene(self) -> dict[str, dict[str, Any]]:
        """Selbst angelegte Modi in der Reihenfolge, in der sie dazukamen."""
        return {m: k for m, k in self.einstellungen["modi"].items() if ist_eigen(m)}

    @property
    def modi(self) -> list[str]:
        """Alle Modi, die festen zuerst."""
        return [*MODUS_NAME, *self.eigene]

    def ha_zustand(self, modus: str) -> AlarmControlPanelState:
        """Home Assistant kennt nur seine eigenen Zustände."""
        return HA_ZUSTAND[self.eigene[modus]["wie"] if ist_eigen(modus) else modus]

    async def async_modus(self, daten: dict[str, Any]) -> str:
        """Eigenen Modus anlegen oder umbenennen."""
        self.nur_ausgeschaltet()
        daten = dict(daten)
        kennung = daten.pop("id", None)
        try:
            angaben = vol.Schema(EIGENE_ANGABEN)(daten)
        except vol.Invalid as err:
            schluessel = "modus_name" if err.path == ["name"] else "ungueltig"
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key=schluessel) from err
        if kennung is not None and kennung not in self.eigene:
            # Inzwischen auf einem anderen Handy gelöscht
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ungueltig")
        name = angaben["name"].casefold()
        if any(self.modus_name(m).casefold() == name for m in self.modi if m != kennung):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="modus_vergeben")
        if kennung:
            await self.async_aendere({"modi": {kennung: angaben}})
            return kennung
        if len(self.eigene) >= EIGENE_MAX:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="modus_zu_viele")
        kennung, e, wie = f"eigen_{uuid.uuid4().hex[:6]}", self.einstellungen, angaben["wie"]
        zeiten = {k: e["modi"][wie][k] for k in ("gehen", "kommen")}
        await self.async_aendere(
            {
                "modi": {kennung: {**zeiten, **angaben}},
                "sensoren": {
                    n: {"modi": [*s["modi"], kennung]} for n, s in e["sensoren"].items() if wie in s["modi"]
                },
            }
        )
        return kennung

    async def async_modus_weg(self, kennung: str) -> None:
        self.nur_ausgeschaltet()
        if kennung in self.eigene:
            await self.async_aendere({"modi": {kennung: None}})

    # ---- Bewegungsmelder, die als einer zählen

    def _zaehlt_als(self, entitaet: str) -> str:
        """Melder mit gleichem Wert zählen als einer. Ohne eigene Wahl sind das die im selben Raum."""
        return self.einstellungen["sensoren"][entitaet]["raum"] or names.raum(self.hass, entitaet) or entitaet

    def zusammen(self, entitaet: str) -> list[str]:
        """Die anderen Melder, die mit diesem als einer zählen."""
        sensoren = self.einstellungen["sensoren"]
        if sensoren[entitaet]["art"] != "bewegung":
            return []
        als = self._zaehlt_als(entitaet)
        melder = [n for n, s in sensoren.items() if s["art"] == "bewegung"]
        return [n for n in melder if n != entitaet and self._zaehlt_als(n) == als]

    async def async_melder(self, entitaet: str, mit: str, an: bool) -> None:
        """Zwei Melder zusammenfassen oder den zweiten aus der Gruppe nehmen."""
        sensoren = self.einstellungen["sensoren"]
        if entitaet == mit or {sensoren[n]["art"] for n in (entitaet, mit)} != {"bewegung"}:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ungueltig")
        gruppe = [entitaet, *self.zusammen(entitaet)]
        if an:
            gruppen = [list(dict.fromkeys([*gruppe, mit, *self.zusammen(mit)]))]
        elif mit in gruppe:
            gruppen = [[n for n in gruppe if n != mit], [mit]]
        else:
            return
        await self.async_aendere({"sensoren": {n: {"raum": g[0]} for g in gruppen for n in g}})

    # ---- Personen und Codes

    async def async_person(self, daten: dict[str, Any]) -> dict[str, Any]:
        """Person anlegen oder ändern."""
        self.nur_ausgeschaltet()
        code = daten.pop("code", None)
        alt = next((p for p in self.buch["personen"] if p["id"] == daten.get("id")), None)
        if alt is None and "id" in daten:
            # Inzwischen auf einem anderen Handy gelöscht
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ungueltig")
        if alt is None and not code:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="code_fehlt")
        neu = {"id": uuid.uuid4().hex[:8], "an": True, "bis": None, **(alt or {}), **daten}
        if code:
            if not codes.gueltig(code):
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="code_ungueltig"
                )
            if await self.hass.async_add_executor_job(codes.vergeben, self.buch, code, neu["id"]):
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="code_vergeben"
                )
            neu["hash"] = await self.hass.async_add_executor_job(
                codes.pruefsumme, code, self.buch["salz"]
            )
            neu["laenge"], neu["geraet"] = len(code), codes.geraetesumme(code, self.buch["salz"])
        personen = self.buch["personen"]
        if alt:
            personen[personen.index(alt)] = neu
        else:
            personen.append(neu)
        await self._async_sichere()
        self._geaendert()
        self.melde("person", was="neu" if alt is None else "code" if code else "geaendert", name=neu["name"])
        return neu

    async def async_person_weg(self, kennung: str) -> None:
        self.nur_ausgeschaltet()
        weg = [p for p in self.buch["personen"] if p["id"] == kennung]
        self.buch["personen"][:] = [p for p in self.buch["personen"] if p["id"] != kennung]
        await self._async_sichere()
        self._geaendert()
        for p in weg:
            self.melde("person", was="weg", name=p["name"])

    @property
    def _unbegrenzt(self) -> set[str]:
        """Personen, deren Code nicht abläuft."""
        return {p["id"] for p in self.buch["personen"] if p.get("an", True) and not p.get("bis")}

    @property
    def geschuetzt(self) -> bool:
        """Ohne angelegte Person wird nie ein Code verlangt, sonst käme keiner mehr hinein."""
        return bool(self._unbegrenzt)

    def code_noetig(self, wofuer: str) -> bool:
        return self.einstellungen["code"][wofuer] and self.geschuetzt

    # ---- Schutz der Einstellungen in Home Assistant

    def offen(self, anmeldung: str | None) -> bool:
        """Darf diese Anmeldung gerade ändern?"""
        if not self.geschuetzt:
            return True
        bis, person = self._offen.get(anmeldung or "", (0.0, ""))
        return time.time() < bis and person in self._unbegrenzt

    def oeffne(self, anmeldung: str | None, person: str) -> None:
        jetzt = time.time()
        self._offen = {k: v for k, v in self._offen.items() if v[0] > jetzt}
        if anmeldung:
            self._offen[anmeldung] = (jetzt + OFFEN_BLEIBT, person)

    async def async_oeffnen(self, anmeldung: str | None, code: str) -> None:
        """Mit einem Code ohne Ablaufdatum lässt sich eine Weile alles ändern."""
        antwort = await self._async_pruefe(code, unbegrenzt=True)
        if not antwort.person:
            self._abgelehnt(antwort)
        self.oeffne(anmeldung, antwort.person["id"])

    async def _async_pruefe(
        self, code: str | None, *, unbegrenzt: bool = False, pruefer: codes.Pruefer | None = None
    ) -> codes.Antwort:
        # Nacheinander, sonst rutschen viele gleichzeitige Versuche an der Sperre vorbei
        async with self._pruefung:
            antwort = await self.hass.async_add_executor_job(
                partial((pruefer or self.pruefer).pruefe, code, unbegrenzt=unbegrenzt)
            )
        self._sichere_stand()
        return antwort

    def _abgelehnt(self, antwort: codes.Antwort) -> NoReturn:
        if self.pruefer.fehler:
            self._gemeldet("falscher_code", {"anzahl": self.pruefer.fehler})
        if antwort.gesperrt:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="gesperrt",
                translation_placeholders={"sekunden": str(antwort.gesperrt)},
            )
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="falscher_code")

    async def _async_wer(self, code: str | None, wofuer: str) -> str | None:
        if not self.code_noetig(wofuer):
            # Manche Karten schicken immer etwas mit
            antwort = await self._async_pruefe(code, pruefer=self._ungefragt) if code else None
            return antwort.person["name"] if antwort and antwort.person else None
        if not code:
            # Niemand hat geraten, das zählt nicht für die Sperre
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="code_fehlt")
        antwort = await self._async_pruefe(code)
        if antwort.person:
            return antwort.person["name"]
        self._abgelehnt(antwort)

    # ---- Befehle

    async def async_einschalten(
        self,
        modus: str,
        *,
        code: str | None = None,
        geprueft: bool = False,
        wer: str | None = None,
        sofort: bool = False,
        trotzdem: bool = False,
    ) -> Ergebnis:
        if not geprueft:
            wer = await self._async_wer(code, "einschalten") or wer
        self.waechter.sieh_nach()
        e = self.zentrale.einschalten(modus, sofort=sofort, trotzdem=trotzdem, wer=wer)
        self._geaendert()
        return e

    async def async_ausschalten(
        self, *, code: str | None = None, geprueft: bool = False, wer: str | None = None
    ) -> None:
        if not geprueft:
            wer = await self._async_wer(code, "ausschalten") or wer
        self.ausgaben.gefahr_stumm()
        self.zentrale.ausschalten(wer)
        self._geaendert()

    @callback
    def ausloesen(self) -> None:
        self.zentrale.ausloesen()
        self._geaendert()

    # ---- Zustände

    def _beobachte(self) -> None:
        if self._sensoren_ab:
            self._sensoren_ab()
        sauger = self.einstellungen["bewegung"]["saugroboter"]
        akkus = [n for s in sauger for n in names.vom_geraet(self.hass, s, "battery", "battery_charging")]
        alle = {
            *self.einstellungen["sensoren"],
            *self.einstellungen["alarm"]["sirenen"],
            *self.ausgaben.eingeschaltet,
            *sauger,
            *akkus,
            *self.rauchmelder.mit_hauptsystem(),
        }
        self._sensoren_ab = (
            async_track_state_change_event(self.hass, alle, self._sensor_neu) if alle else None
        )

    def _lies_sensoren(self) -> None:
        for n in self.einstellungen["sensoren"]:
            self.zentrale.sensor(n, self.lage(n))
        self._lies_saugroboter()

    def _lies_rauchmelder(self) -> None:
        for n in self.einstellungen["sensoren"]:
            if n.startswith("event."):
                self.zentrale.sensor(n, self.lage(n))

    def _lies_saugroboter(self) -> None:
        self.zentrale.saugt(
            any(self.sauger(n) == "faehrt" for n in self.einstellungen["bewegung"]["saugroboter"])
        )

    def sauger(self, entitaet: str) -> str:
        if self.stumm(entitaet):
            return "unklar"
        return "faehrt" if self.hass.states.get(entitaet).state in _SAUGT else "steht"

    def sauger_genau(self, entitaet: str) -> dict[str, Any]:
        """Was er gerade macht und wie voll der Akku ist, soweit Home Assistant es weiß."""
        z = self.hass.states.get(entitaet)
        akku = self.waechter.batterie(entitaet)
        if akku is None and z:
            akku = z.attributes.get("battery_level")
        was = "unklar" if self.stumm(entitaet) else _SAUGER.get(z.state, "steht")
        if was == "station" and any(
            (s := self.hass.states.get(n)) and s.state == "on"
            for n in names.vom_geraet(self.hass, entitaet, "battery_charging")
        ):
            was = "laedt"
        return {"zustand": was, "akku": 0 if akku is True else akku}

    @callback
    def _sensor_neu(self, event: Event[Any]) -> None:
        n = event.data["entity_id"]
        if n in self.einstellungen["alarm"]["sirenen"] or n in self.ausgaben.eingeschaltet:
            # Nur ob sie erreichbar ist: An und aus schalten darf sie auch jemand von Hand
            staende = [z.state if z else STATE_UNAVAILABLE for z in (event.data["old_state"], event.data["new_state"])]
            if STATE_UNAVAILABLE in staende and staende[0] != staende[1]:
                self._geaendert()
            return
        if n not in self.einstellungen["sensoren"]:
            self._lies_saugroboter()
            self._lies_rauchmelder()
            self._geaendert()
            return
        neu, alt = event.data["new_state"], event.data["old_state"]
        if neu and alt and neu.state == alt.state and not ist_melder(neu):
            return
        self.zentrale.sensor(n, self.lage(n))
        self._lies_rauchmelder()
        self._geaendert()

    def lage(self, entitaet: str) -> str:
        z = self.hass.states.get(entitaet)
        return self.rauchmelder.lage(z) if ist_melder(z) else lage(z.state if z else None)

    def stumm(self, entitaet: str) -> bool:
        z = self.hass.states.get(entitaet)
        # Ein Rauchmelder, der noch nie etwas gemeldet hat, steht auf „unknown“
        return z is None or z.state == STATE_UNAVAILABLE or (z.state == STATE_UNKNOWN and not ist_melder(z))

    # ---- Nach jeder Änderung

    @callback
    def _gemeldet(self, art: str, daten: dict[str, Any]) -> None:
        """Ereignis aus der Alarmlogik."""
        if art == "hinweis" and daten["sensor"] in self.einstellungen["sensoren"]:
            daten = {**daten, "raum": names.raum(self.hass, daten["sensor"])}
        _LOGGER.debug("%s: %s", art, daten)
        self.hass.bus.async_fire(EREIGNIS, {"art": art, **daten})
        self.mitteilungen.ereignis(art, daten)
        for f in list(self._ereignis_zuhoerer):
            f(art, daten)

    def melde(self, art: str, **daten: Any) -> None:
        """Ereignis von außerhalb der Alarmlogik, etwa vom Schloss."""
        self._gemeldet(art, daten)

    @callback
    def _geaendert(self) -> None:
        self._stelle_wecker()
        self.ausgaben.angleichen()
        self.lichter.angleichen()
        self._sichere_stand()
        self._sage_bescheid()

    def bild_da(self) -> None:
        """Ein neues Bild vom Alarm liegt bereit."""
        self._sichere_stand()
        self._sage_bescheid()

    def licht_geschaltet(self) -> None:
        """Nach einem Neustart soll es dort weitergehen."""
        self._sichere_stand()

    def schloss_bewegt(self) -> None:
        """Das Türschloss hat eine neue Lage."""
        self._sage_bescheid()

    def _sage_bescheid(self) -> None:
        for f in list(self._zuhoerer):
            f()

    def _stelle_wecker(self) -> None:
        if self._wecker:
            self._wecker()
            self._wecker = None
        if self.gestartet and (f := self.zentrale.faellig) is not None:
            self._wecker = async_call_later(self.hass, max(0, f - time.time()), self._geweckt)

    @callback
    def _geweckt(self, _jetzt: Any) -> None:
        self._wecker = None
        self.zentrale.tick()
        self._geaendert()

    def _stand_daten(self) -> dict[str, Any]:
        return {
            "zentrale": self.zentrale.stand(),
            "codes": self.pruefer.stand(),
            "ungefragt": self._ungefragt.stand(),
            "ausgaben": self.ausgaben.stand(),
            "lichter": self.lichter.stand(),
            "waechter": self.waechter.stand(),
            "mitteilungen": self.mitteilungen.stand(),
        }

    def _sichere_stand(self) -> None:
        # Vor dem Start stünde sonst ein halb gelesener Stand in der Datei
        if self.gestartet:
            self._stand.async_delay_save(self._stand_daten, 0.5)

    @callback
    def lausche(self, f: Callable[[], None]) -> CALLBACK_TYPE:
        """Bei jeder Änderung Bescheid bekommen."""
        self._zuhoerer.append(f)
        return lambda: self._zuhoerer.remove(f)

    @callback
    def lausche_ereignisse(self, f: Callable[[str, dict[str, Any]], None]) -> CALLBACK_TYPE:
        self._ereignis_zuhoerer.append(f)
        return lambda: self._ereignis_zuhoerer.remove(f)

    async def ruf(self, bereich: str, dienst: str, daten: dict[str, Any]) -> None:
        """Eine Aktion aufrufen. Was dabei schiefgeht, darf den Alarm nicht aufhalten."""
        try:
            await self.hass.services.async_call(bereich, dienst, daten, blocking=True)
        except Exception:  # noqa: BLE001
            _LOGGER.exception("%s.%s ist fehlgeschlagen", bereich, dienst)

    def modus_name(self, modus: str | None) -> str:
        if eigener := self.eigene.get(modus or ""):
            return eigener["name"]
        return MODUS_NAME.get(modus or "", "Alarm")

    def minuten(self) -> int:
        """Ortszeit in Minuten seit Mitternacht."""
        j = dt_util.now()
        return j.hour * 60 + j.minute

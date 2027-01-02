"""Verbindung zu einem Sentry-Gerät.

Das Gerät spricht das Protokoll von ESPHome. Home Assistant braucht dafür keinen Eintrag bei ESPHome, die Integration
verbindet sich selbst. Aktionen und Antworten stehen in link.cpp in der Firmware.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable
import gzip
import json
import logging
import time
from typing import TYPE_CHECKING, Any

from aioesphomeapi import (
    APIClient,
    APIConnectionError,
    EntityInfo,
    EntityState,
    HomeassistantServiceCall,
    InvalidEncryptionKeyAPIError,
    ReconnectLogic,
    RequiresEncryptionAPIError,
    UserService,
)
from yarl import URL

from homeassistant.components import zeroconf
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.loader import async_get_loaded_integration

from . import api, foreign
from .const import ANLAGE, ANLAGE_NEU, DOMAIN, FIRMWARE_EIGENE, FIRMWARE_MIN
from .core import ALARM, AUS, GEHT, KOMMT, MODI

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .hub import Anlage

_LOGGER = logging.getLogger(__name__)

API_PORT = 6053
STUECK = 4000
# Mehr passt am Gerät nicht in eine Zahl und sagt auch niemandem etwas
_LANGE = 604_800_000
_ZUSTAND = {AUS: "disarmed", GEHT: "arming", KOMMT: "pending", ALARM: "triggered"}


def verbindung(hass: HomeAssistant, daten: dict[str, Any]) -> APIClient:
    return APIClient(
        # Gespeichert ist die Adresse der Einstellungsseite, bei Bedarf mit Port
        URL(f"http://{daten['host']}").host or "",
        daten.get("api_port", API_PORT),
        client_info="Sentry Alarm",
        noise_psk=daten["psk"],
        timezone=hass.config.time_zone,
    )


class Geraet:
    """Ein gekoppeltes Sentry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
        self.hass = hass
        self.entry = entry
        self.client: APIClient | None = None
        self.dienst: UserService | None = None
        self.verbunden = False
        self.version = ""
        self.dinge: dict[int, EntityInfo] = {}
        self.zustaende: dict[tuple[type, int], EntityState] = {}
        self._logik: ReconnectLogic | None = None
        self._ab: list[CALLBACK_TYPE] = []
        self._anlage_ab: CALLBACK_TYPE | None = None
        self._zuhoerer: list[Callable[[], None]] = []
        self._neue_dinge: list[Callable[[list[EntityInfo]], None]] = []
        self._zustand_zuhoerer: dict[int, Callable[[EntityState], None]] = {}
        self._letzter: dict[str, Any] = {}
        self._reihe = asyncio.Lock()

    @property
    def mac(self) -> str:
        return self.entry.data["mac"]

    @property
    def name(self) -> str:
        return self.entry.title

    # ---- Verbindung

    async def async_start(self) -> None:
        self.client = verbindung(self.hass, dict(self.entry.data))
        self._logik = ReconnectLogic(
            client=self.client,
            on_connect=self._verbunden,
            on_disconnect=self._getrennt,
            on_connect_error=self._fehler,
            zeroconf_instance=await zeroconf.async_get_instance(self.hass),
            name=f"sentry-{self.mac[-6:]}",
        )
        self.beobachte()
        await self._logik.start()

    async def async_stop(self) -> None:
        self.beende_beobachten()
        if self._logik:
            await self._logik.stop()
        if self.client:
            await self.client.disconnect(force=True)
        self.verbunden = False

    async def _verbunden(self) -> None:
        assert self.client
        try:
            info, dinge, dienste = await self.client.device_info_and_list_entities()
            self.version = info.project_version or ""
            self.dienst = next((d for d in dienste if d.name == "sentry"), None)
            self.dinge = {d.key: d for d in dinge}
            self.verbunden = True
            self._merke_version()
            for neue in self._neue_dinge:
                neue(dinge)
            self.client.subscribe_states(self._zustand)
            self.client.subscribe_service_calls(self.ruf)
            self.client.subscribe_home_assistant_states(lambda *_: None, lambda *_: None)
        except APIConnectionError:
            _LOGGER.debug("Verbindung gleich wieder weg", exc_info=True)
            await self.client.disconnect(force=True)
            return
        self._letzter = {}
        self._sage_bescheid()
        self.sende()

    def _merke_version(self) -> None:
        """Nach einem Update steht sonst bis zum nächsten Neustart die alte Firmware beim Gerät."""
        reg = dr.async_get(self.hass)
        if g := reg.async_get_device_by_identifier((DOMAIN, self.mac), self.entry.entry_id):
            reg.async_update_device(g.id, sw_version=self.version or None)

    async def _getrennt(self, _erwartet: bool) -> None:
        self.verbunden = False
        self._sage_bescheid()

    async def _fehler(self, err: Exception) -> None:
        if isinstance(err, (InvalidEncryptionKeyAPIError, RequiresEncryptionAPIError)):
            # Zurückgesetzt oder am Gerät getrennt: Es kennt den Schlüssel nicht mehr
            if self._logik:
                self.hass.async_create_task(self._logik.stop())
            self.entry.async_start_reauth(self.hass)

    @callback
    def _zustand(self, z: EntityState) -> None:
        self.zustaende[type(z), z.key] = z
        if f := self._zustand_zuhoerer.get(z.key):
            f(z)

    def _sage_bescheid(self) -> None:
        for f in list(self._zuhoerer):
            f()

    @callback
    def lausche(self, f: Callable[[], None]) -> CALLBACK_TYPE:
        self._zuhoerer.append(f)
        return lambda: self._zuhoerer.remove(f)

    @callback
    def lausche_zustand(self, key: int, f: Callable[[EntityState], None]) -> CALLBACK_TYPE:
        self._zustand_zuhoerer[key] = f
        return lambda: self._zustand_zuhoerer.pop(key, None)  # type: ignore[func-returns-value]

    @callback
    def bei_neuen_dingen(self, f: Callable[[list[EntityInfo]], None]) -> None:
        self._neue_dinge.append(f)
        if self.dinge:
            f(list(self.dinge.values()))

    # ---- Anlage

    @property
    def anlage(self) -> Anlage | None:
        return self.hass.data.get(ANLAGE)

    @property
    def fremd(self) -> dict[str, Any] | None:
        """Zeigt es eine andere Alarmanlage?"""
        o = dict(self.entry.options)
        return o if o.get("alarm") else None

    @callback
    def beobachte(self) -> None:
        if f := self.fremd:
            self._ab.append(foreign.beobachte(self.hass, f, self.sende))
        self._ab.append(async_dispatcher_connect(self.hass, ANLAGE_NEU, self._anlage_neu))
        self._anlage_neu()

    @callback
    def beende_beobachten(self) -> None:
        for ab in self._ab:
            ab()
        self._ab.clear()
        if self._anlage_ab:
            self._anlage_ab()
            self._anlage_ab = None

    @callback
    def _anlage_neu(self) -> None:
        if self._anlage_ab:
            self._anlage_ab()
            self._anlage_ab = None
        if self.anlage:
            self._anlage_ab = self.anlage.lausche(self.sende)
        self.sende()

    def _stand(self) -> dict[str, Any] | None:
        if f := self.fremd:
            return foreign.stand(self.hass, f)
        a = self.anlage
        if not a or not a.gestartet:
            return None
        z = api.zustand(a)
        eigene = z["eigene"] if self.version and not api.braucht(self.version, FIRMWARE_EIGENE) else {}
        return {
            "zustand": _ZUSTAND.get(z["zustand"]) or a.ha_zustand(z["modus"]).value,
            # Bei eigenen Modi steht im Zustand nur der ähnliche
            "modus": (z["modus"] or "") if z["modus"] in eigene else "",
            "eigene": [{"id": m, **k} for m, k in eigene.items()],
            "modi": [m for m in z["modi"] if m in MODI or m in eigene],
            "seit": min(_LANGE, max(0, int((time.time() - z["seit"]) * 1000))),
            "dauer": z["dauer"] if z["zustand"] in (GEHT, KOMMT) else 0,
            "ausloeser": z["ausloeser"][0] if z["ausloeser"] else "",
            "wer": "" if z["wer"] in (None, self.name) else z["wer"],
            "schloss": a.schloss.anzeige(),
            "stoerungen": [
                {"art": art, "name": api.names.name(self.hass, n)} for n, art in a.waechter.stoerungen.items()
            ],
            "mit_offen": any(s["art"] in ("fenster", "tuer", "sonstige") for s in a.einstellungen["sensoren"].values()),
            "mit_bewegung": any(s["art"] == "bewegung" for s in a.einstellungen["sensoren"].values()),
            **{k: z[k] for k in ("fenster", "tueren", "unklar", "bewegung", "bewegung_unklar", "gefahren")},
        }

    @property
    def eingeschaltet(self) -> bool:
        """Ist die angezeigte Alarmanlage eingeschaltet?"""
        return (self._stand() or {}).get("zustand", "disarmed") not in ("disarmed", "unavailable", "unknown")

    def _personen(self) -> dict[str, Any]:
        a = self.anlage
        if self.fremd or not a:
            return {"salz": "", "personen": []}
        return {
            "salz": a.buch["salz"],
            "personen": [
                {
                    "id": p["id"],
                    "name": p["name"],
                    "laenge": p["laenge"],
                    "summe": p["geraet"],
                    "bis": int(p.get("bis") or 0),
                }
                for p in a.buch["personen"]
                if p.get("an", True) and p.get("geraet")
            ],
        }

    def _version(self) -> dict[str, str]:
        """Das Gerät vergleicht selbst, ob es zu dieser Version passt."""
        return {"version": str(async_get_loaded_integration(self.hass, DOMAIN).version), "firmware": FIRMWARE_MIN}

    @callback
    def sende(self, *, immer: bool = False, abgelehnt: bool = False) -> None:
        """Dem Gerät schicken, was sich geändert hat."""
        if not self.verbunden or (stand := self._stand()) is None:
            return
        vergleich = {k: v for k, v in stand.items() if k != "seit"}
        if a := self.anlage:
            # Zweimal derselbe Zustand hintereinander ist trotzdem neu
            vergleich["beginn"] = a.zentrale.seit
        for was, wert, merke in (
            ("version", v := self._version(), v),
            ("personen", p := self._personen(), p),
            ("stand", stand, vergleich),
        ):
            if immer or (abgelehnt and was == "stand") or self._letzter.get(was) != merke:
                self._letzter[was] = merke
                self.hass.async_create_task(
                    self._sage(was, json.dumps({**wert, "abgelehnt": True} if abgelehnt and was == "stand" else wert))
                )

    async def _sage(self, was: str, wert: str = "") -> None:
        if not self.client or not self.dienst or not self.verbunden:
            return
        try:
            async with self._reihe:
                await self.client.execute_service(self.dienst, {"was": was, "wert": wert})
        except APIConnectionError:
            _LOGGER.debug("%s kam nicht an", was)

    # ---- Vom Gerät

    @callback
    def ruf(self, ruf: HomeassistantServiceCall) -> None:
        if ruf.is_event and ruf.service == "esphome.sentry":
            d = ruf.data
            self.hass.async_create_task(self._ereignis(d.get("aktion", ""), int(d.get("anzahl") or 0), d.get("wert", "")))

    async def _ereignis(self, aktion: str, anzahl: int, wert: str) -> None:
        if aktion == "daten":
            self.sende(immer=True)
            return
        if aktion == "einstellungen":
            await self._einstellungen(anzahl, wert)
            return
        a = self.anlage
        if aktion == "falscher_code":
            if a:
                a.melde("falscher_code", anzahl=anzahl)
            return
        if aktion == "gefahr_ok":
            if a:
                a.ausgaben.gefahr_stumm()
                a.ausgaben.angleichen()
            return
        modus = aktion.removeprefix("scharf_")
        if aktion != "ausschalten" and (modus == aktion or modus not in (a.modi if a else MODI)):
            return
        if f := self.fremd:
            if not await foreign.schalte(self.hass, f, None if aktion == "ausschalten" else modus):
                self.sende(abgelehnt=True)
            return
        if not a:
            return
        if aktion == "ausschalten":
            if wert == "gast":
                wer = "Gast"
            elif wert:
                # Den Code hat das Gerät geprüft. Wurde die Person inzwischen gelöscht, gilt er nicht mehr
                p = next((p for p in a.buch["personen"] if p["id"] == wert and p.get("an", True)), None)
                if p is None or (p.get("bis") and p["bis"] <= time.time()):
                    self.sende(immer=True)
                    return
                wer = p["name"]
            else:
                wer = self.name
            await a.async_ausschalten(geprueft=True, wer=wer)
        elif not (await a.async_einschalten(modus, geprueft=True, wer=self.name)).ok:
            self.sende(abgelehnt=True)

    async def _einstellungen(self, nr: int, wert: str) -> None:
        """Die Einstellungsseite am Gerät. Den eigenen Code und den Zustand hat das Gerät geprüft."""
        antwort: dict[str, Any]
        try:
            frage = json.loads(wert)
            if (a := self.anlage) is None:
                antwort = {"fehler": "Sentry Alarm ist noch nicht gestartet."}
            else:
                ergebnis = {}
                if frage["was"] != "daten":
                    ergebnis = await api.async_befehl(a, frage["was"], frage.get("daten") or {})
                antwort = {"antwort": ergebnis, "daten": await api.async_daten(a)}
        except HomeAssistantError as err:
            antwort = {"fehler": str(err)}
        except (ValueError, KeyError, TypeError):
            antwort = {"fehler": "Diese Eingabe ist ungültig."}
        text = base64.b64encode(gzip.compress(json.dumps(antwort, ensure_ascii=False).encode())).decode()
        for ab in range(0, len(text), STUECK):
            await self._sage("antwort", f"{nr} {ab} {len(text)} {text[ab : ab + STUECK]}")


async def async_trenne(hass: HomeAssistant, daten: dict[str, Any]) -> None:
    """Beim Löschen des Eintrags: Das Gerät soll sich wieder koppeln lassen."""
    client = verbindung(hass, daten)
    try:
        async with asyncio.timeout(8):
            await client.connect(login=True)
            _, dienste = await client.list_entities_services()
            if dienst := next((d for d in dienste if d.name == "sentry"), None):
                await client.execute_service(dienst, {"was": "trennen", "wert": ""})
                # Sonst ist die Verbindung zu, bevor es ankommt
                await asyncio.sleep(0.3)
    except (APIConnectionError, TimeoutError):
        _LOGGER.warning("Sentry war nicht erreichbar und bleibt gekoppelt. Trennen geht auch auf seiner Einstellungsseite")
    finally:
        await client.disconnect(force=True)

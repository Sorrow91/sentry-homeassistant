"""Einrichten in Home Assistant: die Alarmanlage selbst und jedes Sentry-Gerät."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from aiohttp import ClientError
import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_IMPORT,
    SOURCE_REAUTH,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er, selector as s
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from . import api
from .const import ANLAGE, DOMAIN, MODUS_NAME
from .migrate import async_abloesen
from .pairing import Abgelehnt, Kopplung

NACHFRAGEN = 1.0
_ART_NAME = {
    "fenster": "Fenster",
    "tuer": "Tür",
    "bewegung": "Bewegung",
    "rauch": "Rauch",
    "wasser": "Wasser",
    "gas": "Gas",
    "manipulation": "Manipulation",
    "sonstige": "Sonstiges",
}


class SentryAlarmFlow(ConfigFlow, domain=DOMAIN):
    """Die Alarmanlage gibt es einmal, Geräte beliebig viele."""

    VERSION = 1

    def __init__(self) -> None:
        self._host = ""
        self._mac = ""
        self._kopplung: Kopplung | None = None
        self._aufgabe: asyncio.Task[None] | None = None
        self._grund = ""
        # Am Gerät schon gekoppelt, hier aber noch ohne Eintrag
        self._offen: dict[str, Any] | None = None
        self._optionen: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry[Any]) -> OptionsFlow:
        return GeraetOptionen()

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: ConfigEntry[Any]) -> bool:
        return config_entry.data.get("art") == "geraet"

    # ---- Alarmanlage

    async def async_step_user(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Von Hand hinzugefügt: erst die Alarmanlage, auch ohne Gerät, danach Geräte."""
        if eingabe is None and self._anlage_da():
            return await self.async_step_adresse()
        await self.async_set_unique_id("anlage")
        self._abort_if_unique_id_configured()
        if eingabe is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Sentry Alarm", data={})

    async def async_step_import(self, daten: dict[str, Any]) -> ConfigFlowResult:
        """Von hier selbst angelegt."""
        await self.async_set_unique_id(daten["mac"] if daten else "anlage")
        self._abort_if_unique_id_configured()
        optionen = daten.pop("optionen", {})
        return self.async_create_entry(title="Sentry" if daten else "Sentry Alarm", data=daten, options=optionen)

    def _anlage_da(self) -> bool:
        return any(e.unique_id == "anlage" for e in self._async_current_entries(include_ignore=False))

    # ---- Gerät finden

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        ip = discovery_info.ip_address
        self._host = f"[{ip}]" if ip.version == 6 else str(ip)
        if discovery_info.port not in (None, 80):
            self._host += f":{discovery_info.port}"
        self._mac = str(discovery_info.properties.get("mac", "")).lower()
        if len(self._mac) != 12:
            return self.async_abort(reason="nicht_erreichbar")
        await self.async_set_unique_id(self._mac)
        self._abort_if_unique_id_configured(updates={"host": self._host})
        # Was im WLAN gemeldet wird, stammt vom letzten Start
        if fehler := await self._async_auskunft():
            return self.async_abort(reason=fehler)
        self.context["title_placeholders"] = {"name": "Sentry"}
        return await self.async_step_gefunden()

    async def async_step_gefunden(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        if eingabe is None:
            return self.async_show_form(step_id="gefunden")
        return await self.async_step_koppeln()

    async def async_step_adresse(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if eingabe is not None:
            self._host = eingabe["host"].strip().removeprefix("http://").rstrip("/")
            if grund := await self._async_auskunft():
                fehler["base"] = grund
            else:
                await self.async_set_unique_id(self._mac, raise_on_progress=False)
                self._abort_if_unique_id_configured()
                return await self.async_step_koppeln()
        return self.async_show_form(
            step_id="adresse",
            data_schema=vol.Schema({vol.Required("host", default=self._host): str}),
            errors=fehler,
        )

    async def _async_frage(self, text: str | None = None) -> dict[str, Any]:
        """Beim Gerät nachfragen, ohne Text nur, wer es ist."""
        sitzung, adresse = async_get_clientsession(self.hass), f"http://{self._host}/koppeln"
        try:
            async with asyncio.timeout(10):
                if text is None:
                    r = await sitzung.get(adresse)
                else:
                    r = await sitzung.post(adresse, data={"koppeln": text})
                antwort = await r.json(content_type=None)
        except (ClientError, TimeoutError, ValueError) as err:
            raise Abgelehnt("nicht_erreichbar") from err
        if not isinstance(antwort, dict):
            raise Abgelehnt("nicht_erreichbar")
        return antwort

    async def _async_auskunft(self) -> str | None:
        try:
            d = await self._async_frage()
        except Abgelehnt as err:
            return err.grund
        self._mac = str(d.get("mac", "")).lower()
        if len(self._mac) != 12:
            return "nicht_erreichbar"
        return "gekoppelt" if d.get("gekoppelt") else None

    # ---- Koppeln

    async def async_step_koppeln(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Beide zeigen dieselbe Zahl, dann wird am Display auf „Verbinden“ getippt."""
        if self._aufgabe is None:
            self._kopplung = Kopplung(self._async_frage)
            try:
                await self._kopplung.async_start()
            except Abgelehnt as err:
                self._grund = err.grund
                return await self.async_step_nochmal()
            self._aufgabe = self.hass.async_create_task(self._async_warte())
        assert self._kopplung
        if not self._aufgabe.done():
            return self.async_show_progress(
                step_id="koppeln",
                progress_action="koppeln",
                description_placeholders={"zahl": str(self._kopplung.zahl)},
                progress_task=self._aufgabe,
            )
        aufgabe, self._aufgabe = self._aufgabe, None
        try:
            aufgabe.result()
        except Abgelehnt as err:
            self._grund = err.grund
            return self.async_show_progress_done(next_step_id="nochmal")
        return self.async_show_progress_done(next_step_id="weiter")

    async def _async_warte(self) -> None:
        assert self._kopplung
        aussetzer = 0
        while True:
            try:
                if await self._kopplung.async_fertig():
                    break
                aussetzer = 0
            except Abgelehnt as err:
                # Das WLAN darf zwischendurch kurz weg sein
                aussetzer += 1
                if err.grund != "nicht_erreichbar" or aussetzer > 5:
                    raise
            await asyncio.sleep(NACHFRAGEN)
        self._offen = {"art": "geraet", "host": self._host, "mac": self._mac, "psk": self._kopplung.psk}

    async def async_step_nochmal(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        if eingabe is None:
            return self.async_show_form(step_id="nochmal", errors={"base": self._grund})
        return await self.async_step_koppeln()

    async def async_step_weiter(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Gekoppelt. Was jetzt noch fehlt, hängt davon ab, was es schon gibt."""
        assert self._offen
        if self.source == SOURCE_REAUTH:
            daten, self._offen = self._offen, None
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data_updates=daten, reason="neu_gekoppelt"
            )
        if alt := await async_abloesen(self.hass, self._mac):
            self._optionen = OPTIONEN({k: w for k, w in alt.items() if k in OPTIONEN.schema and w not in (None, "")})
        if not self._anlage_da():
            await self.hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_IMPORT}, data={})
        a = self.hass.data.get(ANLAGE)
        if self._optionen or a is None or a.einstellungen["sensoren"] or not api.auswahl_sensoren(a):
            return self._fertig()
        return await self.async_step_sensoren()

    async def async_step_sensoren(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        a = self.hass.data[ANLAGE]
        if eingabe is not None:
            await api.async_sensoren_neu(a, eingabe["sensoren"])
            return self._fertig()
        gefunden = api.auswahl_sensoren(a)
        wahl = s.SelectSelector(
            s.SelectSelectorConfig(
                options=[
                    s.SelectOptionDict(value=x["id"], label=f"{x['name']} ({_ART_NAME[x['art']]})") for x in gefunden
                ],
                multiple=True,
                mode=s.SelectSelectorMode.LIST,
            )
        )
        return self.async_show_form(
            step_id="sensoren",
            data_schema=vol.Schema({vol.Optional("sensoren", default=[x["id"] for x in gefunden]): wahl}),
        )

    def _fertig(self) -> ConfigFlowResult:
        assert self._offen
        daten, self._offen = self._offen, None
        return self.async_create_entry(title="Sentry", data=daten, options=self._optionen)

    # ---- Schlüssel gilt nicht mehr

    async def async_step_reauth(self, daten: Mapping[str, Any]) -> ConfigFlowResult:
        self._host, self._mac = daten["host"], daten["mac"]
        return await self.async_step_neu()

    async def async_step_neu(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        if eingabe is None:
            return self.async_show_form(step_id="neu")
        return await self.async_step_koppeln()

    @callback
    def async_remove(self) -> None:
        """Wer nach dem Koppeln das Fenster schließt, soll kein Gerät ohne Eintrag haben."""
        if self._aufgabe and not self._aufgabe.done():
            self._aufgabe.cancel()
        if self._offen is None or self.source == SOURCE_REAUTH:
            return
        daten, self._offen = {**self._offen, "optionen": self._optionen}, None
        self.hass.async_create_task(
            self.hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_IMPORT}, data=daten)
        )


def _entitaeten(*klassen: str) -> s.EntitySelector:
    return s.EntitySelector(
        s.EntitySelectorConfig(
            filter=s.EntityFilterSelectorConfig(domain="binary_sensor", device_class=list(klassen)),
            multiple=True,
            reorder=True,
        )
    )


_ZEIT = s.NumberSelector(
    s.NumberSelectorConfig(min=0, max=240, unit_of_measurement="s", mode=s.NumberSelectorMode.BOX)
)
_FREMD: dict[Any, Any] = {
    vol.Optional("fenster", default=list): _entitaeten("window", "door", "opening", "garage_door"),
    vol.Optional("tueren", default=list): _entitaeten("door", "opening", "window", "garage_door"),
    vol.Optional("bewegung", default=list): _entitaeten("motion", "occupancy", "presence", "moving"),
    vol.Optional("modi", default=list): s.SelectSelector(
        s.SelectSelectorConfig(
            options=[s.SelectOptionDict(value=k, label=v) for k, v in MODUS_NAME.items()],
            multiple=True,
            mode=s.SelectSelectorMode.LIST,
        )
    ),
    vol.Optional("zeit_gehen", default=0): _ZEIT,
    vol.Optional("zeit_kommen", default=0): _ZEIT,
    vol.Optional("code", default=""): s.TextSelector(s.TextSelectorConfig(type=s.TextSelectorType.PASSWORD)),
}
_ALARM = s.EntitySelector(s.EntitySelectorConfig(domain="alarm_control_panel"))
OPTIONEN = vol.Schema({vol.Required("alarm"): _ALARM, **_FREMD})


class GeraetOptionen(OptionsFlow):
    """Welche Alarmanlage zeigt das Gerät?"""

    _alarm = ""

    async def async_step_init(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        eigene = er.async_get(self.hass).async_get_entity_id("alarm_control_panel", DOMAIN, f"{DOMAIN}_alarm")
        if eingabe is not None:
            self._alarm = eingabe["alarm"]
            if self._alarm == eigene:
                return self.async_create_entry(data={})
            return await self.async_step_fremd()
        jetzt = self.config_entry.options.get("alarm") or eigene or vol.UNDEFINED
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema({vol.Required("alarm", default=jetzt): _ALARM})
        )

    async def async_step_fremd(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        if eingabe is not None:
            return self.async_create_entry(data=OPTIONEN({"alarm": self._alarm, **eingabe}))
        return self.async_show_form(
            step_id="fremd",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(_FREMD), self.config_entry.options),
        )

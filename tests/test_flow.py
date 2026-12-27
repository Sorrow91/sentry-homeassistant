"""Koppeln in Home Assistant, vom Fund im WLAN bis zum fertigen Eintrag."""

import asyncio
from ipaddress import ip_address
import json

from aiohttp import web
import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from homeassistant.util.yaml import load_yaml
from test_hub import KUECHE, h  # noqa: F401
from test_pairing import Geraet as Rechner

from custom_components.sentry_alarm import config_flow, device

MAC = "aabbccddeeff"


class AmNetz(Rechner):
    """Beantwortet /koppeln wie web.cpp."""

    gekoppelt = 0

    async def los(self) -> int:
        app = web.Application()
        app.router.add_get("/koppeln", self._auskunft)
        app.router.add_post("/koppeln", self._koppeln)
        self.laeufer = web.AppRunner(app)
        await self.laeufer.setup()
        seite = web.TCPSite(self.laeufer, "127.0.0.1", 0)
        await seite.start()
        return seite._server.sockets[0].getsockname()[1]

    async def _auskunft(self, _r):
        return web.json_response({"name": "sentry", "mac": MAC, "version": "2.0.0", "gekoppelt": self.gekoppelt})

    async def _koppeln(self, r):
        return web.json_response(await self.frage((await r.post())["koppeln"]))


@pytest.fixture
async def netz(monkeypatch):
    monkeypatch.setattr(config_flow, "NACHFRAGEN", 0.02)
    gestartet = []

    async def start(self) -> None:
        gestartet.append(dict(self.entry.data))

    monkeypatch.setattr(device.Geraet, "async_start", start)
    n = AmNetz()
    n.port, n.gestartet = await n.los(), gestartet
    yield n
    await n.laeufer.cleanup()


def fund(port: int, host: str = "127.0.0.1") -> ZeroconfServiceInfo:
    return ZeroconfServiceInfo(
        ip_address=ip_address(host),
        ip_addresses=[ip_address(host)],
        port=port,
        hostname="sentry-ddeeff.local.",
        type="_sentry._tcp.local.",
        name="sentry-ddeeff._sentry._tcp.local.",
        properties={"mac": MAC, "version": "2.0.0"},
    )


async def bis_zur_zahl(hass, netz):
    f = hass.config_entries.flow
    r = await f.async_init("sentry_alarm", context={"source": "zeroconf"}, data=fund(netz.port))
    assert (r["type"], r["step_id"]) == ("form", "gefunden"), r
    r = await f.async_configure(r["flow_id"], {})
    assert (r["type"], r["step_id"]) == ("progress", "koppeln"), r
    assert r["description_placeholders"]["zahl"] == str(netz.zahl)
    return r


async def warte(hass, r, schritt):
    f = hass.config_entries.flow
    for _ in range(100):
        await asyncio.sleep(0.03)
        r = await f.async_configure(r["flow_id"])
        if r["type"] != "progress":
            break
    assert r.get("step_id") == schritt or r["type"] == schritt, r
    return r


def geraete(hass):
    return [e for e in hass.config_entries.async_entries("sentry_alarm") if e.data.get("art") == "geraet"]


async def test_gefunden_gekoppelt_sensoren_gewaehlt(hass, netz) -> None:
    hass.states.async_set(KUECHE, "off", {"device_class": "window", "friendly_name": "Küche"})
    hass.states.async_set("binary_sensor.licht", "off", {"device_class": "light"})
    r = await bis_zur_zahl(hass, netz)
    netz.antwort = "ja"
    r = await warte(hass, r, "sensoren")
    # Die Anlage ist dafür schon da, auch wenn vorher niemand etwas eingerichtet hat
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"sensoren": [KUECHE]})
    assert r["type"] == "create_entry", r
    await hass.async_block_till_done()
    assert hass.data[device.ANLAGE].einstellungen["sensoren"][KUECHE]["art"] == "fenster"
    e = geraete(hass)[0]
    assert (e.title, e.unique_id, e.data["host"], e.data["mac"]) == ("Sentry", MAC, f"127.0.0.1:{netz.port}", MAC)
    assert netz.gestartet[0]["psk"]
    # Neue Adresse vom Router: kein zweites Gerät, nur die Adresse ändert sich
    r = await hass.config_entries.flow.async_init(
        "sentry_alarm", context={"source": "zeroconf"}, data=fund(80, "127.0.0.2")
    )
    assert r["reason"] == "already_configured"
    assert geraete(hass)[0].data["host"] == "127.0.0.2"


async def test_fenster_mittendrin_geschlossen(hass, netz) -> None:
    """Das Gerät ist da schon gekoppelt, der Eintrag muss trotzdem entstehen."""
    hass.states.async_set(KUECHE, "off", {"device_class": "window"})
    r = await bis_zur_zahl(hass, netz)
    netz.antwort = "ja"
    r = await warte(hass, r, "sensoren")
    hass.config_entries.flow.async_abort(r["flow_id"])
    await hass.async_block_till_done()
    assert len(geraete(hass)) == 1


async def test_am_display_abgebrochen_dann_noch_einmal(hass, netz) -> None:
    r = await bis_zur_zahl(hass, netz)
    netz.antwort = "nein"
    r = await warte(hass, r, "nochmal")
    assert r["errors"] == {"base": "abgebrochen"}
    assert not geraete(hass)
    netz.antwort = "wartet"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["step_id"] == "koppeln"
    hass.config_entries.flow.async_abort(r["flow_id"])


async def test_schon_gekoppelt_wird_nicht_angeboten(hass, netz) -> None:
    netz.gekoppelt = 1
    r = await hass.config_entries.flow.async_init(
        "sentry_alarm", context={"source": "zeroconf"}, data=fund(netz.port)
    )
    assert (r["type"], r["reason"]) == ("abort", "gekoppelt")


async def test_von_hand_mit_adresse(h, netz) -> None:
    f = h.hass.config_entries.flow
    r = await f.async_init("sentry_alarm", context={"source": "user"})
    assert r["step_id"] == "adresse"
    r = await f.async_configure(r["flow_id"], {"host": "127.0.0.1:1"})
    assert r["errors"] == {"base": "nicht_erreichbar"}
    r = await f.async_configure(r["flow_id"], {"host": f"127.0.0.1:{netz.port}"})
    assert r["step_id"] == "koppeln", r
    netz.antwort = "ja"
    # Sensoren sind schon gewählt, also gleich fertig
    await warte(h.hass, r, "create_entry")
    await h.hass.async_block_till_done()
    assert len(geraete(h.hass)) == 1


async def test_neuer_schluessel_nach_dem_zuruecksetzen(h, netz) -> None:
    f = h.hass.config_entries.flow
    r = await f.async_init("sentry_alarm", context={"source": "user"})
    r = await f.async_configure(r["flow_id"], {"host": f"127.0.0.1:{netz.port}"})
    netz.antwort = "ja"
    await warte(h.hass, r, "create_entry")
    await h.hass.async_block_till_done()
    e = geraete(h.hass)[0]
    alt, netz.antwort = e.data["psk"], "wartet"
    e.async_start_reauth(h.hass)
    await h.hass.async_block_till_done()
    r = f.async_progress()[0]
    r = await f.async_configure(r["flow_id"], {})
    netz.antwort = "ja"
    r = await warte(h.hass, r, "abort")
    await h.hass.async_block_till_done()
    assert r["reason"] == "neu_gekoppelt"
    assert len(geraete(h.hass)) == 1
    assert geraete(h.hass)[0].data["psk"] != alt


async def test_andere_alarmanlage_waehlen(h, netz) -> None:
    f = h.hass.config_entries.flow
    r = await f.async_init("sentry_alarm", context={"source": "user"})
    r = await f.async_configure(r["flow_id"], {"host": f"127.0.0.1:{netz.port}"})
    netz.antwort = "ja"
    await warte(h.hass, r, "create_entry")
    await h.hass.async_block_till_done()
    e, o = geraete(h.hass)[0], h.hass.config_entries.options
    h.hass.states.async_set("alarm_control_panel.fremd", "disarmed")
    r = await o.async_init(e.entry_id)
    r = await o.async_configure(r["flow_id"], {"alarm": "alarm_control_panel.fremd"})
    assert r["step_id"] == "fremd"
    r = await o.async_configure(r["flow_id"], {"fenster": [KUECHE], "modi": ["nacht"]})
    assert r["type"] == "create_entry", r
    assert (e.options["alarm"], e.options["fenster"], e.options["code"]) == ("alarm_control_panel.fremd", [KUECHE], "")
    r = await o.async_init(e.entry_id)
    r = await o.async_configure(r["flow_id"], {"alarm": "alarm_control_panel.sentry_alarm_alarm"})
    assert r["type"] == "create_entry"
    assert not e.options.get("alarm")


async def test_vorlage_und_esphome_eintrag_werden_abgeloest(h, netz) -> None:
    """Wer die Vorlage benutzt, sieht danach dieselbe Alarmanlage wie vorher."""
    from types import MappingProxyType

    from homeassistant.config_entries import ConfigEntry, ConfigEntryDisabler
    from homeassistant.helpers.json import json_bytes_sorted
    from homeassistant.util.json import json_loads

    alt = ConfigEntry(
        version=1, minor_version=1, domain="esphome", title="Sentry", data={}, options={}, source="user",
        unique_id="aa:bb:cc:dd:ee:ff", discovery_keys=MappingProxyType({}), subentries_data=(),
        disabled_by=ConfigEntryDisabler.USER,
    )
    await h.hass.config_entries.async_add(alt)
    g = dr.async_get(h.hass).async_get_or_create(
        config_entry_id=alt.entry_id, connections={("mac", "aa:bb:cc:dd:ee:ff")}, name="Sentry"
    )
    pfad = h.hass.config.path("automations.yaml")
    eigene = {"id": "1", "alias": "Meine", "triggers": [], "actions": []}
    vorlage = {
        "id": "2",
        "alias": "Sentry",
        "use_blueprint": {
            "path": "esphome/sentry.yaml",
            "input": {"sentry": g.id, "alarm": "alarm_control_panel.fremd", "tueren": [KUECHE], "modi": ["nacht"]},
        },
    }
    with open(pfad, "w") as f:  # noqa: ASYNC230
        json.dump([eigene, vorlage], f)
    f = h.hass.config_entries.flow
    r = await f.async_init("sentry_alarm", context={"source": "user"})
    r = await f.async_configure(r["flow_id"], {"host": f"127.0.0.1:{netz.port}"})
    netz.antwort = "ja"
    await warte(h.hass, r, "create_entry")
    await h.hass.async_block_till_done()
    assert not h.hass.config_entries.async_entries("esphome")
    assert load_yaml(pfad) == [eigene]
    o = geraete(h.hass)[0].options
    assert (o["alarm"], o["tueren"], o["modi"]) == ("alarm_control_panel.fremd", [KUECHE], ["nacht"])
    # So speichert Home Assistant den Eintrag und so liest es ihn nach einem Neustart
    gespeichert = json_loads(json_bytes_sorted(geraete(h.hass)[0].as_dict()))["options"]
    assert gespeichert == dict(o)

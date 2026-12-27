"""Daten für die Seiten, am Gerät wie in Home Assistant."""

import json
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from test_alarmo import daten as alarmo
from test_hub import FLUR, KUECHE, h  # noqa: F401

from custom_components.sentry_alarm import api


async def test_uebersicht_ohne_geheimnisse(h):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    d = await api.async_daten(h.a)
    json.dumps(d)
    assert d["personen"] == [{"id": d["personen"][0]["id"], "name": "Anna", "an": True, "bis": None}]
    assert h.a.buch["salz"] not in json.dumps(d)
    assert d["sensoren"][KUECHE] == {"name": "kueche", "lage": "zu", "batterie": None, "stoerung": None}
    assert d["zustand"]["zustand"] == "aus"


@pytest.mark.parametrize(
    ("art", "wert", "soll"),
    [("sensor", "84", 84), ("sensor", "9.4", 9), ("sensor", "unavailable", None), ("binary_sensor", "on", 0), ("binary_sensor", "off", None)],
)
async def test_batterie_des_geraets(h, art, wert, soll):
    geraet = dr.async_get(h.hass).async_get_or_create(config_entry_id=h.hass.config_entries.async_entries("sentry_alarm")[0].entry_id, identifiers={("test", "bad")})
    reg = er.async_get(h.hass)
    fenster = reg.async_get_or_create("binary_sensor", "test", "bad", device_id=geraet.id, original_device_class="window")
    akku = reg.async_get_or_create(art, "test", "bad_akku", device_id=geraet.id, original_device_class="battery")
    h.hass.states.async_set(akku.entity_id, wert)
    h.a.einstellungen["sensoren"][fenster.entity_id] = {**h.a.einstellungen["sensoren"][KUECHE]}
    assert (await api.async_daten(h.a))["sensoren"][fenster.entity_id]["batterie"] == soll


async def test_gekoppelte_geraete(h, monkeypatch):
    e = SimpleNamespace(title="Flur", data={"art": "geraet"})
    monkeypatch.setattr(h.hass.config_entries, "async_entries", lambda _d: [SimpleNamespace(data={}), e])
    assert (await api.async_daten(h.a))["geraete"] == [{"name": "Flur", "verbunden": False, "version": ""}]
    e.runtime_data = SimpleNamespace(verbunden=True, version="2.0.0")
    assert (await api.async_daten(h.a))["geraete"] == [{"name": "Flur", "verbunden": True, "version": "2.0.0"}]


async def test_vorschlaege_nach_art(h):
    e = er.async_get(h.hass)
    neu = e.async_get_or_create("binary_sensor", "test", "1", original_device_class="window", original_name="Bad")
    h.hass.states.async_set(neu.entity_id, "off", {"device_class": "window", "friendly_name": "Bad"})
    h.hass.states.async_set("binary_sensor.licht", "off", {"device_class": "light"})
    h.hass.states.async_set(KUECHE, "off", {"device_class": "window"})
    v = (await api.async_daten(h.a))["auswahl"]["sensoren"]
    assert v == [{"id": neu.entity_id, "name": "Bad", "art": "fenster"}]


async def test_auswahl_fuer_sirene_handy_und_schloss(h):
    h.hass.states.async_set("lock.tuer", "locked", {"friendly_name": "Tür"})
    a = (await api.async_daten(h.a))["auswahl"]
    assert [x["id"] for x in a["sirenen"]] == ["siren.s"]
    assert [x["id"] for x in a["schloesser"]] == ["lock.tuer"]
    assert a["dienste"] == [{"id": "notify.mobile_app_anna", "name": "Anna"}]


async def test_neuer_sensor_bekommt_passende_vorgaben(h):
    h.hass.states.async_set("binary_sensor.neu", "off", {"device_class": "door"})
    await api.async_befehl(h.a, "sensor_neu", {"id": "binary_sensor.neu"})
    s = h.a.einstellungen["sensoren"]["binary_sensor.neu"]
    assert (s["art"], s["sofort"], s["umgehen"]) == ("tuer", False, False)
    assert s["modi"] == ["abwesend", "zuhause", "nacht", "urlaub"]


async def test_bewegungsmelder_nur_wenn_keiner_da_ist(h):
    h.hass.states.async_set("binary_sensor.neu", "off", {"device_class": "motion"})
    await api.async_befehl(h.a, "sensor_neu", {"id": "binary_sensor.neu"})
    assert h.a.einstellungen["sensoren"]["binary_sensor.neu"]["modi"] == ["abwesend", "urlaub"]


async def test_unsinn_wird_mit_text_abgelehnt(h):
    with pytest.raises(ServiceValidationError):
        await api.async_befehl(h.a, "aendere", {"teil": {"modi": {"abwesend": {"gehen": "x"}}}})
    with pytest.raises(ServiceValidationError):
        await api.async_befehl(h.a, "gibtsnicht", {})


async def test_alarmo_uebernehmen(h, pfad):
    assert not (await api.async_daten(h.a))["alarmo"]
    (pfad / ".storage").mkdir(exist_ok=True)
    (pfad / ".storage" / "alarmo.storage").write_text(json.dumps({"version": 6, "data": alarmo()}))
    h.hass.states.async_set("binary_sensor.melder", "off", {"device_class": "smoke"})
    assert (await api.async_daten(h.a))["alarmo"]
    r = await api.async_befehl(h.a, "alarmo", {})
    assert h.a.einstellungen["sensoren"]["binary_sensor.melder"]["art"] == "rauch"
    assert KUECHE not in h.a.einstellungen["sensoren"]
    assert ["codes", ["Anna"]] in [list(x) for x in r["hinweise"]]


async def test_seiten_nur_fuer_verwalter(h):
    from homeassistant.components import websocket_api
    befehle = h.hass.data[websocket_api.DOMAIN]
    assert {b for b in befehle if b.startswith("sentry_alarm/")} == {"sentry_alarm/daten", "sentry_alarm/befehl", "sentry_alarm/schalten", "sentry_alarm/zustand"}


class Verbindung:
    def __init__(self, darf):
        self.raus, self.subscriptions = [], {}
        rechte = type("R", (), {"check_entity": staticmethod(lambda n, was: darf)})
        self.user = type("U", (), {"name": "Anna", "permissions": rechte, "is_admin": False})

    def send_message(self, m):
        self.raus.append(m)

    def send_result(self, nr, wert=None):
        self.raus.append(wert)


async def test_karte_folgt_dem_zustand(h):
    v = Verbindung(True)
    api._ws_zustand(h.hass, v, {"id": 1})
    await h.tu("alarm_arm_away")
    assert [m["event"]["zustand"] for m in v.raus if m] == ["aus", "an"]


async def test_karte_ohne_rechte_bekommt_nichts(h):
    from homeassistant.exceptions import Unauthorized
    with pytest.raises(Unauthorized):
        api._ws_zustand(h.hass, Verbindung(False), {"id": 1})

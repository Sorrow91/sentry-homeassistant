"""Daten für die Seiten, am Gerät wie in Home Assistant."""

import asyncio
import json
import os
from types import SimpleNamespace

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from test_hub import FLUR, KUECHE, h  # noqa: F401

from custom_components.sentry_alarm import api, names
from custom_components.sentry_alarm.const import FIRMWARE_MIN


async def test_uebersicht_ohne_geheimnisse(h):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    d = await api.async_daten(h.a)
    json.dumps(d)
    assert d["personen"] == [{"id": d["personen"][0]["id"], "name": "Anna", "an": True, "bis": None}]
    assert h.a.buch["salz"] not in json.dumps(d)
    assert d["sensoren"][KUECHE] == {"name": "kueche", "lage": "zu", "batterie": None, "stoerung": None, "zusammen": []}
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
    assert (await api.async_daten(h.a))["geraete"] == [{"name": "Flur", "verbunden": False, "version": "", "braucht": ""}]
    e.runtime_data = SimpleNamespace(verbunden=True, version=FIRMWARE_MIN)
    assert (await api.async_daten(h.a))["geraete"] == [
        {"name": "Flur", "verbunden": True, "version": FIRMWARE_MIN, "braucht": ""}
    ]


@pytest.mark.parametrize(
    ("version", "zu_alt"),
    [("2.2.9", True), ("2.3.0", False), ("2.10.0", False), ("10.0.0", False), ("1.9.0", True), ("", False), ("probe", False)],
)
def test_firmware_zu_alt(version, zu_alt):
    assert (api.braucht(version, "2.3.0") == "2.3.0") is zu_alt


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


async def test_keine_uebernahme_aus_alarmo(h, pfad):
    (pfad / ".storage").mkdir(exist_ok=True)
    (pfad / ".storage" / "alarmo.storage").write_text("{}")
    assert "alarmo" not in await api.async_daten(h.a)
    with pytest.raises(ServiceValidationError) as fehler:
        await api.async_befehl(h.a, "alarmo", {})
    assert fehler.value.translation_key == "ungueltig"


async def test_seiten_nur_fuer_verwalter(h):
    from homeassistant.components import websocket_api
    befehle = h.hass.data[websocket_api.DOMAIN]
    assert {b for b in befehle if b.startswith("sentry_alarm/")} == {"sentry_alarm/bilder", "sentry_alarm/daten", "sentry_alarm/befehl", "sentry_alarm/oeffnen", "sentry_alarm/schalten", "sentry_alarm/zustand"}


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


async def test_karte_folgt_auch_nach_dem_neuladen(h):
    v = Verbindung(True)
    api._ws_zustand(h.hass, v, {"id": 1})
    eintrag = h.hass.config_entries.async_entries("sentry_alarm")[0]
    await h.hass.config_entries.async_unload(eintrag.entry_id)
    await h.fertig()
    assert v.raus[-1]["event"] is None  # Ohne Alarmanlage steht dort „Offline“
    await h.hass.config_entries.async_setup(eintrag.entry_id)
    await h.fertig()
    assert v.raus[-1]["event"]["zustand"] == "aus"
    await h.tu("alarm_arm_away")
    assert v.raus[-1]["event"]["zustand"] == "an"
    vorher = len(v.raus)
    v.subscriptions[1]()
    await h.tu("alarm_disarm")
    await h.hass.config_entries.async_reload(eintrag.entry_id)
    await h.fertig()
    assert len(v.raus) == vorher


@pytest.mark.parametrize("bis", ["nan", "inf", float("nan"), float("inf"), -1, 1e20])
async def test_unsinniges_ablaufdatum_wird_abgelehnt(h, bis):
    with pytest.raises(ServiceValidationError):
        await api.async_befehl(h.a, "person", {"name": "Anna", "code": "1234", "bis": bis})
    assert h.a.buch["personen"] == []


async def test_karte_ohne_rechte_bekommt_nichts(h):
    from homeassistant.exceptions import Unauthorized
    with pytest.raises(Unauthorized):
        api._ws_zustand(h.hass, Verbindung(False), {"id": 1})


# ---- Schutz der Seiten in Home Assistant


class Verwalter(Verbindung):
    """Eine Anmeldung als Verwalter, wie sie die Seiten in Home Assistant benutzen."""

    def __init__(self, h, anmeldung):
        super().__init__(True)
        self.h, self.refresh_token_id = h, anmeldung
        self.user.is_admin = True

    def async_handle_exception(self, _msg, err):
        self.raus.append(err.translation_key)

    async def __call__(self, typ, /, **daten):
        from homeassistant.components import websocket_api
        f, schema = self.h.hass.data[websocket_api.DOMAIN][f"sentry_alarm/{typ}"]
        msg = {"id": 1, "type": f"sentry_alarm/{typ}", **daten}
        f(self.h.hass, self, schema(msg) if schema else msg)
        await self.h.hass.async_block_till_done(wait_background_tasks=True)
        return self.raus.pop()


@pytest.fixture
def ws(h):
    return Verwalter(h, "handy")


NEU = {"was": "person", "daten": {"name": "Fremd", "code": "9999"}}


async def test_ohne_person_ist_nichts_geschuetzt(h, ws):
    assert (await ws("daten"))["schutz"] == {"noetig": False, "offen": True, "laenge": 0}
    assert (await ws("befehl", was="aendere", daten={"teil": {"code": {"ausschalten": False}}}))["antwort"] == {}


async def test_erste_person_schaltet_den_schutz_ein_und_bleibt_selbst_drin(h, ws):
    r = await ws("befehl", was="person", daten={"name": "Anna", "code": "1234"})
    assert r["daten"]["schutz"] == {"noetig": True, "offen": True, "laenge": 4}
    assert [p["name"] for p in r["daten"]["personen"]] == ["Anna"]


@pytest.mark.parametrize("befehl", [NEU, {"was": "aendere", "daten": {"teil": {"code": {"ausschalten": False}}}}, {"was": "person_weg", "daten": {"id": "x"}}, {"was": "test"}])
async def test_ohne_code_laesst_sich_nichts_aendern(h, ws, befehl):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    assert await ws("befehl", **befehl) == "geschuetzt"
    assert [p["name"] for p in h.a.buch["personen"]] == ["Anna"]


async def test_ohne_code_sind_die_personen_nicht_zu_sehen(h, ws):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    d = await ws("daten")
    assert (d["personen"], d["schutz"]) == ([], {"noetig": True, "offen": False, "laenge": 4})
    assert KUECHE in d["sensoren"]


async def test_mit_code_fuenf_minuten_offen(h, ws, monkeypatch):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    d = await ws("oeffnen", code="1234")
    assert d["schutz"]["offen"]
    assert [p["name"] for p in d["personen"]] == ["Anna"]
    assert (await ws("befehl", **NEU))["antwort"]["id"]
    jetzt = api.time.time()
    monkeypatch.setattr(api.time, "time", lambda: jetzt + 301)
    assert await ws("befehl", was="test") == "geschuetzt"


async def test_offen_nur_fuer_diese_anmeldung(h, ws):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    await ws("oeffnen", code="1234")
    assert await Verwalter(h, "fremd")("befehl", **NEU) == "geschuetzt"


async def test_abgeschaltete_person_ist_sofort_draussen(h, ws):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    b = await h.a.async_person({"name": "Ben", "code": "5678"})
    await ws("oeffnen", code="5678")
    await h.a.async_person({"id": b["id"], "an": False})
    assert await ws("befehl", was="test") == "geschuetzt"


async def test_falsche_codes_sperren_und_werden_gemeldet(h, ws):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    await h.fertig()
    h.rufe.clear()
    r = [await ws("oeffnen", code="0000") for _ in range(5)]
    assert r == ["falscher_code"] * 4 + ["gesperrt"]
    assert await ws("oeffnen", code="1234") == "gesperrt"
    assert h.texte() == [("Falscher Code", "3 Versuche")]


async def test_code_mit_ablaufdatum_genuegt_nicht(h, ws):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    await h.a.async_person({"name": "Gast", "code": "5678", "bis": api.time.time() + 1000})
    assert await ws("oeffnen", code="0000") == "falscher_code"
    assert await ws("oeffnen", code="5678") == "falscher_code"
    # Sonst ließe sich die Sperre mit einem Gastcode immer wieder zurücksetzen
    assert h.a.pruefer.fehler == 2


async def test_aenderungen_an_codes_kommen_aufs_handy(h):
    p = await h.a.async_person({"name": "Anna", "code": "1234"})
    await h.a.async_person({"id": p["id"], "code": "4321"})
    await h.a.async_person({"id": p["id"], "an": False})
    await h.a.async_person_weg(p["id"])
    await h.a.async_person_weg("gibtsnicht")
    await h.fertig()
    assert h.texte() == [("Codes geändert", t) for t in ("Anna hinzugefügt", "Neuer Code für Anna", "Anna geändert", "Anna gelöscht")]


async def test_viele_codes_gleichzeitig_umgehen_die_sperre_nicht(h):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    await asyncio.gather(*(h.a.async_oeffnen("x", f"00{n:02}") for n in range(20)), return_exceptions=True)
    assert h.a.pruefer.fehler == 5


# ---- Bilder vom Alarm


async def test_bilder_neueste_zuerst(h, ws, pfad):
    h.hass.config.media_dirs = {"local": str(pfad / "media")}
    assert await ws("bilder") == []
    m = h.a.mitteilungen
    ordner = pfad / "media" / "sentry_alarm"
    m._lege_ab("camera.tuer", b"a", "Küche")
    alt = next(ordner.glob("*.jpg"))
    alt.rename(ordner / "2026-01-02_03-04-05_tuer.jpg")
    os.utime(ordner / "2026-01-02_03-04-05_tuer.jpg", (1000, 1000))
    m._lege_ab("camera.tuer", b"b", "Balkontür")
    neu, frueher = await ws("bilder")
    assert (neu["grund"], neu["kamera"], neu["id"]) == ("Balkontür", "tuer", "camera.tuer")
    assert neu["url"].startswith("/media/local/sentry_alarm/") and "authSig=" in neu["url"]
    assert (frueher["wann"], frueher["grund"]) == (1000, "")


async def test_grund_ueberlebt_den_neustart(h, ws, pfad):
    h.hass.config.media_dirs = {"local": str(pfad / "media")}
    h.a.mitteilungen._lege_ab("camera.tuer", b"b", "Balkontür")
    stand = json.loads(json.dumps(h.a.mitteilungen.stand()))
    h.a.mitteilungen.gruende = {}
    h.a.mitteilungen.laden(stand)
    assert [b["grund"] for b in await ws("bilder")] == ["Balkontür"]


async def test_neues_bild_meldet_sich_beim_panel(h, monkeypatch, pfad):
    h.hass.config.media_dirs = {"local": str(pfad / "media")}
    from homeassistant.components import camera

    async def hole(hass, kamera, **_):
        return camera.Image("image/jpeg", b"bild")
    monkeypatch.setattr(camera, "async_get_image", hole)
    v = Verbindung(True)
    api._ws_zustand(h.hass, v, {"id": 1})
    assert v.raus[-1]["event"]["bild"] is None
    await h.a.mitteilungen._bild("camera.tuer", "Küche")
    assert v.raus[-1]["event"]["bild"] > 0


def _sensor(h, nr, name, *, raum, art="window", **geraet):
    """Sensor an einem Gerät, wie ihn eine Integration anlegt."""
    eintrag = h.hass.config_entries.async_entries("sentry_alarm")[0].entry_id
    g = dr.async_get(h.hass).async_get_or_create(config_entry_id=eintrag, identifiers={("test", nr)}, name=name, **geraet)
    dr.async_get(h.hass).async_update_device(g.id, area_id=ar.async_get(h.hass).async_get_or_create(raum).id)
    n = er.async_get(h.hass).async_get_or_create("binary_sensor", "test", nr, device_id=g.id, original_device_class=art).entity_id
    h.hass.states.async_set(n, "off", {"device_class": art})
    return n, g.id


async def test_geraet_hinter_dem_sensor(h, ws):
    n, g = _sensor(h, "1", "Bad Fenster", raum="Bad", manufacturer="Firma", model="F1", sw_version="1.2", hw_version="3", serial_number="S9", connections={("zigbee", "00:11")})
    await api.async_befehl(h.a, "sensor_neu", {"id": n})
    assert (await ws("daten"))["herkunft"][n] == {
        "name": "Bad Fenster", "bereich": "Bad", "hersteller": "Firma", "modell": "F1", "version": "1.2",
        "hardware": "3", "seriennummer": "S9", "adressen": [["zigbee", "00:11"]], "ueber": "test", "geraet": g,
    }


async def test_sensor_ohne_geraet(h, ws):
    d = await ws("daten")
    assert d["herkunft"][KUECHE] == {"name": "kueche"}


async def test_kamera_hat_auch_ein_geraet(h, ws):
    h.hass.states.async_set("camera.tuer", "idle", {"friendly_name": "Türspion"})
    h.a.einstellungen["alarm"]["kameras"] = ["camera.tuer"]
    assert (await ws("daten"))["herkunft"]["camera.tuer"] == {"name": "Türspion"}


async def test_gleiche_namen_werden_unterscheidbar(h, ws):
    links, _ = _sensor(h, "1", "Bad Fenster Links", raum="Bad")
    rechts, _ = _sensor(h, "2", "Bad Fenster Rechts", raum="Bad")
    allein, _ = _sensor(h, "3", "Büro Fenster", raum="Büro")
    for n in (links, rechts, allein):
        await api.async_befehl(h.a, "sensor_neu", {"id": n})
    d = (await ws("daten"))["sensoren"]
    assert [d[n]["name"] for n in (links, rechts, allein)] == ["Bad Fenster Links", "Bad Fenster Rechts", "Büro Fenster"]
    # Am runden Display bleibt der Raum
    assert names.name(h.hass, links) == "Bad"


async def test_volle_namen_mit_raum(h, ws):
    soll = {}
    for nr, name, raum, art, voll in (
        ("1", "Bad Leckagesensor", "Bad", "moisture", "Bad Leckagesensor"),
        ("2", "Leckagesensor", "Küche", "moisture", "Küche Leckagesensor"),
        ("3", "Haustür", "Flur", "door", "Haustür"),
        ("4", "Balkontür", "Büro", "door", "Büro Balkontür"),
        ("5", "Balkontür", "Bad", "door", "Bad Balkontür"),
    ):
        soll[_sensor(h, nr, name, raum=raum, art=art)[0]] = voll
    neu = {x["id"]: x["name"] for x in (await ws("daten"))["auswahl"]["sensoren"]}
    assert {n: neu[n] for n in soll} == soll
    for n in soll:
        await api.async_befehl(h.a, "sensor_neu", {"id": n})
    d = await ws("daten")
    assert {n: d["sensoren"][n]["name"] for n in soll} == soll
    # Bei den Gerätedetails steht der Name aus Home Assistant, am runden Display der Raum
    kueche = next(n for n, voll in soll.items() if voll == "Küche Leckagesensor")
    assert d["herkunft"][kueche]["name"] == "Leckagesensor"
    assert names.name(h.hass, kueche) == "Küche"


@pytest.mark.parametrize(
    ("raum", "geraet", "soll"),
    [
        ("Eingang", "Wohnzimmer Eingang Melder", "Wohnzimmer Eingang Melder"),
        ("Eingang", "Wohnzimmer-Eingang Melder", "Wohnzimmer-Eingang Melder"),
        ("Wohnzimmer Eingang", "Eingang Melder", "Wohnzimmer Eingang Melder"),
        ("Wohnzimmer-Eingang", "Eingang Melder", "Wohnzimmer-Eingang Melder"),
        ("Wohnzimmer Eingang", "Melder eingang", "Wohnzimmer Eingang Melder"),
        ("Wohnzimmer Eingang", "Wohnzimmer-Eingang Melder", "Wohnzimmer-Eingang Melder"),
        ("Wohnzimmer Eingang", "Wohnzimmer", "Wohnzimmer Eingang"),
        ("", "Melder", "Melder"),
    ],
)
def test_kein_wort_steht_doppelt(raum, geraet, soll):
    assert names.seitenname({"name": geraet, "bereich": raum}) == soll


async def test_sensoren_stehen_nach_alphabet(h, ws):
    namen = ["Wohnzimmer Fenster", "Übergang Fenster", "Küche Fenster", "Kuchenecke Fenster", "arbeitszimmer Fenster", "Zimmer Fenster"]
    ids = [_sensor(h, str(nr), name, raum="", art="window")[0] for nr, name in enumerate(namen)]
    soll = ["arbeitszimmer Fenster", "Küche Fenster", "Kuchenecke Fenster", "Übergang Fenster", "Wohnzimmer Fenster", "Zimmer Fenster"]
    assert [x["name"] for x in (await ws("daten"))["auswahl"]["sensoren"] if x["id"] in ids] == soll
    for n in ids:
        await api.async_befehl(h.a, "sensor_neu", {"id": n})
    d = await ws("daten")
    assert [d["sensoren"][n]["name"] for n in d["einstellungen"]["sensoren"] if n in ids] == soll
    # Die gespeicherte Reihenfolge bleibt, wie sie ist
    assert [n for n in h.a.einstellungen["sensoren"] if n in ids] == ids


async def test_gleiche_geraetenamen_mit_hersteller(h, ws):
    a, _ = _sensor(h, "1", "Bad Melder", raum="Bad", art="motion", manufacturer="Firma")
    b, _ = _sensor(h, "2", "Bad Melder", raum="Bad", art="motion", manufacturer="Andere")
    for n in (a, b):
        await api.async_befehl(h.a, "sensor_neu", {"id": n})
    d = (await ws("daten"))["sensoren"]
    assert [d[n]["name"] for n in (a, b)] == ["Bad Melder (Firma)", "Bad Melder (Andere)"]


async def test_vorschlaege_mit_vollem_namen(h, ws):
    n, _ = _sensor(h, "1", "Bad Fenster Links", raum="Bad")
    assert {"id": n, "name": "Bad Fenster Links", "art": "fenster"} in (await ws("daten"))["auswahl"]["sensoren"]


async def test_neuer_sensor_nur_fuer_einen_modus(h):
    h.hass.states.async_set("binary_sensor.neu", "off", {"device_class": "window"})
    await api.async_befehl(h.a, "sensor_neu", {"id": "binary_sensor.neu", "modus": "nacht"})
    assert h.a.einstellungen["sensoren"]["binary_sensor.neu"]["modi"] == ["nacht"]
    with pytest.raises(ServiceValidationError):
        await api.async_befehl(h.a, "sensor_neu", {"id": "binary_sensor.neu", "modus": "falsch"})


async def test_das_geraet_bekommt_dieselben_angaben(h, ws):
    links, _ = _sensor(h, "1", "Bad Fenster Links", raum="Bad", manufacturer="Firma")
    rechts, _ = _sensor(h, "2", "Bad Fenster Rechts", raum="Bad")
    for n in (links, rechts):
        await api.async_befehl(h.a, "sensor_neu", {"id": n})
    geraet, panel = await api.async_daten(h.a), await ws("daten")
    assert geraet["herkunft"][links]["hersteller"] == "Firma"
    assert {k: geraet[k] for k in ("herkunft", "sensoren", "auswahl")} == {k: panel[k] for k in ("herkunft", "sensoren", "auswahl")}


async def test_so_viele_kreise_wie_der_code_ziffern_hat(h, ws):
    async def laengen():
        return api.zustand(h.a)["code_laenge"], (await ws("daten"))["schutz"]["laenge"]

    await h.a.async_person({"name": "Anna", "code": "1234"})
    assert await laengen() == (4, 4)
    # Ein ablaufender Code schaltet aus, öffnet aber keine Einstellungen
    gast = await h.a.async_person({"name": "Gast", "code": "567890", "bis": api.time.time() + 1000})
    assert await laengen() == (0, 4)
    await h.a.async_person({"id": gast["id"], "bis": 1})
    assert await laengen() == (4, 4)
    await h.a.async_person({"name": "Bert", "code": "97531"})
    assert await laengen() == (0, 0)


async def test_saugroboter_mit_geraet_und_zustand(h, ws):
    h.hass.states.async_set("vacuum.sauger", "docked", {"friendly_name": "Sauger"})
    await api.async_befehl(h.a, "aendere", {"teil": {"bewegung": {"saugroboter": ["vacuum.sauger"]}}})
    d = await ws("daten")
    assert d["herkunft"]["vacuum.sauger"] == {"name": "Sauger"}
    assert d["zustand"]["saugroboter"] == {"vacuum.sauger": "steht"}
    v = Verbindung(True)
    api._ws_zustand(h.hass, v, {"id": 1})
    for z, erwartet, meldungen in (("cleaning", "faehrt", 1), ("returning", "faehrt", 2), ("docked", "steht", 3), ("unavailable", "unklar", 4)):
        h.hass.states.async_set("vacuum.sauger", z, {"friendly_name": "Sauger"})
        await h.hass.async_block_till_done()
        assert (await ws("daten"))["zustand"]["saugroboter"] == {"vacuum.sauger": erwartet}
        # Die Seite erfährt es sofort, aber nur, wenn sich etwas ändert
        assert len([m for m in v.raus if m]) == 1 + meldungen


async def _melder(h, *raeume):
    liste = [_sensor(h, str(i), f"Melder {i}", raum=r, art="motion")[0] for i, r in enumerate(raeume)]
    for n in liste:
        await api.async_befehl(h.a, "sensor_neu", {"id": n})
    return liste


async def _zusammen(ws, liste):
    d = (await ws("daten"))["sensoren"]
    return [[liste.index(x) for x in d[n]["zusammen"]] for n in liste]


async def test_melder_im_selben_raum_zaehlen_erst_als_einer_und_lassen_sich_trennen(h, ws):
    m = await _melder(h, "Bad", "Bad", "Büro")
    assert await _zusammen(ws, m) == [[1], [0], []]
    await api.async_befehl(h.a, "melder", {"id": m[0], "mit": m[1], "an": False})
    assert await _zusammen(ws, m) == [[], [], []]
    # Einer allein ist ein Hinweis, beide sind jetzt ein Alarm
    await h.a.async_einschalten("abwesend", geprueft=True, sofort=True)
    for n in m[:2]:
        assert h.a.zentrale.zustand == "an"
        h.hass.states.async_set(n, "on", {"device_class": "motion"})
        await h.hass.async_block_till_done()
    assert h.a.zentrale.zustand == "alarm"


async def test_melder_aus_verschiedenen_raeumen_zusammenfassen(h, ws):
    m = await _melder(h, "Bad", "Bad", "Büro", "Keller")
    await api.async_befehl(h.a, "melder", {"id": m[2], "mit": m[0], "an": True})
    assert await _zusammen(ws, m) == [[1, 2], [0, 2], [0, 1], []]
    # Wer die Gruppe verlässt, zählt allein, der Rest bleibt zusammen
    await api.async_befehl(h.a, "melder", {"id": m[2], "mit": m[0], "an": False})
    assert await _zusammen(ws, m) == [[], [2], [1], []]


async def test_bisheriger_raumname_fasst_weiter_zusammen(h, ws):
    m = await _melder(h, "Bad", "Büro")
    await api.async_befehl(h.a, "aendere", {"teil": {"sensoren": {n: {"raum": "Bad/Büro"} for n in m}}})
    assert await _zusammen(ws, m) == [[1], [0]]


async def test_nur_melder_lassen_sich_zusammenfassen(h):
    m = await _melder(h, "Bad")
    with pytest.raises(ServiceValidationError):
        await api.async_befehl(h.a, "melder", {"id": m[0], "mit": KUECHE, "an": True})


async def test_hinweis_nennt_den_raum_des_melders(h):
    m = await _melder(h, "Bad", "Büro")
    await api.async_befehl(h.a, "melder", {"id": m[0], "mit": m[1], "an": True})
    gehoert = []
    h.hass.bus.async_listen("sentry_alarm", lambda e: gehoert.append(e.data))
    await h.a.async_einschalten("abwesend", geprueft=True, sofort=True)
    h.hass.states.async_set(m[1], "on", {"device_class": "motion"})
    await h.hass.async_block_till_done()
    assert [e["raum"] for e in gehoert if e["art"] == "hinweis"] == ["Büro"]
    assert h.a.mitteilungen._name(m[1]) == "Bewegung Büro"


async def test_saugroboter_zeigt_genau_was_er_macht(h, ws):
    eintrag = h.hass.config_entries.async_entries("sentry_alarm")[0]
    g = dr.async_get(h.hass).async_get_or_create(config_entry_id=eintrag.entry_id, identifiers={("x", "sauger")})
    reg = er.async_get(h.hass)
    sauger, laedt, akku = (
        reg.async_get_or_create(bereich, "x", name, device_id=g.id, original_device_class=art).entity_id
        for bereich, name, art in (
            ("vacuum", "sauger", None),
            ("binary_sensor", "laden", "battery_charging"),
            ("sensor", "akku", "battery"),
        )
    )
    h.hass.states.async_set(sauger, "docked")
    h.hass.states.async_set(laedt, "on")
    h.hass.states.async_set(akku, "64")
    await api.async_befehl(h.a, "aendere", {"teil": {"bewegung": {"saugroboter": [sauger]}}})
    v = Verbindung(True)
    api._ws_zustand(h.hass, v, {"id": 1})

    async def stand(entitaet, wert):
        vorher = len(v.raus)
        h.hass.states.async_set(entitaet, wert)
        await h.hass.async_block_till_done()
        assert len(v.raus) > vorher
        s = (await ws("daten"))["zustand"]["sauger"][sauger]
        return s["zustand"], s["akku"]

    assert (await ws("daten"))["zustand"]["sauger"] == {sauger: {"zustand": "laedt", "akku": 64}}
    assert await stand(akku, "65") == ("laedt", 65)
    assert await stand(laedt, "off") == ("station", 65)
    for z, soll in (
        ("cleaning", "saugt"),
        ("returning", "zurueck"),
        ("paused", "pause"),
        ("idle", "steht"),
        ("error", "stoerung"),
        ("unavailable", "unklar"),
    ):
        assert await stand(sauger, z) == (soll, 65)


async def test_saugroboter_ohne_weitere_angaben(h, ws):
    h.hass.states.async_set("vacuum.sauger", "docked", {"battery_level": 80})
    h.hass.states.async_set("vacuum.alt", "docked")
    await api.async_befehl(h.a, "aendere", {"teil": {"bewegung": {"saugroboter": ["vacuum.sauger", "vacuum.alt"]}}})
    assert (await ws("daten"))["zustand"]["sauger"] == {
        "vacuum.sauger": {"zustand": "station", "akku": 80},
        "vacuum.alt": {"zustand": "station", "akku": None},
    }


async def test_auswahl_ohne_gleiche_namen(h, ws):
    eintrag = h.hass.config_entries.async_entries("sentry_alarm")[0]
    raeume, reg = ar.async_get(h.hass), er.async_get(h.hass)

    def neu(bereich, nr, name, raum=None, art=None):
        g = dr.async_get(h.hass).async_get_or_create(
            config_entry_id=eintrag.entry_id, identifiers={("x", f"{bereich}{nr}")}, name=name
        )
        if raum:
            dr.async_get(h.hass).async_update_device(g.id, area_id=raeume.async_get_or_create(raum).id)
        n = reg.async_get_or_create(bereich, "x", str(nr), device_id=g.id, original_device_class=art).entity_id
        h.hass.states.async_set(n, "off", {"friendly_name": name, **({"device_class": art} if art else {})})
        return n

    links = neu("binary_sensor", 1, "Bad Fenster links", "Bad", "window")
    rechts = neu("binary_sensor", 2, "Bad Fenster rechts", "Bad", "window")
    flur, kueche = neu("light", 1, "Lampe", "Flur"), neu("light", 2, "Lampe", "Küche")
    a, b, allein = neu("switch", 1, "Dose", "Flur"), neu("switch", 2, "Dose", "Flur"), neu("switch", 3, "Pumpe", "Flur")
    auswahl = (await ws("daten"))["auswahl"]

    def namen(liste):
        return {x["id"]: x["name"] for x in auswahl[liste]}

    assert namen("kontakte").items() >= {links: "Bad Fenster links", rechts: "Bad Fenster rechts"}.items()
    assert namen("lichter").items() >= {flur: "Lampe (Flur)", kueche: "Lampe (Küche)"}.items()
    assert namen("schalter").items() >= {a: f"Dose ({a})", b: f"Dose ({b})", allein: "Pumpe"}.items()
    for liste in auswahl.values():
        assert len({x["name"] for x in liste}) == len(liste)


async def test_gleiche_sensoren_bekommen_die_entitaet(h, ws):
    ids = [_sensor(h, nr, "Bad Melder", raum="Bad", art="motion", manufacturer="Firma")[0] for nr in ("1", "2")]
    neu = {x["id"]: x["name"] for x in (await ws("daten"))["auswahl"]["sensoren"]}
    for n in ids:
        assert neu[n] == f"Bad Melder ({n})"
        await api.async_befehl(h.a, "sensor_neu", {"id": n})
    d = (await ws("daten"))["sensoren"]
    assert [d[n]["name"] for n in ids] == [f"Bad Melder ({n})" for n in ids]

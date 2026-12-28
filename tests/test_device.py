"""Gerät: was es angezeigt bekommt und was seine Knöpfe auslösen."""

import base64
import gzip
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from aioesphomeapi import HomeassistantServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
import pytest
from test_hub import FLUR, KUECHE, RAUCH, h  # noqa: F401

from custom_components.sentry_alarm import button, codes, device
from custom_components.sentry_alarm.const import FIRMWARE_MIN


class Verbindung:
    """Merkt sich, was ans Gerät geht."""

    def __init__(self) -> None:
        self.gesendet: list[tuple[str, str]] = []

    async def execute_service(self, dienst, daten, **_kw) -> None:
        self.gesendet.append((daten["was"], daten["wert"]))

    def letzter(self, was: str):
        return json.loads([w for x, w in self.gesendet if x == was][-1])


@pytest.fixture
async def g(h):  # noqa: F811
    eintrag = SimpleNamespace(
        data={"art": "geraet", "host": "x", "psk": "", "mac": "aabbccddeeff"}, options={}, title="Sentry", entry_id="1"
    )
    h.hass.data[device.ANLAGE] = h.a
    ger = device.Geraet(h.hass, eintrag)
    ger.client = Verbindung()
    ger.dienst = SimpleNamespace(name="sentry")
    ger.verbunden = True
    ger.h = h
    ger.beobachte()
    yield ger
    ger.beende_beobachten()


async def ereignis(g, aktion: str, anzahl: int = 0, wert: str = "") -> None:
    g.ruf(
        HomeassistantServiceCall(
            service="esphome.sentry", is_event=True, data={"aktion": aktion, "anzahl": str(anzahl), "wert": wert}
        )
    )
    await g.h.hass.async_block_till_done()


async def test_zeigt_den_stand(g) -> None:
    g.h.hass.states.async_set(KUECHE, "on", {"device_class": "window"})
    await g.h.hass.async_block_till_done()
    d = g.client.letzter("stand")
    assert (d["zustand"], d["fenster"], d["mit_offen"]) == ("disarmed", ["kueche"], True)
    assert "abwesend" in d["modi"]


async def test_nennt_seine_version(g) -> None:
    await ereignis(g, "daten")
    soll = json.loads((Path(device.__file__).parent / "manifest.json").read_text())["version"]
    # Vor dem Stand, sonst hielte das Gerät eine neue Integration kurz für zu alt
    assert [w for w, _ in g.client.gesendet[-3:]] == ["version", "personen", "stand"]
    assert g.client.letzter("version") == {"version": soll, "firmware": FIRMWARE_MIN}


async def test_einschalten_und_ausschalten(g) -> None:
    await g.h.a.async_aendere({"modi": {"abwesend": {"gehen": 60}}})
    await ereignis(g, "scharf_abwesend")
    assert g.h.a.zentrale.zustand == "geht"
    d = g.client.letzter("stand")
    assert d["zustand"] == "arming" and d["dauer"] == 60 and d["seit"] < 2000
    p = await _person(g, "Anna")
    await ereignis(g, "ausschalten", wert=p)
    assert g.h.a.zentrale.zustand == "aus"
    assert g.h.a.zentrale.wer == "Anna"
    assert g.client.letzter("stand")["wer"] == "Anna"


async def _person(g, name: str) -> str:
    # Personen lassen sich nur bei ausgeschaltetem Alarm anlegen
    g.h.a.buch["personen"].append({"id": "p1", "name": name, "an": True, "bis": None, "hash": ""})
    return "p1"


async def test_unbekannte_person_schaltet_nicht_aus(g) -> None:
    await g.h.a.async_aendere({"modi": {"abwesend": {"gehen": 60}}})
    await ereignis(g, "scharf_abwesend")
    await ereignis(g, "ausschalten", wert="gibtsnicht")
    assert g.h.a.zentrale.zustand == "geht"


async def test_abgelehnt(g) -> None:
    await g.h.a.async_aendere({"sensoren": {KUECHE: {"umgehen": False}}, "modi": {"abwesend": {"gehen": 0}}})
    g.h.hass.states.async_set(KUECHE, "on")
    await g.h.hass.async_block_till_done()
    await ereignis(g, "scharf_abwesend")
    assert any(json.loads(w).get("abgelehnt") for x, w in g.client.gesendet if x == "stand")


async def test_codes_der_personen_kommen_aufs_geraet(g) -> None:
    await g.h.a.async_person({"name": "Anna", "code": "1234"})
    await g.h.a.async_person({"name": "Bert", "code": "987654", "an": False})
    await g.h.hass.async_block_till_done()
    d = g.client.letzter("personen")
    s = hashlib.sha256(bytes.fromhex(d["salz"]) + b"1234").digest()
    for _ in range(999):
        s = hashlib.sha256(s).digest()
    assert [(p["name"], p["laenge"], p["summe"], p["bis"]) for p in d["personen"]] == [("Anna", 4, s.hex(), 0)]


async def test_gefahr_antippen_macht_die_sirene_aus(g) -> None:
    await g.h.a.async_aendere({"alarm": {"sirene_bei_gefahr": True}})
    g.h.hass.states.async_set(RAUCH, "on")
    await g.h.hass.async_block_till_done()
    assert g.h.hass.states.get("siren.s").state == "on"
    assert g.client.letzter("stand")["gefahren"] == [{"name": "rauch", "art": "rauch"}]
    await ereignis(g, "gefahr_ok")
    assert g.h.hass.states.get("siren.s").state == "off"


async def test_falscher_code_wird_gemeldet(g) -> None:
    art = []
    g.h.a.lausche_ereignisse(lambda a, d: art.append((a, d.get("anzahl"))))
    await ereignis(g, "falscher_code", 3)
    assert ("falscher_code", 3) in art


def _antwort(g):
    teile = [w.split(" ", 3) for x, w in g.client.gesendet if x == "antwort"]
    assert {t[0] for t in teile} == {"7"}
    text = "".join(t[3] for t in teile)
    assert [int(t[1]) for t in teile] == [i * device.STUECK for i in range(len(teile))]
    assert int(teile[0][2]) == len(text)
    g.client.gesendet.clear()
    return json.loads(gzip.decompress(base64.b64decode(text)))


async def test_einstellungsseite_am_geraet(g) -> None:
    await ereignis(g, "einstellungen", 7, json.dumps({"was": "daten"}))
    assert KUECHE in _antwort(g)["daten"]["sensoren"]
    teil = {"teil": {"modi": {"abwesend": {"gehen": 45}}}}
    await ereignis(g, "einstellungen", 7, json.dumps({"was": "aendere", "daten": teil}))
    assert _antwort(g)["daten"]["einstellungen"]["modi"]["abwesend"]["gehen"] == 45
    await ereignis(g, "einstellungen", 7, json.dumps({"was": "gibtsnicht", "daten": {}}))
    assert "fehler" in _antwort(g)
    await ereignis(g, "einstellungen", 7, "kaputt")
    assert "fehler" in _antwort(g)


async def test_andere_alarmanlage_nur_anzeigen(g) -> None:
    hass = g.h.hass
    rufe = []

    async def merke(ruf) -> None:
        rufe.append((ruf.service, dict(ruf.data)))

    for d in ("alarm_disarm", "alarm_arm_away", "alarm_arm_night"):
        hass.services.async_register("alarm_control_panel", d, merke)
    g.entry.options = {
        "alarm": "alarm_control_panel.fremd",
        "fenster": [KUECHE],
        "tueren": [],
        "bewegung": [FLUR],
        "modi": ["abwesend", "nacht"],
        "zeit_gehen": 40,
        "zeit_kommen": 20,
        "code": "",
    }
    g.beende_beobachten()
    g.beobachte()
    hass.states.async_set(KUECHE, "on")
    hass.states.async_set(FLUR, "unavailable")
    hass.states.async_set("alarm_control_panel.fremd", "pending", {"supported_features": 2, "post_pending_state": "armed_away"})
    await hass.async_block_till_done()
    d = g.client.letzter("stand")
    assert (d["zustand"], d["dauer"], d["fenster"], d["modi"]) == ("arming", 40, ["kueche"], ["abwesend"])
    assert d["bewegung_unklar"] == ["flur"]
    hass.states.async_set("alarm_control_panel.fremd", "triggered", {"open_sensors": {KUECHE: "on"}})
    await hass.async_block_till_done()
    assert g.client.letzter("stand")["ausloeser"] == "kueche"
    await ereignis(g, "ausschalten")
    await ereignis(g, "scharf_nacht")
    assert rufe[0] == ("alarm_disarm", {"entity_id": "alarm_control_panel.fremd"})
    assert g.h.a.zentrale.zustand == "aus"
    assert g.client.letzter("personen")["personen"] == []


async def test_adresse_der_seite_mit_port(h) -> None:  # noqa: F811
    psk = base64.b64encode(b"x" * 32).decode()
    for host, soll in (("10.0.0.5:8090", "10.0.0.5"), ("[fd00::1]", "fd00::1"), ("sentry-1.local", "sentry-1.local")):
        assert device.verbindung(h.hass, {"host": host, "psk": psk}).address == soll


def _knopf(g, name: str):
    g.client.gedrueckt = []
    g.client.button_command = g.client.gedrueckt.append
    info = SimpleNamespace(key=5, name=name, object_id="k", icon="", entity_category=0, disabled_by_default=False)
    return button.Knopf(g, info)


async def test_code_loeschen_wird_gemeldet(g) -> None:
    await _knopf(g, "Code löschen").async_press()
    await g.h.fertig()
    assert g.client.gedrueckt == [5]
    assert g.h.texte() == [("Code am Display gelöscht", "Sentry")]


async def test_code_loeschen_nur_bei_ausgeschaltetem_alarm(g) -> None:
    await g.h.tu("alarm_arm_away")
    g.h.rufe.clear()
    k = _knopf(g, "Code löschen")
    with pytest.raises(ServiceValidationError):
        await k.async_press()
    assert (g.client.gedrueckt, g.h.texte()) == ([], [])


async def test_andere_knoepfe_gehen_immer(g) -> None:
    await g.h.tu("alarm_arm_away")
    g.h.rufe.clear()
    await _knopf(g, "Neu starten").async_press()
    assert (g.client.gedrueckt, g.h.texte()) == ([5], [])


def test_summe_wie_am_geraet() -> None:
    salz = bytes(range(16))
    s = hashlib.sha256(salz + b"1234").digest()
    for _ in range(999):
        s = hashlib.sha256(s).digest()
    assert codes.geraetesumme("1234", salz.hex()) == s.hex()


async def test_nach_dem_update_steht_die_neue_firmware_da(g, caplog) -> None:
    eintrag = g.h.hass.config_entries.async_entries("sentry_alarm")[0]
    g.entry.entry_id = eintrag.entry_id
    reg = dr.async_get(g.h.hass)
    alt = reg.async_get_or_create(
        config_entry_id=eintrag.entry_id, identifiers={("sentry_alarm", g.mac)}, sw_version="2.4.0"
    )

    async def auskunft():
        return SimpleNamespace(project_version="2.5.0"), [], [g.dienst]

    g.client.device_info_and_list_entities = auskunft
    for was in ("states", "service_calls", "home_assistant_states"):
        setattr(g.client, f"subscribe_{was}", lambda *_: None)
    await g._verbunden()
    assert reg.async_get(alt.id).sw_version == "2.5.0"
    assert "deprecated" not in caplog.text


async def _schloss(g, **mehr) -> None:
    g.h.hass.states.async_set("lock.nuki", "locked", {"friendly_name": "Nuki"})
    await g.h.a.async_aendere({"schloss": {"entitaet": "lock.nuki", **mehr}})


async def _lage(g, zustand: str) -> str:
    await g.h.setze("lock.nuki", zustand)
    return g.client.letzter("stand")["schloss"]["lage"]


async def test_ohne_schloss_steht_keins_da(g) -> None:
    await ereignis(g, "daten")
    assert g.client.letzter("stand")["schloss"] is None


async def test_zeigt_das_tuerschloss(g) -> None:
    await _schloss(g)
    assert g.client.letzter("stand")["schloss"] == {"lage": "zu", "name": "Tür"}
    assert await _lage(g, "unlocked") == "auf"
    assert await _lage(g, "locked") == "zu"
    assert await _lage(g, "open") == "auf"


async def test_waehrend_das_schloss_dreht_gilt_die_alte_lage(g) -> None:
    await _schloss(g)
    assert await _lage(g, "unlocking") == "zu"
    assert await _lage(g, "unlocked") == "auf"
    assert await _lage(g, "locking") == "auf"
    assert await _lage(g, "locked") == "zu"


async def test_schloss_klemmt_oder_meldet_sich_nicht(g) -> None:
    await _schloss(g)
    assert await _lage(g, "jammed") == "klemmt"
    assert await _lage(g, "unavailable") == "unklar"
    # Dreht es danach, ist die Lage weiter unbekannt, bis es fertig ist
    assert await _lage(g, "locking") == "unklar"
    assert await _lage(g, "locked") == "zu"
    g.h.hass.states.async_remove("lock.nuki")
    await g.h.hass.async_block_till_done()
    assert g.client.letzter("stand")["schloss"]["lage"] == "unklar"


async def test_schloss_heisst_wie_die_tuer(g) -> None:
    g.h.hass.states.async_set("binary_sensor.haustuer", "off", {"friendly_name": "Haustür"})
    await _schloss(g, tuer="binary_sensor.haustuer")
    assert g.client.letzter("stand")["schloss"]["name"] == "Haustür"


async def test_schloss_und_alarm_kommen_zusammen_an(g) -> None:
    await _schloss(g)
    await g.h.tu("alarm_arm_night")
    vorher = len(g.client.gesendet)
    await g.h.setze("lock.nuki", "unlocked")
    neu = [json.loads(w) for x, w in g.client.gesendet[vorher:] if x == "stand"]
    assert (neu[-1]["zustand"], neu[-1]["schloss"]["lage"]) == ("disarmed", "auf")

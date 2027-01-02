"""Licht je Modus: alles aus bis auf ausgewählte, bei Dunkelheit an oder abwechselnd."""

from datetime import datetime, timedelta, timezone
import json

import pytest
from homeassistant.const import EntityCategory
from homeassistant.helpers import entity_registry as er
import voluptuous as vol

from custom_components.sentry_alarm import lights
from custom_components.sentry_alarm.api import async_daten
from custom_components.sentry_alarm.settings import SCHEMA
from test_hub import KUECHE, Aufbau

FLUR, WOHN, BAD, BETT = (f"light.{n}" for n in ("flur", "wohn", "bad", "bett"))
ALLE = (FLUR, WOHN, BAD, BETT)


class Haus(Aufbau):
    def _mit(self, b, d):
        async def f(call):
            e = call.data.get("entity_id")
            e = [e] if isinstance(e, str) else e or []
            for n in e:
                self.rufe.append((b, d, {"entity_id": n}))
                self.hass.states.async_set(n, "on" if d == "turn_on" else "off", self.hass.states.get(n).attributes)
            for n in [n for n in e if n in self.gruppen and d == "turn_off"]:
                for x in self.gruppen[n]:
                    self.hass.states.async_set(x, "off")
        return f

    gruppen: dict = {}

    def an(self):
        return {n for n in ALLE if self.hass.states.get(n).state == "on"}

    async def licht(self, modus="abwesend", nie=(), **k):
        await self.a.async_aendere({"modi": {modus: {"an": True, "gehen": 0, "licht": k}}, "licht": {"nie": list(nie)}})

    async def spaeter(self):
        """Der Wecker klingelt."""
        self.a.lichter._geweckt(None)
        await self.fertig()


@pytest.fixture
def himmel(monkeypatch):
    class Himmel:
        hell = True
        jetzt = datetime(2027, 1, 2, 20, 0, tzinfo=timezone.utc)
    h = Himmel()
    monkeypatch.setattr(lights, "is_up", lambda hass: h.hell)
    monkeypatch.setattr(lights.dt_util, "now", lambda *a: h.jetzt)
    return h


@pytest.fixture
async def h(hass, himmel):
    h = await (await Haus(hass).los()).standard()
    for n in ALLE:
        hass.states.async_set(n, "on")
    return h


async def test_ohne_einstellung_bleibt_alles_wie_es_ist(h):
    await h.tu("alarm_arm_away")
    assert h.an() == set(ALLE) and not h.geschaltet()
    assert "licht" not in h.a.einstellungen["modi"]["abwesend"]


async def test_alle_aus_bis_auf(h):
    await h.licht(aus=True, bis_auf=[FLUR, WOHN])
    await h.tu("alarm_arm_away")
    assert h.an() == {FLUR, WOHN}
    await h.tu("alarm_disarm")
    assert h.an() == {FLUR, WOHN}


async def test_erst_wenn_die_zeit_zum_rausgehen_um_ist(h):
    await h.licht(aus=True)
    await h.a.async_aendere({"modi": {"abwesend": {"gehen": 30}}})
    await h.tu("alarm_arm_away")
    assert h.z() == "arming" and h.an() == set(ALLE)
    await h.a.async_einschalten("abwesend", geprueft=True, sofort=True)
    await h.fertig()
    assert h.z() == "armed_away" and not h.an()


async def test_bei_dunkelheit_an_bei_helligkeit_aus(h, himmel):
    await h.setze(FLUR, "off")
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    await h.tu("alarm_arm_away")
    assert not h.an()
    himmel.hell = False
    await h.spaeter()
    assert h.an() == {FLUR}
    himmel.hell = True
    await h.spaeter()
    assert not h.an()


async def test_im_dunkeln_eingeschaltet_geht_es_gleich_an(h, himmel):
    himmel.hell = False
    await h.setze(FLUR, "off")
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    await h.tu("alarm_arm_away")
    assert h.an() == {FLUR}


async def test_von_hand_geschaltet_bleibt_so(h, himmel):
    himmel.hell = False
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    await h.tu("alarm_arm_away")
    h.a.lichter._schutz = 0
    await h.setze(FLUR, "off")
    await h.setze(BAD, "on")
    await h.spaeter()
    h.a._geaendert()
    await h.fertig()
    assert h.an() == {BAD}


async def test_abwechselnd(h, himmel):
    await h.licht("urlaub", aus=True, bis_auf=[FLUR, WOHN, BAD], dunkel="wechsel", bis="23:30")
    await h.tu("alarm_arm_vacation")
    assert not h.an()  # Tags sind auch die ausgewählten aus
    himmel.hell = False
    vorher = set()
    for _ in range(12):
        await h.spaeter()
        assert len(h.an()) == 1 and h.an() != vorher and h.an() <= {FLUR, WOHN, BAD}
        vorher = h.an()
        h.a._geaendert()
        await h.fertig()
        assert h.an() == vorher  # Noch nicht wieder dran
        rest = h.a.lichter._wechsel - lights.time.time()
        assert 20 * 60 - 5 < rest <= 60 * 60
        h.a.lichter._wechsel = 0
    himmel.jetzt = himmel.jetzt.replace(hour=23, minute=30)
    await h.spaeter()
    assert not h.an()
    himmel.jetzt += timedelta(hours=3)
    await h.spaeter()
    assert not h.an()
    himmel.jetzt = himmel.jetzt.replace(hour=20)
    await h.spaeter()
    assert len(h.an()) == 1


async def test_ein_einzelnes_wechselt_mit_dunkelheit(h, himmel):
    himmel.hell = False
    await h.licht("urlaub", aus=True, bis_auf=[FLUR], dunkel="wechsel")
    await h.tu("alarm_arm_vacation")
    for soll in ({FLUR}, set(), {FLUR}):
        assert h.an() == soll
        h.a.lichter._wechsel = 0
        await h.spaeter()


@pytest.mark.parametrize(("bis", "jetzt", "ende"), [
    ("23:30", (2, 18, 0), (2, 23, 30)),
    ("23:30", (3, 2, 0), (2, 23, 30)),
    ("01:00", (2, 18, 0), (3, 1, 0)),
    ("01:00", (3, 0, 30), (3, 1, 0)),
    ("20:00", (2, 21, 30), (2, 20, 0)),
])
def test_ende_des_abends(bis, jetzt, ende):
    zeit = lambda t, s, m: datetime(2027, 1, t, s, m, tzinfo=timezone.utc)
    assert lights.abend_bis(bis, zeit(*jetzt)) == zeit(*ende)


async def test_gruppen_anzeigen_und_nie_schalten(h):
    hass = h.hass
    hass.states.async_set("light.gruppe", "on", {"entity_id": [WOHN, BAD]})
    hass.states.async_set("light.deconz", "on", {"is_deconz_group": True})
    e = er.async_get(hass).async_get_or_create("light", "x", "1", suggested_object_id="anzeige", entity_category=EntityCategory.CONFIG)
    hass.states.async_set(e.entity_id, "on")
    await h.licht(aus=True, bis_auf=["light.gruppe"], nie=[BETT])
    await h.tu("alarm_arm_away")
    assert h.geschaltet() == [("turn_off", FLUR)]


async def test_nie_schalten_geht_vor(h, himmel):
    himmel.hell = False
    await h.setze(FLUR, "off")
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an", nie=[FLUR])
    await h.tu("alarm_arm_away")
    assert not h.an()


async def test_unbekannte_gruppe_nimmt_licht_mit(h):
    h.hass.states.async_set("light.alle", "on")
    h.gruppen = {"light.alle": [FLUR]}
    await h.licht(aus=True, bis_auf=[FLUR])
    await h.tu("alarm_arm_away")
    assert h.an() == {FLUR}


async def test_nicht_erreichbar_wird_nachgeholt(h, himmel):
    himmel.hell = False
    await h.setze(FLUR, "unavailable")
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    await h.tu("alarm_arm_away")
    assert ("turn_on", FLUR) not in h.geschaltet()
    await h.setze(FLUR, "off")
    assert h.an() == {FLUR}


async def test_alarm_geht_vor(h, himmel):
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    await h.setze(FLUR, "off")
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    assert h.z() == "triggered" and h.hass.states.get("light.l").state == "on"
    himmel.hell = False
    await h.spaeter()
    assert h.hass.states.get("light.l").state == "on" and not h.an()
    await h.tu("alarm_disarm")
    assert not h.an()


async def test_nach_neustart_geht_es_weiter(h, himmel):
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    himmel.hell = False
    await h.tu("alarm_arm_away")
    await h.setze(BAD, "on")
    eintrag = h.hass.config_entries.async_entries("sentry_alarm")[0]
    await h.hass.config_entries.async_unload(eintrag.entry_id)
    himmel.hell = True  # Inzwischen ist es hell
    await h.los()
    assert h.z() == "armed_away"
    assert h.an() == {BAD}  # Das Ausgewählte ging aus, sonst wird nicht noch einmal alles ausgeschaltet


async def test_einstellungen_nur_wenn_noetig_in_der_datei(h):
    await h.licht(aus=True, bis_auf=[FLUR], nie=[BAD])
    d = await async_daten(h.a)
    assert d["licht"]["abwesend"] == {"aus": True, "bis_auf": [FLUR], "dunkel": "nichts", "bis": "23:00"}
    assert d["licht"]["nacht"]["aus"] is False
    await h.licht(aus=False, bis_auf=[])
    gespeichert = await h.a._speicher.async_load()
    text = json.dumps(gespeichert["einstellungen"])
    assert '"licht"' not in text


@pytest.mark.parametrize("falsch", [{"bis": "24:00"}, {"dunkel": "x"}, {"bis_auf": ["switch.a"]}, {"bis_auf": [FLUR, FLUR]}])
def test_ungueltiges(falsch):
    with pytest.raises(vol.Invalid):
        SCHEMA({"modi": {"nacht": {"licht": falsch}}})


async def nachsehen(h):
    """Die Minute ist um."""
    assert h.a.lichter._pruefer
    h.a.lichter._pruefer()
    h.a.lichter._pruefe(None)
    await h.fertig()


async def test_szene_nach_dem_einschalten_wird_einmal_berichtigt(h, himmel):
    himmel.hell = False
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    await h.tu("alarm_arm_away")
    h.a.lichter._schutz = 0
    await h.setze(FLUR, "off")  # Die Szene
    await h.setze(BAD, "on")  # Von Hand
    await nachsehen(h)
    assert h.an() == {FLUR, BAD}
    await h.setze(FLUR, "off")
    h.a._geaendert()
    await h.fertig()
    assert h.an() == {BAD} and h.a.lichter._pruefer is None


async def test_abschliessen_nimmt_licht_mit(h, himmel):
    himmel.hell = False
    await h.licht(aus=True, bis_auf=[FLUR, WOHN], dunkel="an")
    await h.tu("alarm_arm_away")
    h.a.lichter._schutz = 0
    await nachsehen(h)
    await h.setze(WOHN, "off")  # Schon vorher von Hand aus
    h.a.lichter.abgeschlossen()
    await h.setze(FLUR, "off")
    await nachsehen(h)
    assert h.an() == {FLUR}


async def test_abschliessen_im_urlaub(h, himmel):
    himmel.hell = False
    await h.licht("urlaub", bis_auf=[FLUR, WOHN], dunkel="wechsel", bis="23:30")
    await h.tu("alarm_arm_vacation")
    eins = h.a.lichter._an[0]
    await nachsehen(h)
    h.a.lichter.abgeschlossen()
    for n in ALLE:
        await h.setze(n, "off")
    await nachsehen(h)
    assert h.an() == {eins}


async def test_licht_das_nicht_ausging(h):
    await h.licht(aus=True, bis_auf=[FLUR])
    turn_off = h._mit("light", "turn_off")
    async def taub(call):
        h.rufe.append(("light", "turn_off", dict(call.data)))
    h.hass.services.async_register("light", "turn_off", taub)
    await h.tu("alarm_arm_away")
    h.hass.services.async_register("light", "turn_off", turn_off)
    assert h.an() == set(ALLE)
    await nachsehen(h)
    assert h.an() == {FLUR}


async def test_hell_geworden_bleibt_aus(h, himmel):
    himmel.hell = False
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    await h.tu("alarm_arm_away")
    himmel.hell = True
    await h.spaeter()
    await nachsehen(h)
    assert not h.an()


async def test_keine_pruefung_ohne_bedarf(h):
    h.a.lichter.abgeschlossen()
    assert h.a.lichter._pruefer is None
    await h.tu("alarm_arm_away")
    h.a.lichter.abgeschlossen()
    assert h.a.lichter._pruefer is None
    await h.tu("alarm_disarm")
    await h.licht(aus=True, bis_auf=[FLUR])
    await h.tu("alarm_arm_away")
    assert h.a.lichter._pruefer
    await h.tu("alarm_disarm")
    assert h.a.lichter._pruefer is None


async def test_automationen_erfahren_wer_das_licht_regelt(h):
    regelt = lambda: h.hass.states.get("alarm_control_panel.sentry_alarm").attributes["controls_lights"]
    assert regelt() is None
    await h.tu("alarm_arm_away")
    assert regelt() is False
    await h.tu("alarm_disarm")
    await h.licht(aus=True, bis_auf=[FLUR])
    await h.a.async_aendere({"modi": {"abwesend": {"gehen": 30}}})
    await h.tu("alarm_arm_away")
    assert h.z() == "arming" and regelt() is True


async def test_schloss_meldet_das_abschliessen(h, himmel, monkeypatch):
    himmel.hell = False
    h.hass.states.async_set("lock.tuer", "unlocked")
    await h.licht(aus=True, bis_auf=[FLUR], dunkel="an")
    await h.a.async_aendere({"schloss": {"entitaet": "lock.tuer"}})
    await h.tu("alarm_arm_away")
    gemeldet = []
    monkeypatch.setattr(h.a.lichter, "abgeschlossen", lambda: gemeldet.append(1))
    for lage in ("locking", "locked", "unavailable", "locked", "unlocked", "locked"):
        await h.setze("lock.tuer", lage)
    assert len(gemeldet) == 2

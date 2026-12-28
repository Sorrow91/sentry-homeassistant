"""Einzelne Rauchmelder, die Rauch nur als Ereignis melden."""

from datetime import timedelta

import pytest
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from test_hub import h  # noqa: F401

from custom_components.sentry_alarm import api

ARTEN = ["idle_off", "primary_alarm", "secondary_alarm", "intrusion_alarm"]


class Rauch:
    """Hauptsystem und zwei Melder, so wie Bosch Smart Home sie anlegt."""

    def __init__(self, h):  # noqa: F811
        self.h = h
        self.haupt = self._lege_an("binary_sensor", "haupt", "Rauchmelder Wohnung", None, "SMOKE_DETECTION_SYSTEM", "smoke")
        self.oben = self._lege_an("event", "oben", "Schlafzimmer Rauchmelder", "Schlafzimmer", "SD", None)
        self.unten = self._lege_an("event", "unten", "Wohnzimmer Rauchmelder", "Wohnzimmer", "SD", None)

    def _lege_an(self, bereich, kennung, name, raum, modell, klasse):
        hass = self.h.hass
        eintrag = hass.config_entries.async_entries("sentry_alarm")[0]
        g = dr.async_get(hass).async_get_or_create(
            config_entry_id=eintrag.entry_id, identifiers={("test", kennung)}, name=name, model=modell
        )
        if raum:
            dr.async_get(hass).async_update_device(g.id, area_id=ar.async_get(hass).async_get_or_create(raum).id)
        return er.async_get(hass).async_get_or_create(
            bereich, "test", kennung, config_entry=eintrag, device_id=g.id, original_device_class=klasse
        ).entity_id

    async def system(self, wert):
        self.h.hass.states.async_set(self.haupt, wert, {"device_class": "smoke"})
        await self.h.fertig()

    async def melder(self, n, was, vor=0):
        zeit = "unknown" if was is None else (dt_util.utcnow() - timedelta(seconds=vor)).isoformat(timespec="milliseconds")
        self.h.hass.states.async_set(n, zeit, {"event_types": ARTEN, "event_type": was})
        await self.h.fertig()

    async def aufnehmen(self):
        for n in (self.haupt, self.oben, self.unten):
            await api.async_befehl(self.h.a, "sensor_neu", {"id": n})
        await self.h.fertig()

    def gefahren(self):
        return [x["name"] for x in api.zustand(self.h.a)["gefahren"]]


@pytest.fixture
async def r(h):  # noqa: F811
    r = Rauch(h)
    await r.system("off")
    for n in (r.oben, r.unten):
        await r.melder(n, None)
    return r


async def test_einzelne_melder_stehen_zur_auswahl(r):
    vorher = {x["id"]: x for x in (await api.async_daten(r.h.a))["auswahl"]["sensoren"]}
    assert vorher[r.oben] == {"id": r.oben, "name": "Schlafzimmer Rauchmelder", "art": "rauch"}
    await r.aufnehmen()
    d = await api.async_daten(r.h.a)
    assert d["einstellungen"]["sensoren"][r.oben]["art"] == "rauch"
    assert d["sensoren"][r.oben]["lage"] == "zu"
    assert not r.h.a.stumm(r.oben)


async def test_andere_ereignisse_stehen_nicht_zur_auswahl(r):
    r.h.hass.states.async_set("event.taster", "unknown", {"event_types": ["single_press"]})
    assert "event.taster" not in [x["id"] for x in api.auswahl_sensoren(r.h.a)]


@pytest.mark.parametrize("erst", ["system", "melder"])
async def test_der_raum_steht_da_egal_wer_zuerst_meldet(r, erst):
    await r.aufnehmen()
    if erst == "system":
        await r.system("on")
        assert r.gefahren() == ["Rauchmelder Wohnung"]
        await r.melder(r.oben, "primary_alarm")
    else:
        await r.melder(r.oben, "primary_alarm")
        await r.system("on")
    assert r.gefahren() == ["Schlafzimmer"]
    assert r.h.texte()[-1] == ("Rauch erkannt", "Schlafzimmer")
    # Dieselbe Kennung: Die zweite Mitteilung ersetzt die erste
    assert len({d["data"]["tag"] for b, _, d in r.h.rufe if b == "notify"}) == 1


async def test_zwei_raeume(r):
    await r.aufnehmen()
    await r.system("on")
    await r.melder(r.oben, "primary_alarm")
    await r.melder(r.unten, "primary_alarm")
    assert r.gefahren() == ["Schlafzimmer", "Wohnzimmer"]
    assert r.h.texte()[-1] == ("Rauch erkannt", "Schlafzimmer, Wohnzimmer")


@pytest.mark.parametrize("erst", ["system", "melder"])
async def test_entwarnung_kommt_einmal_und_erst_am_ende(r, erst):
    await r.aufnehmen()
    await r.system("on")
    await r.melder(r.oben, "primary_alarm")
    vorher = len(r.h.texte())
    if erst == "system":
        await r.system("off")
    else:
        await r.melder(r.oben, "idle_off")
        assert r.h.texte()[vorher:] == []
        assert r.gefahren() == ["Rauchmelder Wohnung"]
        await r.system("off")
    assert r.gefahren() == []
    assert [t for t, _ in r.h.texte()[vorher:]] == ["Kein Rauch mehr"]


@pytest.mark.parametrize("was", ["secondary_alarm", "intrusion_alarm", "idle_off"])
async def test_mitheulen_und_einbruch_sind_kein_rauch(r, was):
    await r.aufnehmen()
    await r.melder(r.oben, was)
    assert r.gefahren() == []
    assert r.h.texte() == []


async def test_melder_ohne_hauptsystem(r):
    await api.async_befehl(r.h.a, "sensor_neu", {"id": r.oben})
    await r.melder(r.oben, "primary_alarm")
    assert r.gefahren() == ["Schlafzimmer"]
    # Das Hauptsystem beendet ihn auch, wenn es selbst nicht aufgenommen ist
    await r.system("on")
    await r.system("off")
    assert r.gefahren() == []
    assert r.h.texte() == [("Rauch erkannt", "Schlafzimmer"), ("Kein Rauch mehr", "Schlafzimmer")]


async def test_altes_ereignis_nennt_beim_naechsten_rauch_nicht_den_falschen_raum(r):
    await r.aufnehmen()
    await r.melder(r.unten, "primary_alarm", vor=3600)
    assert r.gefahren() == []
    await r.system("on")
    assert r.gefahren() == ["Rauchmelder Wohnung"]
    await r.melder(r.oben, "primary_alarm")
    assert r.gefahren() == ["Schlafzimmer"]


async def test_verbindung_weg_beendet_den_rauch_nicht(r):
    await r.aufnehmen()
    await r.system("on")
    await r.melder(r.oben, "primary_alarm")
    vorher = r.h.texte()
    r.h.hass.states.async_set(r.oben, "unavailable", {"event_types": ARTEN})
    await r.system("unavailable")
    assert r.gefahren() == ["Schlafzimmer"]
    assert r.h.a.stumm(r.oben)
    assert r.h.texte() == vorher


async def test_altes_ereignis_beim_start_ohne_hauptsystem_loest_nichts_aus(r):
    await r.aufnehmen()
    await r.system("unavailable")
    await r.melder(r.oben, "primary_alarm", vor=3600)
    assert r.gefahren() == []
    assert r.h.texte() == []
    # Frischer Rauch zählt auch ohne Hauptsystem
    await r.melder(r.oben, "primary_alarm")
    assert r.gefahren() == ["Schlafzimmer"]

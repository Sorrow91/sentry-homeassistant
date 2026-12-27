"""Einstellungen: Vorgaben, Teiländerungen, Prüfung."""

import pytest
import voluptuous as vol

from custom_components.sentry_alarm.settings import SCHEMA, aendere


def test_vorgaben():
    e = SCHEMA({})
    assert e["modi"]["abwesend"] == {"an": True, "gehen": 60, "kommen": 30}
    assert e["modi"]["nacht"]["gehen"] == 0
    assert e["modi"]["urlaub"]["an"] is False
    assert e["bewegung"]["regel"] == "zwei"


def test_vorgaben_werden_nicht_geteilt():
    SCHEMA({})["alarm"]["sirenen"].append("siren.x")
    assert SCHEMA({})["alarm"]["sirenen"] == []


def test_teilaenderung_laesst_den_rest_stehen():
    e = aendere(SCHEMA({}), {"modi": {"nacht": {"kommen": 45}}})
    assert e["modi"]["nacht"] == {"an": True, "gehen": 0, "kommen": 45}


def test_sensor_dazu_aendern_und_weg():
    e = aendere(SCHEMA({}), {"sensoren": {"binary_sensor.a": {"art": "fenster", "modi": ["nacht"]}}})
    e = aendere(e, {"sensoren": {"binary_sensor.a": {"sofort": False}}})
    assert e["sensoren"]["binary_sensor.a"]["modi"] == ["nacht"]
    assert e["sensoren"]["binary_sensor.a"]["sofort"] is False
    assert aendere(e, {"sensoren": {"binary_sensor.a": None}})["sensoren"] == {}


@pytest.mark.parametrize("teil", [
    {"unbekannt": 1},
    {"modi": {"abwesend": {"gehen": -1}}},
    {"sensoren": {"binary_sensor.a": {"art": "quatsch"}}},
    {"schloss": {"nacht_von": "25:00"}},
])
def test_unsinn_wird_abgelehnt(teil):
    with pytest.raises(vol.Invalid):
        aendere(SCHEMA({}), teil)

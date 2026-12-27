"""Übernahme aus Alarmo."""

from custom_components.sentry_alarm.alarmo import lies
from custom_components.sentry_alarm.settings import SCHEMA, aendere

LEER = {"enabled": False, "exit_time": None, "entry_time": None, "trigger_time": None}


def sensor(name, art, modi, **mehr):
    return {"entity_id": f"binary_sensor.{name}", "type": art, "modes": modi, "use_exit_delay": True,
            "use_entry_delay": True, "always_on": False, "allow_open": False, "auto_bypass": False,
            "auto_bypass_modes": [], "area": "1", "enabled": True, **mehr}


def daten(**anders):
    return {
        "config": {"code_arm_required": False, "code_disarm_required": True},
        "areas": [{"area_id": "1", "name": "Alarmo", "modes": {
            "armed_away": {"enabled": True, "exit_time": 45, "entry_time": 20, "trigger_time": 120},
            "armed_home": {"enabled": True, "exit_time": 0, "entry_time": 15, "trigger_time": 120},
            "armed_night": dict(LEER), "armed_vacation": dict(LEER), "armed_custom_bypass": dict(LEER)}}],
        "sensors": [
            sensor("tuer", "door", ["armed_away", "armed_home"]),
            sensor("fenster", "window", ["armed_away"], use_entry_delay=False, auto_bypass=True, auto_bypass_modes=["armed_away"]),
            sensor("flur", "motion", ["armed_away"], use_entry_delay=False),
            sensor("melder", "environmental", [], always_on=True),
            sensor("nass", "environmental", [], always_on=True),
            sensor("deckel", "tamper", ["armed_away"]),
        ],
        "users": [{"user_id": "x", "name": "Anna", "enabled": True, "code": "geheim"}],
        "automations": [
            {"type": "notification", "enabled": True, "triggers": [{"event": "triggered"}],
             "actions": [{"service": "notify.mobile_app_anna", "entity_id": None, "data": {}}]},
            {"type": "action", "enabled": True, "triggers": [{"event": "triggered"}],
             "actions": [{"service": "siren.turn_on", "entity_id": "siren.flur", "data": {}},
                         {"service": "light.turn_on", "entity_id": "light.flur", "data": {}}]},
            {"type": "action", "enabled": True, "triggers": [{"event": "armed"}],
             "actions": [{"service": "light.turn_on", "entity_id": "light.anders", "data": {}}]},
        ],
        "sensor_groups": [{"group_id": "g", "name": "Bewegung", "entities": ["binary_sensor.flur"], "timeout": 600, "event_count": 2}],
        **anders,
    }


KLASSEN = {"binary_sensor.melder": "smoke", "binary_sensor.nass": "moisture"}


def lade(d=None):
    teil, hinweise = lies(d or daten(), KLASSEN.get)
    return aendere(SCHEMA({}), teil), hinweise


def test_modi_und_zeiten():
    e, _ = lade()
    assert e["modi"]["abwesend"] == {"an": True, "gehen": 45, "kommen": 20}
    assert e["modi"]["zuhause"]["gehen"] == 0
    assert e["modi"]["nacht"]["an"] is False
    assert e["alarm"]["dauer"] == 120


def test_sensoren():
    s = lade()[0]["sensoren"]
    assert s["binary_sensor.tuer"]["art"] == "tuer"
    assert s["binary_sensor.tuer"]["modi"] == ["abwesend", "zuhause"]
    assert (s["binary_sensor.tuer"]["sofort"], s["binary_sensor.tuer"]["umgehen"]) == (False, False)
    assert (s["binary_sensor.fenster"]["sofort"], s["binary_sensor.fenster"]["umgehen"]) == (True, True)
    assert [s[f"binary_sensor.{n}"]["art"] for n in ("flur", "melder", "nass", "deckel")] == ["bewegung", "rauch", "wasser", "manipulation"]


def test_bewegung_ohne_gruppe_loest_schon_bei_einem_raum_aus():
    assert lade(daten(sensor_groups=[]))[0]["bewegung"]["regel"] == "eins"
    b = lade()[0]["bewegung"]
    assert (b["regel"], b["zeit"]) == ("zwei", 600)


def test_sirene_licht_und_handy():
    e, _ = lade()
    assert e["alarm"]["sirenen"] == ["siren.flur"]
    assert e["alarm"]["lichter"] == ["light.flur"]
    assert e["mitteilungen"]["dienste"] == ["notify.mobile_app_anna"]


def test_codes_lassen_sich_nicht_uebernehmen_und_werden_genannt():
    e, hinweise = lade()
    assert e["code"] == {"einschalten": False, "ausschalten": True}
    assert "geheim" not in str(hinweise)
    assert ("codes", ["Anna"]) in hinweise


def test_mehrere_bereiche_werden_genannt():
    d = daten()
    d["areas"].append({**d["areas"][0], "area_id": "2", "name": "Keller"})
    assert ("bereiche", ["Keller"]) in lade(d)[1]

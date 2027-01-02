"""Eigene Modi: anlegen, umbenennen, schalten, löschen."""

from conftest import starte
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
import pytest
from test_device import g  # noqa: F401
from test_hub import FLUR, KUECHE, P, TUER, Aufbau, h  # noqa: F401

import voluptuous as vol

from custom_components.sentry_alarm import api
from custom_components.sentry_alarm.settings import SCHEMA, aendere

HUND = {"name": "Hund", "symbol": "dog", "wie": "abwesend"}
KNOPF = "button.sentry_alarm_hund_einschalten"


async def lege_an(h, **mehr):  # noqa: F811
    m = (await api.async_befehl(h.a, "modus", {**HUND, **mehr}))["id"]
    await h.fertig()
    return m


async def test_uebernimmt_sensoren_und_zeiten(h) -> None:  # noqa: F811
    await h.a.async_aendere({"modi": {"abwesend": {"gehen": 20, "kommen": 40}}})
    m = await lege_an(h)
    e = h.a.einstellungen
    assert e["modi"][m] == {**HUND, "an": True, "gehen": 20, "kommen": 40}
    assert {n for n, s in e["sensoren"].items() if m in s["modi"]} == {KUECHE, TUER, FLUR}
    d = await api.async_daten(h.a)
    assert d["zustand"]["modi"][-1] == m
    assert d["zustand"]["eigene"] == {m: {"name": "Hund", "symbol": "dog", "wie": "abwesend"}}
    assert d["eigene_hoechstens"] == 4


async def test_schaltet_ein_und_heisst_in_ha_wie_der_aehnliche(h) -> None:  # noqa: F811
    m = await lege_an(h, wie="nacht")
    await h.a.async_aendere({"modi": {m: {"gehen": 0}}})
    assert (await h.a.async_einschalten(m, geprueft=True)).ok
    await h.fertig()
    z = h.hass.states.get(P)
    assert (z.state, z.attributes["mode_name"], z.attributes["arm_mode"]) == ("armed_night", "Hund", "armed_night")
    with pytest.raises(ServiceValidationError):
        await api.async_befehl(h.a, "modus_weg", {"id": m})
    with pytest.raises(ServiceValidationError):
        await lege_an(h, name="Katze")


async def test_ohne_bewegung_loest_der_hund_nicht_aus(h) -> None:  # noqa: F811
    await h.a.async_aendere({"bewegung": {"regel": "eins"}})
    m = await lege_an(h)
    await h.a.async_aendere({"modi": {m: {"gehen": 0}}, "sensoren": {FLUR: {"modi": ["abwesend"]}}})
    await h.a.async_einschalten(m, geprueft=True)
    h.hass.states.async_set(FLUR, "on")
    await h.fertig()
    assert h.a.zentrale.zustand == "an"
    h.hass.states.async_set(KUECHE, "on")
    await h.fertig()
    assert h.a.zentrale.zustand == "alarm"


async def test_knopf_kommt_schaltet_und_geht(h) -> None:  # noqa: F811
    m = await lege_an(h)
    await h.a.async_aendere({"modi": {m: {"gehen": 0}}})
    await h.fertig()
    assert h.hass.states.get(KNOPF).attributes["icon"] == "mdi:dog"
    await h.hass.services.async_call("button", "press", {"entity_id": KNOPF}, blocking=True)
    assert (h.a.zentrale.zustand, h.a.zentrale.modus) == ("an", m)
    await h.a.async_ausschalten(geprueft=True)
    await h.a.async_aendere({"modi": {m: {"an": False}}})
    await h.fertig()
    assert h.hass.states.get(KNOPF).state == "unavailable"
    await api.async_befehl(h.a, "modus_weg", {"id": m})
    await h.fertig()
    assert h.hass.states.get(KNOPF) is None
    assert er.async_get(h.hass).async_get(KNOPF) is None
    # Danach lässt sich wieder einer anlegen
    await lege_an(h)
    assert h.hass.states.get(KNOPF)


async def test_knopf_umgeht_den_code_nicht(h) -> None:  # noqa: F811
    await lege_an(h)
    await h.a.async_person({"name": "Anna", "code": "123456"})
    await h.a.async_aendere({"code": {"einschalten": True}})
    with pytest.raises(ServiceValidationError):
        await h.hass.services.async_call("button", "press", {"entity_id": KNOPF}, blocking=True)
    assert h.a.zentrale.zustand == "aus"


async def test_umbenennen_laesst_sensoren_und_zeiten(h) -> None:  # noqa: F811
    m = await lege_an(h)
    await h.a.async_aendere({"sensoren": {FLUR: {"modi": ["abwesend"]}}, "modi": {m: {"gehen": 15}}})
    await api.async_befehl(h.a, "modus", {"id": m, "name": " Katze ", "symbol": "cat", "wie": "zuhause"})
    k = h.a.einstellungen["modi"][m]
    assert (k["name"], k["symbol"], k["wie"], k["gehen"]) == ("Katze", "cat", "zuhause", 15)
    assert m not in h.a.einstellungen["sensoren"][FLUR]["modi"]
    assert h.a.modus_name(m) == "Katze"


async def test_loeschen_raeumt_auf(h) -> None:  # noqa: F811
    m = await lege_an(h)
    await h.a.async_aendere({"schloss": {"gehen": m}})
    assert h.a.einstellungen["schloss"]["gehen"] == m
    await api.async_befehl(h.a, "modus_weg", {"id": m})
    e = h.a.einstellungen
    assert m not in e["modi"] and e["schloss"]["gehen"] is None
    assert all(m not in s["modi"] for s in e["sensoren"].values())
    assert not (await h.a.async_einschalten(m, geprueft=True)).ok


@pytest.mark.parametrize("name", ["", "   ", "Dreizehn Zeic", "Hund 🐶", "Собака", "Tōkyō", 5, None])
async def test_name_muss_aufs_display_passen(h, name) -> None:  # noqa: F811
    with pytest.raises(ServiceValidationError) as f:
        await lege_an(h, name=name)
    assert f.value.translation_key == "modus_name"


async def test_grenzen(h) -> None:  # noqa: F811
    for falsch in ({"symbol": "skull"}, {"wie": "urlaub"}, {"id": "eigen_000000"}, {"id": "nacht"}):
        with pytest.raises(ServiceValidationError):
            await lege_an(h, **falsch)
    await lege_an(h)
    for doppelt in ("hund", "NACHT"):
        with pytest.raises(ServiceValidationError) as f:
            await lege_an(h, name=doppelt)
        assert f.value.translation_key == "modus_vergeben"
    for name in ("Großeltern", "Gartenarbeit", "Mu\u0308ll"):
        await lege_an(h, name=name)
    with pytest.raises(ServiceValidationError) as f:
        await lege_an(h, name="Fünfter")
    assert f.value.translation_key == "modus_zu_viele"
    assert [k["name"] for k in h.a.eigene.values()] == ["Hund", "Großeltern", "Gartenarbeit", "Müll"]


async def test_neuer_melder_kommt_nur_mit_wo_schon_einer_ist(h) -> None:  # noqa: F811
    hund, fest = await lege_an(h), await lege_an(h, name="Party")
    await h.a.async_aendere({"sensoren": {FLUR: {"modi": ["abwesend", fest]}}})
    for art in ("motion", "window"):
        h.hass.states.async_set(f"binary_sensor.neu_{art}", "off", {"device_class": art})
        await api.async_sensoren_neu(h.a, [f"binary_sensor.neu_{art}"])
    s = h.a.einstellungen["sensoren"]
    assert s["binary_sensor.neu_motion"]["modi"] == ["abwesend", "urlaub", fest]
    assert hund in s["binary_sensor.neu_window"]["modi"]


async def test_ueberlebt_einen_neustart(h, pfad) -> None:  # noqa: F811
    m = await lege_an(h)
    await h.a.async_aendere({"modi": {m: {"gehen": 0}}})
    await h.a.async_einschalten(m, geprueft=True)
    await h.fertig()
    await h.hass.async_stop(force=True)
    hass = await starte(pfad)
    try:
        n = await Aufbau(hass).los()
        assert (n.a.zentrale.zustand, n.a.zentrale.modus, n.a.modus_name(m)) == ("an", m, "Hund")
        assert hass.states.get(KNOPF)
    finally:
        await hass.async_stop(force=True)


def test_einstellungen_ohne_den_modus_raeumen_auf() -> None:
    e = SCHEMA({"sensoren": {"binary_sensor.a": {"art": "fenster", "modi": ["nacht", "eigen_abcdef"]}},
                "schloss": {"gehen": "eigen_abcdef"}})
    assert e["sensoren"]["binary_sensor.a"]["modi"] == ["nacht"]
    assert e["schloss"]["gehen"] is None
    with pytest.raises(vol.Invalid):
        aendere(e, {"modi": {"nacht": None}})
    with pytest.raises(vol.Invalid):
        aendere(e, {"modi": {"eigen_abcdef": {"an": True}}})


async def test_geraet_bekommt_eigene_modi_nur_mit_passender_firmware(g) -> None:  # noqa: F811
    m = await lege_an(g.h)
    await g.h.a.async_aendere({"modi": {m: {"gehen": 0}}})
    for version, kennt in (("2.9.0", False), ("", False), ("2.10.0", True)):
        g.version = version
        s = g._stand()
        assert (m in s["modi"], s["eigene"] == [{"id": m, "name": "Hund", "symbol": "dog", "wie": "abwesend"}]) == (kennt, kennt)
    await g._ereignis(f"scharf_{m}", 0, "")
    s = g._stand()
    assert (s["zustand"], s["modus"]) == ("armed_away", m)
    g.version = "2.9.0"
    assert (g._stand()["zustand"], g._stand()["modus"]) == ("armed_away", "")


async def test_ringfarbe(h) -> None:  # noqa: F811
    m = await lege_an(h, farbe=113)
    k = lambda: h.a.einstellungen["modi"][m]  # noqa: E731
    d = await api.async_daten(h.a)
    assert d["zustand"]["eigene"] == {m: {"name": "Hund", "symbol": "dog", "wie": "abwesend", "farbe": 113}}
    assert d["ringfarbe"] is True
    # Die Seite am Gerät mit älterer Firmware schickt keine Farbe mit
    await api.async_befehl(h.a, "modus", {**HUND, "id": m, "name": "Bello"})
    assert (k()["name"], k()["farbe"]) == ("Bello", 113)
    # So ändert sie die Seite „Farben der Modi“ am Gerät
    await api.async_befehl(h.a, "aendere", {"teil": {"modi": {m: {"farbe": 20}}}})
    assert (k()["name"], k()["farbe"]) == ("Bello", 20)
    await api.async_befehl(h.a, "aendere", {"teil": {"modi": {m: {"farbe": None}}}})
    assert k()["name"] == "Bello" and "farbe" not in k()
    await api.async_befehl(h.a, "modus", {**HUND, "id": m, "farbe": None})
    assert "farbe" not in k()
    for falsch in (-1, 181, "rot", 1.5):
        with pytest.raises(ServiceValidationError):
            await api.async_befehl(h.a, "modus", {**HUND, "id": m, "farbe": falsch})
    await api.async_befehl(h.a, "modus", {**HUND, "id": m, "farbe": 0})
    assert k()["farbe"] == 0

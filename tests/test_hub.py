"""Die Anlage in einem echten Home Assistant."""

import asyncio
from types import SimpleNamespace

import pytest
from conftest import starte
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange, ConfigEntryState
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send

P = "alarm_control_panel.sentry_alarm"
KUECHE, TUER, RAUCH, FLUR = (f"binary_sensor.{n}" for n in ("kueche", "tuer", "rauch", "flur"))


class Aufbau:
    def __init__(self, hass):
        self.hass, self.rufe = hass, []
        for bereich, dienst in (("notify", "mobile_app_anna"), ("siren", "turn_on"), ("siren", "turn_off"),
                                ("light", "turn_on"), ("light", "turn_off")):
            hass.services.async_register(bereich, dienst, self._mit(bereich, dienst))

    def _mit(self, b, d):
        async def f(call):
            self.rufe.append((b, d, dict(call.data)))
            e = call.data.get("entity_id")
            if e:
                self.hass.states.async_set(e, "on" if d == "turn_on" else "off")
        return f

    async def los(self):
        for n in (KUECHE, TUER, RAUCH, FLUR):
            if not self.hass.states.get(n):
                self.hass.states.async_set(n, "off")
        for n in ("siren.s", "light.l"):
            self.hass.states.async_set(n, "off")
        eintraege = self.hass.config_entries.async_entries("sentry_alarm")
        if not eintraege:
            r = await self.hass.config_entries.flow.async_init("sentry_alarm", context={"source": "user"})
            r = await self.hass.config_entries.flow.async_configure(r["flow_id"], {})
            assert r["type"] == "create_entry", r
        else:
            await self.hass.config_entries.async_setup(eintraege[0].entry_id)
        await self.fertig()
        self.a = self.hass.config_entries.async_entries("sentry_alarm")[0].runtime_data
        return self

    async def fertig(self):
        await self.hass.async_block_till_done()

    async def standard(self):
        await self.a.async_aendere({
            "sensoren": {
                KUECHE: {"art": "fenster", "modi": ["abwesend"]},
                TUER: {"art": "tuer", "modi": ["abwesend", "nacht"], "sofort": False, "umgehen": False},
                RAUCH: {"art": "rauch"},
                FLUR: {"art": "bewegung", "modi": ["abwesend"], "raum": "Flur"},
            },
            "modi": {"abwesend": {"gehen": 0, "kommen": 1}},
            "alarm": {"sirenen": ["siren.s"], "lichter": ["light.l"]},
            "mitteilungen": {"dienste": ["notify.mobile_app_anna"]},
        })
        return self

    def z(self):
        return self.hass.states.get(P).state

    async def setze(self, n, w):
        self.hass.states.async_set(n, w)
        await self.fertig()

    async def tu(self, was, **d):
        await self.hass.services.async_call("alarm_control_panel", was, {"entity_id": P, **d}, blocking=True)
        await self.fertig()

    def texte(self):
        return [(d["title"], d["message"]) for b, _, d in self.rufe if b == "notify"]

    def geschaltet(self):
        return [(d, x["entity_id"]) for b, d, x in self.rufe if b != "notify"]


@pytest.fixture
async def h(hass):
    return await (await Aufbau(hass).los()).standard()


async def test_einbruch_mit_sirene_licht_und_mitteilung(h):
    await h.tu("alarm_arm_away")
    assert h.z() == "armed_away"
    await h.setze(KUECHE, "on")
    assert h.z() == "triggered"
    assert h.geschaltet() == [("turn_on", "siren.s"), ("turn_on", "light.l")]
    assert h.texte() == [("Alarm", "kueche")]
    daten = [d for b, _, d in h.rufe if b == "notify"][0]["data"]
    assert daten["push"]["interruption-level"] == "critical"
    await h.tu("alarm_disarm")
    assert h.z() == "disarmed"
    assert h.geschaltet()[2:] == [("turn_off", "siren.s"), ("turn_off", "light.l")]


async def test_licht_das_schon_an_war_bleibt_an(h):
    await h.setze("light.l", "on")
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    await h.tu("alarm_disarm")
    assert h.geschaltet() == [("turn_on", "siren.s"), ("turn_off", "siren.s")]


async def test_zeit_zum_ausschalten_laeuft_wirklich_ab(h):
    await h.tu("alarm_arm_away")
    await h.setze(TUER, "on")
    assert h.z() == "pending"
    await asyncio.sleep(1.2)
    await h.fertig()
    assert h.z() == "triggered"


async def test_offene_tuer_nennt_den_grund(h):
    await h.setze(TUER, "on")
    with pytest.raises(ServiceValidationError) as e:
        await h.tu("alarm_arm_night")
    assert e.value.translation_key == "abgelehnt_offen"
    assert e.value.translation_placeholders == {"offen": "tuer"}


async def test_sirene_ohne_verbindung_kommt_nach(h):
    await h.setze("siren.s", "unavailable")
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    assert h.geschaltet() == [("turn_on", "light.l")]
    await h.setze("siren.s", "off")
    assert h.geschaltet()[1:] == [("turn_on", "siren.s")]
    # Kurz ohne Strom: Danach ist sie aus und muss wieder an
    await h.setze("siren.s", "unavailable")
    await h.setze("siren.s", "off")
    assert h.geschaltet()[2:] == [("turn_on", "siren.s")]
    await h.tu("alarm_disarm")
    assert h.hass.states.get("siren.s").state == "off"


async def test_sirene_ohne_verbindung_geht_spaeter_aus(h):
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    await h.setze("siren.s", "unavailable")
    await h.tu("alarm_disarm")
    assert h.geschaltet()[2:] == [("turn_off", "light.l")]
    await h.setze("siren.s", "on")
    assert h.geschaltet()[3:] == [("turn_off", "siren.s")]


async def test_entfernte_sirene_geht_trotzdem_noch_aus(h):
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    await h.setze("siren.s", "unavailable")
    await h.tu("alarm_disarm")
    await h.a.async_aendere({"alarm": {"sirenen": []}})
    assert ("turn_off", "siren.s") not in h.geschaltet()
    await h.setze("siren.s", "on")
    assert h.geschaltet()[-1] == ("turn_off", "siren.s")


async def test_von_hand_ausgemachte_sirene_bleibt_aus(h):
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    await h.setze("siren.s", "off")
    await h.setze(FLUR, "on")
    assert h.geschaltet() == [("turn_on", "siren.s"), ("turn_on", "light.l")]


async def test_rauch_bei_ausgeschaltetem_alarm(h):
    await h.setze(RAUCH, "on")
    assert h.hass.states.get("binary_sensor.sentry_alarm_gefahr").state == "on"
    await h.setze(RAUCH, "off")
    assert h.texte() == [("Rauch erkannt", "rauch"), ("Kein Rauch mehr", "rauch")]
    assert h.geschaltet() == []


async def test_sirene_bei_rauch_auf_wunsch_und_ausschalten_macht_sie_still(h):
    await h.a.async_aendere({"alarm": {"sirene_bei_gefahr": True}})
    await h.setze(RAUCH, "on")
    assert h.geschaltet() == [("turn_on", "siren.s")]
    await h.tu("alarm_disarm")
    assert h.geschaltet()[1:] == [("turn_off", "siren.s")]


async def test_geloeschter_rauchmelder_haelt_die_gefahr_nicht_fest(h):
    await h.a.async_aendere({"alarm": {"sirene_bei_gefahr": True}})
    await h.setze(RAUCH, "on")
    await h.a.async_aendere({"sensoren": {RAUCH: None}})
    await h.fertig()
    assert h.hass.states.get("binary_sensor.sentry_alarm_gefahr").state == "off"
    assert h.geschaltet() == [("turn_on", "siren.s"), ("turn_off", "siren.s")]
    assert h.texte() == [("Rauch erkannt", "rauch")]


async def test_code_noetig_erst_mit_person(h):
    await h.tu("alarm_arm_away")
    await h.tu("alarm_disarm")
    await h.a.async_person({"name": "Anna", "code": "1234"})
    await h.tu("alarm_arm_away")
    assert h.hass.states.get(P).attributes["code_format"] == "number"
    with pytest.raises(ServiceValidationError):
        await h.tu("alarm_disarm")
    with pytest.raises(ServiceValidationError):
        await h.tu("alarm_disarm", code="9999")
    assert h.z() == "armed_away"
    await h.tu("alarm_disarm", code="1234")
    assert h.z() == "disarmed"
    assert h.hass.states.get(P).attributes["changed_by"] == "Anna"


async def test_gleicher_code_nur_einmal(h):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    with pytest.raises(ServiceValidationError):
        await h.a.async_person({"name": "Ben", "code": "1234"})


async def test_einstellungen_nur_bei_ausgeschaltetem_alarm(h):
    await h.tu("alarm_arm_away")
    with pytest.raises(ServiceValidationError):
        await h.a.async_aendere({"sensoren": {KUECHE: None}})


async def test_neustart_mit_eingeschaltetem_alarm(h, pfad):
    await h.tu("alarm_arm_away")
    await h.hass.async_stop(force=True)
    neu = await starte(pfad)
    n = Aufbau(neu)
    neu.states.async_set(KUECHE, "off")
    await n.los()
    assert n.z() == "armed_away"
    await n.setze(KUECHE, "on")
    assert n.z() == "triggered"
    await neu.async_stop(force=True)


async def test_sirene_geht_nach_stromausfall_wieder_an(h, pfad):
    """Home Assistant und Sirene waren zusammen ohne Strom, der Alarm läuft weiter."""
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    await h.hass.async_stop(force=True)
    neu = await starte(pfad)
    n = Aufbau(neu)
    neu.states.async_set("siren.s", "off")
    await n.los()
    assert n.z() == "triggered"
    assert ("turn_on", "siren.s") in n.geschaltet()
    await neu.async_stop(force=True)


async def test_andere_mitteilungsdienste_bekommen_keine_handydaten(h):
    async def f(call):
        h.rufe.append(("notify", "ntfy", dict(call.data)))
    h.hass.services.async_register("notify", "ntfy", f, supports_response=SupportsResponse.NONE)
    await h.a.async_aendere({"mitteilungen": {"dienste": ["notify.ntfy"]}})
    await h.setze(RAUCH, "on")
    assert "data" not in h.rufe[-1][2]


async def test_stummer_sensor_wird_einmal_gemeldet(h, monkeypatch):
    from custom_components.sentry_alarm import watch
    monkeypatch.setattr(watch, "STUMM_NACH", 0)
    await h.setze(KUECHE, "unavailable")
    h.a.waechter.sieh_nach()
    h.a.waechter.sieh_nach()
    await h.fertig()
    assert h.texte() == [("Meldet sich nicht", "kueche")]


async def test_ohne_kamera_oeffnet_antippen_nur_die_app(h):
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    assert "url" not in [d["data"] for b, _, d in h.rufe if b == "notify"][0]


@pytest.fixture
def kamera(h, monkeypatch, pfad):
    """Kamera, die erst nach ein paar Anfragen ein neues Bild hat."""
    from custom_components.sentry_alarm import messages
    from homeassistant.components import camera
    k = SimpleNamespace(bild=b"alt", fragen=0)

    async def hole(hass, kamera, **_):
        k.fragen += 1
        return camera.Image("image/jpeg", k.bild)
    monkeypatch.setattr(camera, "async_get_image", hole)
    monkeypatch.setattr(messages, "BILD_ALLE", 0.01)
    h.hass.config.media_dirs = {"local": str(pfad / "media")}

    def geschickt():
        aus = []
        for b, _, d in h.rufe:
            if b == "notify" and "image" in d["data"]:
                datei = pfad / "media" / d["data"]["image"].removeprefix("/media/local/")
                aus.append((d["title"], d["message"], datei.read_bytes()))
        return aus
    k.geschickt = geschickt
    return k


async def loese_aus(h):
    await h.a.async_aendere({"alarm": {"kameras": ["camera.tuer"]}})
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")


async def test_altes_kamerabild_wird_nicht_geschickt(h, kamera):
    await loese_aus(h)
    await asyncio.sleep(0.1)
    assert kamera.fragen > 2
    assert kamera.geschickt() == []
    assert h.a.mitteilungen.bild_kommt
    kamera.bild = b"neu"
    await asyncio.sleep(0.1)
    await h.fertig()
    assert kamera.geschickt() == [("Alarm", "kueche", b"neu")]
    assert h.a.mitteilungen.bild_kommt is None
    # Antippen öffnet das Bild, auf dem iPhone mit „url“, auf Android mit „clickAction“
    alarm = [d["data"] for b, _, d in h.rufe if b == "notify" and d["title"] == "Alarm"]
    assert len(alarm) == 2
    assert {(d["url"], d["clickAction"]) for d in alarm} == {("/sentry/bild", "/sentry/bild")}


async def test_neues_kamerabild_kommt_auch_nach_dem_ausschalten(h, kamera):
    await loese_aus(h)
    await h.tu("alarm_disarm")
    await asyncio.sleep(0.1)
    assert kamera.geschickt() == []
    kamera.bild = b"neu"
    await asyncio.sleep(0.1)
    await h.fertig()
    assert kamera.geschickt() == [("Bild vom Alarm", "kueche", b"neu")]


async def test_ohne_neues_kamerabild_kommt_das_alte_mit_hinweis(h, kamera, monkeypatch):
    from custom_components.sentry_alarm import messages
    monkeypatch.setattr(messages, "BILD_BIS", 0.1)
    await loese_aus(h)
    await asyncio.sleep(0.3)
    await h.fertig()
    assert kamera.geschickt() == [("Alarm", "Älteres Bild, kueche", b"alt")]
    assert h.a.mitteilungen.bild_kommt is None


async def test_schloss_ohne_nuki_schaltet_aus(h):
    await h.setze("lock.tuer", "locked")
    await h.a.async_aendere({"schloss": {"entitaet": "lock.tuer", "tuer": TUER}})
    await h.tu("alarm_arm_away")
    await h.setze("lock.tuer", "unlocked")
    assert h.z() == "disarmed"
    assert h.hass.states.get(P).attributes["changed_by"] == "Schloss"


async def test_alarm_steht_nicht_doppelt_im_namen(hass):
    await Aufbau(hass).los()
    assert hass.states.get(P).attributes["friendly_name"] == "Sentry Alarm"


async def test_jeder_weitere_rauchmelder_macht_wieder_laerm(h):
    zweiter = "binary_sensor.rauch_oben"
    await h.setze(zweiter, "off")
    await h.a.async_aendere({"alarm": {"sirene_bei_gefahr": True}, "sensoren": {zweiter: {"art": "rauch"}}})
    await h.setze(RAUCH, "on")
    await h.tu("alarm_disarm")
    assert h.hass.states.get("siren.s").state == "off"
    await h.setze(zweiter, "on")
    assert h.hass.states.get("siren.s").state == "on"


async def test_rauch_waehrend_des_alarms_ist_nach_dem_ausschalten_still(h):
    await h.a.async_aendere({"alarm": {"sirene_bei_gefahr": True}})
    await h.tu("alarm_arm_away")
    await h.setze(KUECHE, "on")
    await h.setze(RAUCH, "on")
    assert h.hass.states.get("siren.s").state == "on"
    await h.tu("alarm_disarm")
    assert h.hass.states.get("siren.s").state == "off"


async def test_ohne_code_ist_kein_fehlversuch(h):
    await h.a.async_person({"name": "Anna", "code": "1234"})
    await h.tu("alarm_arm_away")
    for _ in range(5):
        with pytest.raises(ServiceValidationError) as e:
            await h.tu("alarm_disarm")
        assert e.value.translation_key == "code_fehlt"
    await h.tu("alarm_disarm", code="1234")
    assert h.z() == "disarmed"


async def test_falscher_code_ohne_not_sperrt_nicht_und_verraet_nichts(h):
    """Der Name im Verlauf darf nicht zeigen, welcher Code stimmt. Ausschalten geht trotzdem weiter."""
    await h.a.async_person({"name": "Anna", "code": "1234"})
    for _ in range(5):
        await h.tu("alarm_arm_away", code="9999")
    await h.tu("alarm_arm_away", code="1234")
    assert h.hass.states.get(P).attributes["changed_by"] != "Anna"
    await h.tu("alarm_disarm", code="1234")
    assert h.z() == "disarmed"


@pytest.mark.parametrize("wert", ["inf", "-inf", "nan", "1e999"])
async def test_unsinnige_batterie_verhindert_das_einschalten_nicht(h, wert):
    eintrag = h.hass.config_entries.async_entries("sentry_alarm")[0]
    geraet = dr.async_get(h.hass).async_get_or_create(config_entry_id=eintrag.entry_id, identifiers={("test", "k")})
    reg = er.async_get(h.hass)
    fenster = reg.async_get_or_create("binary_sensor", "test", "k", device_id=geraet.id)
    akku = reg.async_get_or_create("sensor", "test", "k2", device_id=geraet.id, original_device_class="battery")
    await h.setze(fenster.entity_id, "off")
    await h.setze(akku.entity_id, wert)
    await h.a.async_aendere({"sensoren": {fenster.entity_id: {"art": "fenster", "modi": ["abwesend"]}}})
    await h.tu("alarm_arm_away")
    assert h.z() == "armed_away"


async def test_geloeschte_person_bekommt_keinen_code_mehr(h):
    p = await h.a.async_person({"name": "Anna", "code": "1234"})
    await h.a.async_person_weg(p["id"])
    with pytest.raises(ServiceValidationError):
        await h.a.async_person({"id": p["id"], "code": "5678"})
    assert h.a.buch["personen"] == []


async def _nuki(h):
    eintrag = h.hass.config_entries.async_entries("sentry_alarm")[0]
    nuki = dr.async_get(h.hass).async_get_or_create(
        config_entry_id=eintrag.entry_id, identifiers={("mqtt", "nuki_1A2B3C4D")}, manufacturer="Nuki"
    )
    schloss = er.async_get(h.hass).async_get_or_create("lock", "mqtt", "x", device_id=nuki.id)
    await h.a.async_aendere({"schloss": {"entitaet": schloss.entity_id}})
    return eintrag, schloss


async def test_schloss_verbindet_sich_sobald_mqtt_laeuft(h, monkeypatch):
    from homeassistant.components import mqtt

    laeuft, themen, ab = False, [], []

    async def abo(_hass, thema, _ruf, *_):
        if not laeuft:
            raise HomeAssistantError("aus")
        themen.append(thema)
        return lambda: ab.append(thema)

    monkeypatch.setattr(mqtt, "async_subscribe", abo)
    await _nuki(h)

    async def melde(domain, state):
        async_dispatcher_send(
            h.hass,
            SIGNAL_CONFIG_ENTRY_CHANGED,
            ConfigEntryChange.UPDATED,
            SimpleNamespace(domain=domain, state=state),
        )
        await h.hass.async_block_till_done()

    await melde("mqtt", ConfigEntryState.LOADED)  # Klappt noch nicht, wartet weiter
    laeuft = True
    await melde("mqtt", ConfigEntryState.SETUP_IN_PROGRESS)
    await melde("anderes", ConfigEntryState.LOADED)
    assert themen == []
    await melde("mqtt", ConfigEntryState.LOADED)
    await melde("mqtt", ConfigEntryState.LOADED)
    assert themen == ["nuki/1A2B3C4D/lockActionEvent"]  # Nur einmal, sonst schaltet jede Bedienung doppelt
    h.a.schloss.stop()
    assert ab == themen


async def test_abgewaehltes_schloss_verbindet_sich_nicht_mehr(h, monkeypatch):
    from homeassistant.components import mqtt

    themen = []

    async def abo(_hass, thema, _ruf, *_):
        themen.append(thema)
        raise HomeAssistantError("aus")

    monkeypatch.setattr(mqtt, "async_subscribe", abo)
    await _nuki(h)
    await h.a.async_aendere({"schloss": {"entitaet": None}})
    async_dispatcher_send(
        h.hass,
        SIGNAL_CONFIG_ENTRY_CHANGED,
        ConfigEntryChange.UPDATED,
        SimpleNamespace(domain="mqtt", state=ConfigEntryState.LOADED),
    )
    await h.hass.async_block_till_done()
    assert len(themen) == 1


async def test_ohne_mqtt_laeuft_die_anlage_trotzdem(h):
    eintrag, schloss = await _nuki(h)
    assert h.a.schloss.nuki_kennung(schloss.entity_id) == "1A2B3C4D"
    await h.tu("alarm_arm_away")
    await h.setze(TUER, "on")
    assert h.z() == "pending"
    # Der Countdown läuft über den Neustart weiter
    await h.hass.config_entries.async_unload(eintrag.entry_id)
    await h.los()
    await asyncio.sleep(1.3)
    await h.fertig()
    assert h.z() == "triggered"

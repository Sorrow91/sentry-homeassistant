"""Was die Seiten brauchen, in Home Assistant und am Gerät dasselbe."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
import time
from typing import Any

import voluptuous as vol

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from . import names
from .const import ANLAGE, ANLAGE_NEU, DOMAIN, FIRMWARE_EIGENE, FIRMWARE_FARBE, FIRMWARE_MIN
from .hub import Anlage
from .settings import EIGENE_MAX, licht
from .smoke import ist_melder

_ART = {
    "window": "fenster",
    "garage_door": "tuer",
    "door": "tuer",
    "opening": "fenster",
    "lock": "sonstige",
    "vibration": "sonstige",
    "motion": "bewegung",
    "occupancy": "bewegung",
    "presence": "bewegung",
    "moving": "bewegung",
    "smoke": "rauch",
    "moisture": "wasser",
    "gas": "gas",
    "carbon_monoxide": "gas",
    "tamper": "manipulation",
}
# Was auf den Seiten unter derselben Überschrift steht
_GRUPPE = {"sonstige": "fenster", "wasser": "rauch", "gas": "rauch"}


def _art(z: State | None) -> str | None:
    """Welche Art von Sensor das ist, None ohne passende."""
    if ist_melder(z):
        return "rauch"
    return _ART.get(z.attributes.get("device_class") or "") if z else None


@callback
def auswahl_sensoren(a: Anlage) -> list[dict[str, str]]:
    """Sensoren, die sich eignen und noch nicht dabei sind."""
    gefunden = [
        {"id": z.entity_id, "name": names.name(a.hass, z.entity_id), "art": art}
        for z in a.hass.states.async_all(("binary_sensor", "event"))
        if z.entity_id not in a.einstellungen["sensoren"]
        and not z.entity_id.startswith("binary_sensor.sentry_")
        and (art := _art(z))
    ]
    return sorted(gefunden, key=lambda x: names.alphabet(x["name"]))


async def async_sensoren_neu(a: Anlage, ids: list[str], modus: str | None = None) -> None:
    """Sensoren mit passenden Vorgaben aufnehmen, auf Wunsch nur für einen Modus."""
    if ids:
        nur = {"modi": [vol.In(a.modi)(modus)]} if modus else {}
        await a.async_aendere({"sensoren": {n: _vorgabe(a, n) | nur for n in ids}})


def _eindeutig(hass: HomeAssistant, liste: list[dict[str, str]]) -> list[dict[str, str]]:
    """Bei gleichen Namen steht der Raum dabei, sonst die Entität."""

    def doppelt(namen: list[str]) -> set[str]:
        return {n for n, zahl in Counter(namen).items() if zahl > 1}

    gleich = doppelt([x["name"] for x in liste])
    mit_raum = {
        x["id"]: f"{x['name']} ({r})" if x["name"] in gleich and (r := names.raum(hass, x["id"])) else x["name"]
        for x in liste
    }
    immer_noch = doppelt(list(mit_raum.values()))
    fertig = [
        x | {"name": f"{x['name']} ({x['id']})" if mit_raum[x["id"]] in immer_noch else mit_raum[x["id"]]}
        for x in liste
    ]
    return sorted(fertig, key=lambda x: names.alphabet(x["name"]))


@callback
def _auswahl(a: Anlage) -> dict[str, Any]:
    """Alles, was sich in Home Assistant dafür eignet."""
    hass = a.hass

    def liste(*bereiche: str) -> list[dict[str, str]]:
        return _eindeutig(
            hass, [{"id": z.entity_id, "name": z.name} for b in bereiche for z in hass.states.async_all(b)]
        )

    kontakte = [
        {"id": z.entity_id, "name": names.voller_name(hass, z.entity_id)}
        for z in hass.states.async_all("binary_sensor")
        if z.attributes.get("device_class") in ("door", "opening", "window")
    ]
    dienste = [
        {"id": f"notify.{d}", "name": d.removeprefix("mobile_app_").replace("_", " ").title()}
        for d in hass.services.async_services_for_domain("notify")
        if d not in ("send_message", "persistent_notification", "notify")
    ]
    return {
        "sensoren": auswahl_sensoren(a),
        "kontakte": _eindeutig(hass, kontakte),
        "sirenen": liste("siren"),
        "schalter": liste("switch"),
        "lichter": liste("light"),
        "kameras": liste("camera"),
        "saugroboter": liste("vacuum"),
        "schloesser": liste("lock"),
        "dienste": sorted(dienste, key=lambda x: names.alphabet(x["name"])),
    }


@callback
def zustand(a: Anlage) -> dict[str, Any]:
    """Lage der Anlage, wie sie Karte und Gerät zeigen."""
    z = a.zentrale

    def namen(liste: list[str]) -> list[str]:
        return list(dict.fromkeys(names.name(a.hass, n) for n in liste))

    def mit(arten: tuple[str, ...], soll: str) -> list[str]:
        return namen(
            [
                n
                for n, s in a.einstellungen["sensoren"].items()
                if s["an"] and s["art"] in arten and a.lage(n) == soll
            ]
        )

    return {
        "zustand": z.zustand,
        "modus": z.modus,
        "seit": z.seit,
        "dauer": z.dauer,
        "wer": z.wer,
        "ausloeser": namen(z.ausloeser),
        "umgangen": namen(z.umgangen),
        "gefahren": [
            {"name": names.name(a.hass, n), "art": a.einstellungen["sensoren"][n]["art"]}
            for n in a.rauchmelder.gefahren()
            if n in a.einstellungen["sensoren"]
        ],
        "fenster": mit(("fenster", "sonstige"), "offen"),
        "tueren": mit(("tuer",), "offen"),
        "bewegung": mit(("bewegung",), "offen"),
        "unklar": mit(("fenster", "tuer", "sonstige"), "unklar"),
        "bewegung_unklar": mit(("bewegung",), "unklar"),
        "modi": [m for m in a.modi if a.einstellungen["modi"][m]["an"]],
        "offen_fuer": {m: namen(z.offen_fuer(m)) for m in a.modi},
        "eigene": {m: {x: k[x] for x in ("name", "symbol", "wie", "farbe") if x in k} for m, k in a.eigene.items()},
        "code_ein": a.code_noetig("einschalten"),
        "code_aus": a.code_noetig("ausschalten"),
        "gesperrt": a.pruefer.gesperrt,
        "bild": a.mitteilungen.letztes_bild,
        "bild_kommt": a.mitteilungen.bild_kommt,
        # „saugroboter“ lesen Geräte mit älterer Firmware
        "saugroboter": {n: a.sauger(n) for n in a.einstellungen["bewegung"]["saugroboter"]},
        "sauger": {n: a.sauger_genau(n) for n in a.einstellungen["bewegung"]["saugroboter"]},
    }


@callback
def braucht(version: str, mindestens: str) -> str:
    """Welche Version es mindestens sein müsste, leer wenn es passt oder die Version unbekannt ist."""
    try:
        zu_alt = [int(x) for x in version.split(".")] < [int(x) for x in mindestens.split(".")]
    except ValueError:
        return ""
    return mindestens if zu_alt else ""


def _geraete(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Gekoppelte Sentrys, auch gerade nicht erreichbare."""
    liste = []
    for e in hass.config_entries.async_entries(DOMAIN):
        if e.data.get("art") == "geraet":
            g = getattr(e, "runtime_data", None)
            version = g.version if g else ""
            liste.append(
                {
                    "name": e.title,
                    "verbunden": bool(g and g.verbunden),
                    "version": version,
                    "braucht": braucht(version, FIRMWARE_MIN),
                    "fuer_eigene": braucht(version, FIRMWARE_EIGENE),
                    "fuer_farbe": braucht(version, FIRMWARE_FARBE),
                }
            )
    return liste


def _benenne(a: Anlage, d: dict[str, Any]) -> dict[str, Any]:
    """Auf den Seiten ist Platz für volle Namen, am runden Display bleibt der Raum."""
    sensoren, neue = d["sensoren"], d["auswahl"]["sensoren"]
    kameras, sauger = a.einstellungen["alarm"]["kameras"], a.einstellungen["bewegung"]["saugroboter"]
    alle = {n: names.herkunft(a.hass, n) for n in (*sensoren, *kameras, *sauger)}
    vorschlag = {x["id"]: names.herkunft(a.hass, x["id"]) for x in neue}
    arten = {n: _GRUPPE.get(s["art"], s["art"]) for n, s in a.einstellungen["sensoren"].items()}

    def mehrfach(eintraege: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
        zahl = Counter((g, x["name"]) for g, x in eintraege)
        return [x for g, x in eintraege if zahl[g, x["name"]] > 1]

    da = [(arten[n], x | {"id": n}) for n, x in sensoren.items()]
    vor = [(_GRUPPE.get(x["art"], x["art"]), dict(x)) for x in neue]
    for liste, woher in ((da, alle), (vor, vorschlag)):
        for _, x in liste:
            x["name"] = names.seitenname(woher[x["id"]])
        for x in mehrfach(liste):
            x["name"] = names.mit_raum(woher[x["id"]])
        for x in mehrfach(liste):
            if hersteller := woher[x["id"]].get("hersteller"):
                x["name"] += f" ({hersteller})"
        for x in mehrfach(liste):
            x["name"] = f"{woher[x['id']]['name']} ({x['id']})"
    for _, x in da:
        sensoren[x["id"]] = {**sensoren[x["id"]], "name": x["name"]}
    d["auswahl"]["sensoren"] = sorted((x for _, x in vor), key=lambda x: names.alphabet(x["name"]))
    return alle


async def async_daten(a: Anlage) -> dict[str, Any]:
    """Alles für die Seiten. Prüfsummen der Codes bleiben hier."""
    e = a.einstellungen
    batterien = {n: a.waechter.batterie(n) for n in e["sensoren"]}
    d = {
        "einstellungen": e,
        "zustand": zustand(a),
        "personen": [{k: p.get(k) for k in ("id", "name", "an", "bis")} for p in a.buch["personen"]],
        "sensoren": {
            n: {
                "name": names.name(a.hass, n),
                "lage": a.lage(n),
                "batterie": 0 if batterien[n] is True else batterien[n],
                "stoerung": a.waechter.stoerungen.get(n),
                "zusammen": a.zusammen(n),
            }
            for n in e["sensoren"]
        },
        "geraete": _geraete(a.hass),
        # Ältere Integrationen kennen keine eigenen Modi, dann fehlt das hier
        "eigene_hoechstens": EIGENE_MAX,
        "ringfarbe": True,
        "licht": {m: licht(e, m) for m in e["modi"]},
        "auswahl": _auswahl(a),
        "nuki": a.schloss.nuki_kennung(e["schloss"]["entitaet"]) is not None,
    }
    herkunft = _benenne(a, d)
    # Die Seiten zeigen Sensoren in der Reihenfolge der Einstellungen
    folge = sorted(e["sensoren"], key=lambda n: names.alphabet(d["sensoren"][n]["name"]))
    return {**d, "einstellungen": {**e, "sensoren": {n: e["sensoren"][n] for n in folge}}, "herkunft": herkunft}


def _mit_bewegung(a: Anlage) -> list[str]:
    """Ein neuer Melder soll in einem eigenen Modus ohne Bewegung, etwa für den Hund, keinen Alarm auslösen."""
    melder = [s["modi"] for s in a.einstellungen["sensoren"].values() if s["art"] == "bewegung"]
    return ["abwesend", "urlaub", *(m for m in a.eigene if any(m in modi for modi in melder))]


def _vorgabe(a: Anlage, entitaet: str) -> dict[str, Any]:
    art = _art(a.hass.states.get(entitaet)) or "sonstige"
    return {
        "art": art,
        "modi": _mit_bewegung(a) if art == "bewegung" else a.modi,
        "sofort": art != "tuer",
        "umgehen": art != "tuer",
    }


_PERSON = vol.Schema(
    {
        vol.Optional("id"): str,
        vol.Optional("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=40)),
        vol.Optional("code"): vol.Any(None, str),
        vol.Optional("an"): bool,
        # Höchstens Ende 9999, mehr kennt kein Kalender
        vol.Optional("bis"): vol.Any(None, vol.All(vol.Coerce(float), vol.Range(min=0, max=253402300799))),
    }
)


async def async_befehl(a: Anlage, was: str, daten: dict[str, Any]) -> dict[str, Any]:
    """Eine Änderung von einer der Seiten."""
    try:
        if was == "aendere":
            await a.async_aendere(daten["teil"])
        elif was == "sensor_neu":
            await async_sensoren_neu(a, [daten["id"]], daten.get("modus"))
        elif was == "melder":
            await a.async_melder(daten["id"], daten["mit"], bool(daten["an"]))
        elif was == "person":
            p = _PERSON(daten)
            if "id" not in p and "name" not in p:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ungueltig")
            return {"id": (await a.async_person(p))["id"]}
        elif was == "person_weg":
            await a.async_person_weg(daten["id"])
        elif was == "modus":
            return {"id": await a.async_modus(daten)}
        elif was == "modus_weg":
            await a.async_modus_weg(daten["id"])
        elif was == "test":
            await a.mitteilungen.async_test()
        else:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ungueltig")
    except (vol.Invalid, KeyError, TypeError) as err:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ungueltig") from err
    return {}


# ---- WebSocket


def _anlage(hass: HomeAssistant) -> Anlage:
    if a := hass.data.get(ANLAGE):
        return a
    raise HomeAssistantError(translation_domain=DOMAIN, translation_key="nicht_bereit")


def _darf(hass: HomeAssistant, verbindung: Any, was: str) -> None:
    """Dieselben Rechte wie an der Entität."""
    n = er.async_get(hass).async_get_entity_id("alarm_control_panel", DOMAIN, f"{DOMAIN}_alarm")
    if n is None or not verbindung.user.permissions.check_entity(n, was):
        raise Unauthorized


async def _daten_geschuetzt(a: Anlage, anmeldung: str | None) -> dict[str, Any]:
    """Wer keinen Code eingegeben hat, sieht auch nicht, wer einen hat."""
    offen = a.offen(anmeldung)
    d = await async_daten(a)
    schutz = {"noetig": a.geschuetzt, "offen": offen}
    return {**d, "personen": d["personen"] if offen else [], "schutz": schutz}


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/daten"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_daten(hass: HomeAssistant, verbindung: Any, msg: dict[str, Any]) -> None:
    verbindung.send_result(msg["id"], await _daten_geschuetzt(_anlage(hass), verbindung.refresh_token_id))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/oeffnen", vol.Required("code"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_oeffnen(hass: HomeAssistant, verbindung: Any, msg: dict[str, Any]) -> None:
    """Mit dem eigenen Code lassen sich die Einstellungen ändern."""
    a = _anlage(hass)
    await a.async_oeffnen(verbindung.refresh_token_id, msg["code"])
    verbindung.send_result(msg["id"], await _daten_geschuetzt(a, verbindung.refresh_token_id))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/bilder"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_bilder(hass: HomeAssistant, verbindung: Any, msg: dict[str, Any]) -> None:
    """Bilder vom Alarm, mit Adressen, die eine Stunde lang gelten."""
    liste = await hass.async_add_executor_job(_anlage(hass).mitteilungen.bilder)
    verbindung.send_result(
        msg["id"],
        [
            {
                "wann": b["wann"],
                "grund": b["grund"],
                "id": b["kamera"],
                "kamera": z.name if (z := hass.states.get(b["kamera"])) else b["kamera"].split(".")[1],
                "url": async_sign_path(
                    hass, b["pfad"], timedelta(hours=1), refresh_token_id=verbindung.refresh_token_id
                ),
            }
            for b in liste
        ],
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/befehl",
        vol.Required("was"): str,
        vol.Optional("daten", default=dict): dict,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_befehl(hass: HomeAssistant, verbindung: Any, msg: dict[str, Any]) -> None:
    a, anmeldung = _anlage(hass), verbindung.refresh_token_id
    if not a.offen(anmeldung):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="geschuetzt")
    vorher = a.geschuetzt
    antwort = await async_befehl(a, msg["was"], msg["daten"])
    if a.geschuetzt and not vorher:
        # Wer die erste Person anlegt, kennt ihren Code
        a.oeffne(anmeldung, antwort["id"])
    verbindung.send_result(msg["id"], {"antwort": antwort, "daten": await _daten_geschuetzt(a, anmeldung)})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/schalten",
        vol.Optional("modus"): vol.Any(None, str),
        vol.Optional("code"): vol.Any(None, str),
    }
)
@websocket_api.async_response
async def _ws_schalten(hass: HomeAssistant, verbindung: Any, msg: dict[str, Any]) -> None:
    """Für die Karte: ohne `modus` wird ausgeschaltet."""
    a, wer, code = _anlage(hass), verbindung.user.name, msg.get("code")
    _darf(hass, verbindung, POLICY_CONTROL)
    if modus := msg.get("modus"):
        e = await a.async_einschalten(modus, code=code, wer=wer)
        offen = [names.name(hass, n) for n in e.offen]
        verbindung.send_result(msg["id"], {"ok": e.ok, "grund": e.grund, "offen": offen})
        return
    await a.async_ausschalten(code=code, wer=wer)
    verbindung.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/zustand"})
@callback
def _ws_zustand(hass: HomeAssistant, verbindung: Any, msg: dict[str, Any]) -> None:
    """Für die Karte: jetzt und bei jeder Änderung."""
    _anlage(hass)
    _darf(hass, verbindung, POLICY_READ)
    letzter: dict[str, Any] | None = {}
    ab: CALLBACK_TYPE | None = None

    @callback
    def sende() -> None:
        nonlocal letzter
        a = hass.data.get(ANLAGE)
        if (neu := zustand(a) if a else None) != letzter:
            letzter = neu
            verbindung.send_message(
                websocket_api.event_message(msg["id"], {**neu, "jetzt": time.time()} if neu else None)
            )

    @callback
    def haenge_um() -> None:
        """Nach dem Neuladen gibt es eine neue Anlage, die alte meldet nichts mehr."""
        nonlocal ab
        if ab:
            ab()
        a = hass.data.get(ANLAGE)
        ab = a.lausche(sende) if a else None
        sende()

    neu_ab = async_dispatcher_connect(hass, ANLAGE_NEU, haenge_um)

    @callback
    def beende() -> None:
        neu_ab()
        if ab:
            ab()

    verbindung.subscriptions[msg["id"]] = beende
    verbindung.send_result(msg["id"])
    haenge_um()


@callback
def async_melde_an(hass: HomeAssistant) -> None:
    for befehl in (_ws_daten, _ws_befehl, _ws_oeffnen, _ws_bilder, _ws_schalten, _ws_zustand):
        websocket_api.async_register_command(hass, befehl)

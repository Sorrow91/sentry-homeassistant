"""Einstellungen: Aufbau, Vorgaben und Prüfung."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from .core import ARTEN, KONTAKTE, MODI

_SEKUNDEN = vol.All(vol.Coerce(int), vol.Range(0, 600))
_UHRZEIT = vol.Match(r"^([01]\d|2[0-3]):[0-5]\d$")
_ENTITAET = vol.Match(r"^[a-z0-9_]+\.[a-z0-9_]+$")
_LISTE = vol.All([_ENTITAET], vol.Length(max=100))
_MODUS = vol.In(MODI)

# Alarm und Gefahr kommen immer, der Rest ist wählbar
EREIGNISSE = {
    "eingeschaltet": False,
    "ausgeschaltet": False,
    "offen": True,
    "fehlgeschlagen": True,
    "kommt": False,
    "hinweis": True,
    "manipulation": True,
    "stoerung": True,
    "falscher_code": True,
}


def _modus(an: bool, gehen: int, kommen: int) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional("an", default=an): bool,
            vol.Optional("gehen", default=gehen): _SEKUNDEN,
            vol.Optional("kommen", default=kommen): _SEKUNDEN,
        }
    )


def _sensor(wert: Any) -> dict[str, Any]:
    wert = vol.Schema(
        {
            vol.Required("art"): vol.In(ARTEN),
            vol.Optional("an", default=True): bool,
            vol.Optional("modi", default=list): vol.All([_MODUS], vol.Unique()),
            vol.Optional("sofort", default=True): bool,
            vol.Optional("umgehen", default=True): bool,
            # Melder mit gleichem Wert zählen als einer, leer gilt der Raum aus Home Assistant
            vol.Optional("raum", default=""): vol.All(str, vol.Length(max=255)),
        }
    )(wert)
    if wert["art"] not in (*KONTAKTE, "bewegung"):
        wert["modi"] = []
    return wert


def _gruppe(felder: dict[Any, Any]) -> tuple[Any, Any]:
    schema = vol.Schema(felder)
    return lambda: schema({}), schema


def _baue() -> vol.Schema:
    gruppen = {
        "modi": {
            vol.Optional(m, default=dict): _modus(m != "urlaub", 0 if m == "nacht" else 60, 30)
            for m in MODI
        },
        "bewegung": {
            vol.Optional("regel", default="zwei"): vol.In(("eins", "zwei")),
            vol.Optional("zeit", default=300): vol.All(vol.Coerce(int), vol.Range(30, 3600)),
            vol.Optional("saugroboter", default=list): _LISTE,
        },
        "alarm": {
            vol.Optional("dauer", default=180): vol.All(vol.Coerce(int), vol.Range(0, 3600)),
            vol.Optional("sirenen", default=list): _LISTE,
            vol.Optional("lichter", default=list): _LISTE,
            vol.Optional("kameras", default=list): _LISTE,
            vol.Optional("sirene_bei_gefahr", default=False): bool,
        },
        "code": {
            vol.Optional("einschalten", default=False): bool,
            vol.Optional("ausschalten", default=True): bool,
        },
        "mitteilungen": {
            vol.Optional("dienste", default=list): _LISTE,
            vol.Optional("ereignisse", default=dict): vol.Schema(
                {vol.Optional(e, default=an): bool for e, an in EREIGNISSE.items()}
            ),
        },
        "schloss": {
            vol.Optional("entitaet", default=None): vol.Any(None, _ENTITAET),
            vol.Optional("tuer", default=None): vol.Any(None, _ENTITAET),
            vol.Optional("aus", default=True): bool,
            vol.Optional("gehen", default=None): vol.Any(None, _MODUS),
            vol.Optional("nacht", default=False): bool,
            vol.Optional("nacht_von", default="21:00"): _UHRZEIT,
            vol.Optional("nacht_bis", default="06:00"): _UHRZEIT,
            vol.Optional("hand_aus", default=True): bool,
            vol.Optional("hand_von", default="05:00"): _UHRZEIT,
            vol.Optional("hand_bis", default="21:00"): _UHRZEIT,
            vol.Optional("zurueck", default=True): bool,
        },
    }
    felder: dict[Any, Any] = {
        vol.Optional("sensoren", default=dict): vol.All({_ENTITAET: _sensor}, vol.Length(max=300))
    }
    for name, inhalt in gruppen.items():
        vorgabe, schema = _gruppe(inhalt)
        felder[vol.Optional(name, default=vorgabe)] = schema
    return vol.Schema(felder)


SCHEMA = _baue()


def aendere(alt: dict[str, Any], teil: dict[str, Any]) -> dict[str, Any]:
    """Teiländerung einarbeiten und das Ergebnis prüfen.

    Gruppen werden zusammengeführt. Ein Sensor mit `None` wird entfernt.
    """

    def misch(a: Any, b: Any) -> Any:
        if isinstance(a, dict) and isinstance(b, dict):
            neu = dict(a)
            for k, v in b.items():
                if a is alt.get("sensoren") and v is None:
                    neu.pop(k, None)
                else:
                    neu[k] = misch(a.get(k), v)
            return neu
        return b

    return SCHEMA(misch(alt, teil))

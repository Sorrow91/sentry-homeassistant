"""Einstellungen: Aufbau, Vorgaben und Prüfung."""

from __future__ import annotations

import re
from typing import Any
import unicodedata

import voluptuous as vol

from .const import SYMBOLE, WIE
from .core import ARTEN, KONTAKTE, MODI

_SEKUNDEN = vol.All(vol.Coerce(int), vol.Range(0, 600))
_UHRZEIT = vol.Match(r"^([01]\d|2[0-3]):[0-5]\d$")
_ENTITAET = vol.Match(r"^[a-z0-9_]+\.[a-z0-9_]+$")
_LISTE = vol.All([_ENTITAET], vol.Length(max=100))
_LICHTER = vol.All([vol.Match(r"^light\.[a-z0-9_]+$")], vol.Unique(), vol.Length(max=300))
_LICHT = vol.Schema(
    {
        vol.Optional("aus", default=False): bool,
        vol.Optional("bis_auf", default=list): _LICHTER,
        # Was die Lichter unter „bis_auf“ von Sonnenuntergang bis Sonnenaufgang machen
        vol.Optional("dunkel", default="nichts"): vol.In(("nichts", "an", "wechsel")),
        vol.Optional("bis", default="23:00"): _UHRZEIT,
    }
)
_EIGEN = re.compile(r"eigen_[0-9a-f]{6}")
EIGENE_MAX = 4
_OHNE_ZEICHEN = set("ĈĉĔĕĜĝĤĥĨĩĬĭĲĳĴĵĸĿŀŉŊŋŌōŎŏŖŗŜŝŢţŦŧŨũŬŭ")  # Fehlen in der Schrift des Displays
NAME_MAX = 12  # Länger passt nicht groß genug aufs runde Display


def ist_eigen(modus: Any) -> bool:
    return isinstance(modus, str) and _EIGEN.fullmatch(modus) is not None


def _eigen(modus: Any) -> str:
    if not ist_eigen(modus):
        raise vol.Invalid("kein eigener Modus")
    return modus


def _name(wert: Any) -> str:
    """Nur Zeichen, die das Display zeichnen kann."""
    if not isinstance(wert, str):
        raise vol.Invalid("kein Text")
    wert = " ".join(unicodedata.normalize("NFC", wert).split())
    if not 1 <= len(wert) <= NAME_MAX or not re.fullmatch(r"[ -~À-ž]+", wert) or set(wert) & _OHNE_ZEICHEN:
        raise vol.Invalid("ungültiger Name")
    return wert


_MODUS = vol.Any(vol.In(MODI), _eigen)
EIGENE_ANGABEN = {
    vol.Required("name"): _name,
    vol.Required("symbol"): vol.In(SYMBOLE),
    vol.Required("wie"): vol.In(WIE),
    # Wie in der Firmware: 0 bis 179 ist der Farbkreis, 180 Weiß. Ohne gilt die Farbe des ähnlichen Modus
    vol.Optional("farbe"): vol.Any(None, vol.All(int, vol.Range(0, 180))),
}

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


def _modus(an: bool, gehen: int, kommen: int, mehr: dict[Any, Any] | None = None) -> vol.Schema:
    return vol.Schema(
        {
            **(mehr or {}),
            vol.Optional("an", default=an): bool,
            vol.Optional("gehen", default=gehen): _SEKUNDEN,
            vol.Optional("kommen", default=kommen): _SEKUNDEN,
            # Steht nur da, wenn etwas eingestellt ist. Sonst läse eine ältere Version die Datei nicht mehr
            vol.Optional("licht"): _LICHT,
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
        }
        | {_eigen: _modus(True, 60, 30, EIGENE_ANGABEN)},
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
        "licht": {
            # Gilt für alle Modi, etwa für Anzeigen an Geräten
            vol.Optional("nie", default=list): _LICHTER,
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
    return vol.Schema(vol.All(felder, _passt_zusammen))


def _passt_zusammen(e: dict[str, Any]) -> dict[str, Any]:
    """Gelöschte eigene Modi bleiben nirgends stehen."""
    if sum(map(ist_eigen, e["modi"])) > EIGENE_MAX:
        raise vol.Invalid("zu viele eigene Modi")
    for k in e["modi"].values():
        if k.get("farbe", 0) is None:
            del k["farbe"]
        if k.get("licht") == _LICHT({}):
            del k["licht"]
    for s in e["sensoren"].values():
        s["modi"] = [m for m in s["modi"] if m in e["modi"]]
    if e["schloss"]["gehen"] not in e["modi"]:
        e["schloss"]["gehen"] = None
    return e


SCHEMA = _baue()


def licht(e: dict[str, Any], modus: str) -> dict[str, Any]:
    """Was der Modus mit dem Licht macht, auch wenn nichts eingestellt ist."""
    return e["modi"][modus].get("licht") or _LICHT({})


def aendere(alt: dict[str, Any], teil: dict[str, Any]) -> dict[str, Any]:
    """Teiländerung einarbeiten und das Ergebnis prüfen.

    Gruppen werden zusammengeführt. Ein Sensor oder eigener Modus mit `None` wird entfernt.
    """

    def misch(a: Any, b: Any) -> Any:
        if isinstance(a, dict) and isinstance(b, dict):
            neu = dict(a)
            for k, v in b.items():
                if v is None and (a is alt.get("sensoren") or (a is alt.get("modi") and ist_eigen(k))):
                    neu.pop(k, None)
                else:
                    neu[k] = misch(a.get(k), v)
            return neu
        return b

    return SCHEMA(misch(alt, teil))

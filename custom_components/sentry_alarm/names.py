"""Kurze Namen, wie sie auf dem runden Display Platz haben."""

from __future__ import annotations

import unicodedata
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.loader import IntegrationNotLoaded, async_get_loaded_integration


@callback
def raum(hass: HomeAssistant, entitaet: str) -> str:
    """Bereich der Entität oder ihres Geräts."""
    e = er.async_get(hass).async_get(entitaet)
    if not e:
        return ""
    bereich = e.area_id
    if not bereich and e.device_id and (g := dr.async_get(hass).async_get(e.device_id)):
        bereich = g.area_id
    a = ar.async_get(hass).async_get_area(bereich) if bereich else None
    return a.name if a else ""


@callback
def voller_name(hass: HomeAssistant, entitaet: str) -> str:
    """So heißt der Sensor in Home Assistant, ohne Kürzung."""
    e = er.async_get(hass).async_get(entitaet)
    voll = None
    if e and e.name:
        voll = e.name
    elif e and e.device_id and (g := dr.async_get(hass).async_get(e.device_id)):
        voll = g.name_by_user or g.name
    if not voll:
        zustand = hass.states.get(entitaet)
        voll = zustand.name if zustand else entitaet
    return voll


@callback
def herkunft(hass: HomeAssistant, entitaet: str) -> dict[str, Any]:
    """Was Home Assistant über das Gerät hinter einer Entität weiß. Unbekanntes fehlt."""
    alles: dict[str, Any] = {"name": voller_name(hass, entitaet), "bereich": raum(hass, entitaet)}
    if e := er.async_get(hass).async_get(entitaet):
        try:
            alles["ueber"] = async_get_loaded_integration(hass, e.platform).name
        except IntegrationNotLoaded:
            alles["ueber"] = e.platform
        if e.device_id and (g := dr.async_get(hass).async_get(e.device_id)):
            alles |= {
                "hersteller": g.manufacturer,
                "modell": g.model or g.model_id,
                "version": g.sw_version,
                "hardware": g.hw_version,
                "seriennummer": g.serial_number,
                "adressen": sorted([art, wert] for art, wert in g.connections),
                "geraet": g.id,
            }
    return {k: w for k, w in alles.items() if w}


def _tuer(voll: str) -> bool:
    return "tür" in voll.lower() or "door" in voll.lower()


def alphabet(name: str) -> str:
    """Zum Sortieren: Groß und klein zählen gleich, Umlaute wie ihr Grundbuchstabe."""
    zerlegt = unicodedata.normalize("NFKD", name.casefold())
    return "".join(z for z in zerlegt if not unicodedata.combining(z))


def _worte(t: str) -> list[str]:
    return t.lower().replace("-", " ").split()


def mit_raum(woher: dict[str, Any]) -> str:
    """Voller Name. Der Raum steht davor, wenn er noch nicht vorkommt, und kein Wort steht doppelt da."""
    voll, r = woher["name"], woher.get("bereich", "")
    raum_worte = set(_worte(r))
    if r.lower() in voll.lower() or raum_worte <= set(_worte(voll)):
        return voll
    return " ".join([r, *(w for w in voll.split() if not set(_worte(w)) <= raum_worte)])


def seitenname(woher: dict[str, Any]) -> str:
    """Name auf den Einstellungsseiten. Eine Tür ist auch ohne Raum eindeutig."""
    return woher["name"] if _tuer(woher["name"]) else mit_raum(woher)


@callback
def name(hass: HomeAssistant, entitaet: str) -> str:
    """Bei Fenstern der Raum, bei Türen der Name des Geräts."""
    r = raum(hass, entitaet)
    voll = voller_name(hass, entitaet)
    if not r:
        return voll
    if not _tuer(voll):
        return r
    kurz = voll[len(r) + 1 :] if voll.lower().startswith(f"{r.lower()} ") else voll
    return kurz or voll


@callback
def vom_geraet(hass: HomeAssistant, entitaet: str, *klassen: str) -> list[str]:
    """Entitäten desselben Geräts mit einer dieser Klassen."""
    reg = er.async_get(hass)
    e = reg.async_get(entitaet)
    if not e or not e.device_id:
        return []
    return [
        n.entity_id
        for n in er.async_entries_for_device(reg, e.device_id)
        if (n.device_class or n.original_device_class) in klassen
    ]

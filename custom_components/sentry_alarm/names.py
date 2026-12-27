"""Kurze Namen, wie sie auf dem runden Display Platz haben."""

from __future__ import annotations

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


@callback
def name(hass: HomeAssistant, entitaet: str) -> str:
    """Bei Fenstern der Raum, bei Türen der Name des Geräts."""
    r = raum(hass, entitaet)
    voll = voller_name(hass, entitaet)
    if not r:
        return voll
    if "tür" not in voll.lower() and "door" not in voll.lower():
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

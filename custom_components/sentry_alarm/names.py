"""Kurze Namen, wie sie auf dem runden Display Platz haben."""

from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er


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
def name(hass: HomeAssistant, entitaet: str) -> str:
    """Bei Fenstern der Raum, bei Türen der Name des Geräts."""
    r = raum(hass, entitaet)
    e = er.async_get(hass).async_get(entitaet)
    voll = None
    if e and e.name:
        voll = e.name
    elif e and e.device_id and (g := dr.async_get(hass).async_get(e.device_id)):
        voll = g.name_by_user or g.name
    if not voll:
        zustand = hass.states.get(entitaet)
        voll = zustand.name if zustand else entitaet
    if not r:
        return voll
    if "tür" not in voll.lower() and "door" not in voll.lower():
        return r
    kurz = voll[len(r) + 1 :] if voll.lower().startswith(f"{r.lower()} ") else voll
    return kurz or voll

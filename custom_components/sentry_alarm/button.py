"""Knöpfe am Gerät."""

from __future__ import annotations

from typing import Any

from aioesphomeapi import ButtonInfo

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .device_entity import GeraetEntitaet, melde_an
from .entity import SentryEntitaet, abgelehnt
from .hub import Anlage

CODE_LOESCHEN = "Code löschen"


class Knopf(GeraetEntitaet, ButtonEntity):
    """Ein Knopf am Gerät."""

    async def async_press(self) -> None:
        if self.info.name == CODE_LOESCHEN:
            if self.geraet.eingeschaltet:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="erst_ausschalten")
            if a := self.geraet.anlage:
                a.melde("code_geloescht", geraet=self.geraet.name)
        self.client.button_command(self.info.key)


class ModusKnopf(SentryEntitaet, ButtonEntity):
    """Schaltet einen eigenen Modus ein. Die Alarm-Entität von Home Assistant kennt ihn nicht."""

    def __init__(self, anlage: Anlage, modus: str) -> None:
        super().__init__(anlage, modus)
        self._attr_translation_key = None
        self.modus = modus

    @property
    def name(self) -> str:
        return f"{self.anlage.modus_name(self.modus)} einschalten"

    @property
    def icon(self) -> str | None:
        k = self.anlage.eigene.get(self.modus)
        return f"mdi:{k['symbol']}" if k else None

    @property
    def available(self) -> bool:
        k = self.anlage.eigene.get(self.modus)
        return bool(k and k["an"])

    async def async_press(self) -> None:
        e = await self.anlage.async_einschalten(self.modus, wer=await self._async_wer())
        if not e.ok:
            raise abgelehnt(self.hass, e)


def _knoepfe(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    """Je eigenem Modus ein Knopf, auch für später angelegte."""
    anlage: Anlage = entry.runtime_data
    da: set[str] = set()

    @callback
    def gleiche_an() -> None:
        reg, eigene = er.async_get(hass), anlage.eigene
        for e in er.async_entries_for_config_entry(reg, entry.entry_id):
            if e.domain == "button" and e.unique_id.removeprefix(f"{DOMAIN}_") not in eigene:
                reg.async_remove(e.entity_id)
        if neu := [m for m in eigene if m not in da]:
            hinzu([ModusKnopf(anlage, m) for m in neu])
        da.clear()
        da.update(eigene)

    entry.async_on_unload(anlage.lausche(gleiche_an))
    gleiche_an()


async def async_setup_entry(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    if isinstance(entry.runtime_data, Anlage):
        _knoepfe(hass, entry, hinzu)
        return
    melde_an(entry.runtime_data, hinzu, {ButtonInfo: Knopf})

"""Knöpfe am Gerät."""

from __future__ import annotations

from typing import Any

from aioesphomeapi import ButtonInfo

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .device_entity import GeraetEntitaet, melde_an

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


async def async_setup_entry(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    melde_an(entry.runtime_data, hinzu, {ButtonInfo: Knopf})

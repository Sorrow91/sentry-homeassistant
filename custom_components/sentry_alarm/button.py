"""Knöpfe am Gerät."""

from __future__ import annotations

from typing import Any

from aioesphomeapi import ButtonInfo

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device_entity import GeraetEntitaet, melde_an


class Knopf(GeraetEntitaet, ButtonEntity):
    """Ein Knopf am Gerät."""

    async def async_press(self) -> None:
        self.client.button_command(self.info.key)


async def async_setup_entry(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    melde_an(entry.runtime_data, hinzu, {ButtonInfo: Knopf})

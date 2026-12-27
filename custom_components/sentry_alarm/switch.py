"""Schalter am Gerät."""

from __future__ import annotations

from typing import Any

from aioesphomeapi import SwitchInfo

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device_entity import GeraetEntitaet, melde_an


class Schalter(GeraetEntitaet, SwitchEntity):
    """Ein Schalter am Gerät."""

    @callback
    def neu(self, z: Any) -> None:
        self._attr_is_on = z.state

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.client.switch_command(self.info.key, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.client.switch_command(self.info.key, False)


async def async_setup_entry(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    melde_an(entry.runtime_data, hinzu, {SwitchInfo: Schalter})

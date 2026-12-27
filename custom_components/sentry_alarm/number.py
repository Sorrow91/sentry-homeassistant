"""Werte am Gerät einstellen."""

from __future__ import annotations

from typing import Any

from aioesphomeapi import NumberInfo, NumberMode as Art

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device import Geraet
from .device_entity import GeraetEntitaet, melde_an

_ART = {Art.BOX: NumberMode.BOX, Art.SLIDER: NumberMode.SLIDER}


class Zahl(GeraetEntitaet, NumberEntity):
    """Ein Wert am Gerät."""

    def __init__(self, geraet: Geraet, info: NumberInfo) -> None:
        super().__init__(geraet, info)
        self._attr_native_min_value = info.min_value
        self._attr_native_max_value = info.max_value
        self._attr_native_step = info.step
        self._attr_native_unit_of_measurement = info.unit_of_measurement or None
        self._attr_mode = _ART.get(info.mode, NumberMode.AUTO)

    @callback
    def neu(self, z: Any) -> None:
        self._attr_native_value = None if z.missing_state else z.state

    async def async_set_native_value(self, value: float) -> None:
        self.client.number_command(self.info.key, value)


async def async_setup_entry(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    melde_an(entry.runtime_data, hinzu, {NumberInfo: Zahl})

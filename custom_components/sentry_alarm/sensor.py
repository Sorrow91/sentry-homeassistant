"""Messwerte und Texte vom Gerät."""

from __future__ import annotations

from typing import Any

import math

from aioesphomeapi import SensorInfo, SensorStateClass as Klasse, TextSensorInfo

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device import Geraet
from .device_entity import GeraetEntitaet, melde_an


class Messwert(GeraetEntitaet, SensorEntity):
    """Eine Zahl vom Gerät."""

    def __init__(self, geraet: Geraet, info: SensorInfo) -> None:
        super().__init__(geraet, info)
        self._attr_native_unit_of_measurement = info.unit_of_measurement or None
        self._attr_suggested_display_precision = info.accuracy_decimals
        if info.state_class == Klasse.MEASUREMENT:
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @callback
    def neu(self, z: Any) -> None:
        self._attr_native_value = None if z.missing_state or math.isnan(z.state) else z.state


class Text(GeraetEntitaet, SensorEntity):
    """Ein Text vom Gerät."""

    @callback
    def neu(self, z: Any) -> None:
        self._attr_native_value = None if z.missing_state else z.state


async def async_setup_entry(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    melde_an(entry.runtime_data, hinzu, {SensorInfo: Messwert, TextSensorInfo: Text})

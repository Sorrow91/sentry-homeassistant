"""Ereignisse vom Gerät, etwa eine Code-Eingabe."""

from __future__ import annotations

from typing import Any

from aioesphomeapi import EventInfo

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device import Geraet
from .device_entity import GeraetEntitaet, melde_an


class Ereignis(GeraetEntitaet, EventEntity):
    """Etwas ist am Gerät passiert."""

    def __init__(self, geraet: Geraet, info: EventInfo) -> None:
        super().__init__(geraet, info)
        self._attr_event_types = info.event_types

    @callback
    def neu(self, z: Any) -> None:
        if z.event_type in self._attr_event_types:
            self._trigger_event(z.event_type)


async def async_setup_entry(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    melde_an(entry.runtime_data, hinzu, {EventInfo: Ereignis})

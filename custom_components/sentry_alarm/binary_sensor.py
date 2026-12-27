"""Gefahr (Rauch, Wasser, Gas) und Störung an Sensoren."""

from __future__ import annotations

from typing import Any

from aioesphomeapi import BinarySensorInfo

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SentryEintrag
from .device import Geraet
from .device_entity import GeraetEntitaet, melde_an
from .entity import SentryEntitaet


async def async_setup_entry(
    hass: HomeAssistant, entry: SentryEintrag, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Entitäten anlegen."""
    if isinstance(entry.runtime_data, Geraet):
        melde_an(entry.runtime_data, async_add_entities, {BinarySensorInfo: AmGeraet})
        return
    async_add_entities([Gefahr(entry.runtime_data, "gefahr"), Stoerung(entry.runtime_data, "stoerung")])


class Gefahr(SentryEntitaet, BinarySensorEntity):
    """Rauch, Wasser oder Gas erkannt."""

    _attr_device_class = BinarySensorDeviceClass.SAFETY

    @property
    def is_on(self) -> bool:
        return bool(self.anlage.zentrale.gefahren)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"sensoren": self.anlage.zentrale.gefahren}


class Stoerung(SentryEntitaet, BinarySensorEntity):
    """Batterie fast leer oder Sensor stumm."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool:
        return bool(self.anlage.waechter.stoerungen)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"sensoren": self.anlage.waechter.stoerungen}


class AmGeraet(GeraetEntitaet, BinarySensorEntity):
    """Ein Zustand am Gerät."""

    @callback
    def neu(self, z: Any) -> None:
        self._attr_is_on = None if z.missing_state else z.state

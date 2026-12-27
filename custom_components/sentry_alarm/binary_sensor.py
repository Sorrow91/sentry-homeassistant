"""Gefahr (Rauch, Wasser, Gas) und Störung an Sensoren."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SentryEintrag
from .entity import SentryEntitaet


async def async_setup_entry(
    hass: HomeAssistant, entry: SentryEintrag, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Entitäten anlegen."""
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

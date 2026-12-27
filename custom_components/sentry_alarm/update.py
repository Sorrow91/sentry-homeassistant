"""Neue Firmware für das Gerät."""

from __future__ import annotations

from typing import Any

from aioesphomeapi import UpdateCommand, UpdateInfo

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device_entity import GeraetEntitaet, melde_an


class Firmware(GeraetEntitaet, UpdateEntity):
    """Firmware des Geräts. Suchen und Prüfen macht es selbst."""

    _attr_supported_features = UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS

    @callback
    def neu(self, z: Any) -> None:
        self._attr_installed_version = z.current_version or None
        self._attr_latest_version = z.latest_version or None
        self._attr_in_progress = z.in_progress
        self._attr_update_percentage = round(z.progress) if z.in_progress and z.has_progress else None
        self._attr_title = z.title or None
        self._attr_release_summary = z.release_summary or None

    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        self.client.update_command(self.info.key, UpdateCommand.INSTALL)


async def async_setup_entry(hass: HomeAssistant, entry: Any, hinzu: AddConfigEntryEntitiesCallback) -> None:
    melde_an(entry.runtime_data, hinzu, {UpdateInfo: Firmware})

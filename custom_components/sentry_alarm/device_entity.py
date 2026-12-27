"""Gemeinsames der Entitäten eines Sentry-Geräts."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aioesphomeapi import APIClient, EntityCategory as Kategorie, EntityInfo, EntityState

from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .device import Geraet

_KATEGORIE = {Kategorie.CONFIG: EntityCategory.CONFIG, Kategorie.DIAGNOSTIC: EntityCategory.DIAGNOSTIC}


class GeraetEntitaet(Entity):
    """Folgt einem Wert im Gerät."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, geraet: Geraet, info: Any) -> None:
        self.geraet = geraet
        self.info = info
        self._attr_unique_id = f"{geraet.mac}_{info.object_id}"
        self._attr_name = info.name
        self._attr_icon = info.icon or None
        self._attr_device_class = getattr(info, "device_class", None) or None
        self._attr_entity_category = _KATEGORIE.get(info.entity_category)
        self._attr_entity_registry_enabled_default = not info.disabled_by_default
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, geraet.mac)},
            connections={(CONNECTION_NETWORK_MAC, format_mac(geraet.mac))},
            name=geraet.name,
            manufacturer="Eigenbau",
            model="Sentry",
            sw_version=geraet.version or None,
            configuration_url=f"http://{geraet.entry.data['host']}",
        )

    @property
    def available(self) -> bool:
        return self.geraet.verbunden

    @property
    def client(self) -> APIClient:
        assert self.geraet.client
        return self.geraet.client

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.geraet.lausche(self.async_write_ha_state))
        self.async_on_remove(self.geraet.lausche_zustand(self.info.key, self._neu))
        for (_, key), z in self.geraet.zustaende.items():
            if key == self.info.key:
                self.neu(z)

    @callback
    def _neu(self, z: EntityState) -> None:
        self.neu(z)
        self.async_write_ha_state()

    @callback
    def neu(self, z: Any) -> None:
        """Wert übernehmen."""


@callback
def melde_an(
    geraet: Geraet,
    hinzu: AddConfigEntryEntitiesCallback,
    arten: dict[type[EntityInfo], Callable[[Geraet, Any], GeraetEntitaet]],
) -> None:
    """Was es gibt, sagt erst das Gerät."""
    da: set[str] = set()

    @callback
    def neue(dinge: list[EntityInfo]) -> None:
        frisch = [d for d in dinge if type(d) in arten and d.object_id not in da]
        da.update(d.object_id for d in frisch)
        hinzu(arten[type(d)](geraet, d) for d in frisch)

    geraet.bei_neuen_dingen(neue)

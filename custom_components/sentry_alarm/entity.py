"""Gemeinsames aller Entitäten."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .hub import Anlage


class SentryEntitaet(Entity):
    """Hängt an der Alarmanlage und folgt ihren Änderungen."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, anlage: Anlage, kennung: str) -> None:
        self.anlage = anlage
        self._attr_unique_id = f"{DOMAIN}_{kennung}"
        self._attr_translation_key = kennung
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "anlage")},
            name="Sentry Alarm",
            manufacturer="Sentry",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.anlage.lausche(self.async_write_ha_state))

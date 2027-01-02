"""Gemeinsames aller Entitäten."""

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from . import names
from .const import DOMAIN
from .core import Ergebnis
from .hub import Anlage


def abgelehnt(hass: HomeAssistant, e: Ergebnis) -> ServiceValidationError:
    """Warum das Einschalten nicht ging."""
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key=f"abgelehnt_{e.grund}",
        translation_placeholders={"offen": ", ".join(names.name(hass, n) for n in e.offen)},
    )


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

    async def _async_wer(self) -> str | None:
        """Ohne Code zählt, wer in Home Assistant angemeldet ist."""
        nutzer = self._context.user_id if self._context else None
        n = await self.hass.auth.async_get_user(nutzer) if nutzer else None
        return n.name if n and not n.system_generated else None

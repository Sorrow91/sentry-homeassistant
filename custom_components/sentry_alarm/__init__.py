"""Sentry Alarm: Alarmanlage für Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .hub import Anlage

type SentryEintrag = ConfigEntry[Anlage]

PLATTFORMEN = [Platform.ALARM_CONTROL_PANEL, Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: SentryEintrag) -> bool:
    """Alarmanlage starten."""
    anlage = Anlage(hass)
    await anlage.async_start()
    entry.runtime_data = anlage
    await hass.config_entries.async_forward_entry_setups(entry, PLATTFORMEN)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SentryEintrag) -> bool:
    """Alarmanlage anhalten."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATTFORMEN):
        return False
    await entry.runtime_data.async_stop()
    return True

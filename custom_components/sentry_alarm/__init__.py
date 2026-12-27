"""Sentry Alarm: Alarmanlage für Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import api, web
from .const import DOMAIN
from .hub import Anlage

type SentryEintrag = ConfigEntry[Anlage]

PLATTFORMEN = [Platform.ALARM_CONTROL_PANEL, Platform.BINARY_SENSOR]


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Schnittstelle für die Seiten anmelden."""
    api.async_melde_an(hass)
    await web.async_dateien(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SentryEintrag) -> bool:
    """Alarmanlage starten."""
    anlage = Anlage(hass)
    await anlage.async_start()
    entry.runtime_data = anlage
    await hass.config_entries.async_forward_entry_setups(entry, PLATTFORMEN)
    await web.async_panel(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SentryEintrag) -> bool:
    """Alarmanlage anhalten."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATTFORMEN):
        return False
    web.panel_weg(hass)
    await entry.runtime_data.async_stop()
    return True

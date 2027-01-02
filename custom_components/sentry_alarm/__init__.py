"""Sentry Alarm: Alarmanlage für Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType

from . import api, web
from .const import ANLAGE, ANLAGE_NEU, DOMAIN
from .device import Geraet, async_trenne
from .hub import Anlage

type SentryEintrag = ConfigEntry[Anlage | Geraet]

PLATTFORMEN = [Platform.ALARM_CONTROL_PANEL, Platform.BINARY_SENSOR, Platform.BUTTON]
PLATTFORMEN_GERAET = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.UPDATE,
]


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def ist_geraet(entry: SentryEintrag) -> bool:
    return entry.data.get("art") == "geraet"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Schnittstelle für die Seiten anmelden."""
    api.async_melde_an(hass)
    await web.async_dateien(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SentryEintrag) -> bool:
    """Alarmanlage starten oder ein Gerät verbinden."""
    if ist_geraet(entry):
        geraet = Geraet(hass, entry)
        entry.runtime_data = geraet
        await hass.config_entries.async_forward_entry_setups(entry, PLATTFORMEN_GERAET)
        await geraet.async_start()
        entry.async_on_unload(entry.add_update_listener(_neu_laden))
        return True
    anlage = Anlage(hass)
    await anlage.async_start()
    entry.runtime_data = anlage
    await hass.config_entries.async_forward_entry_setups(entry, PLATTFORMEN)
    await web.async_panel(hass)
    hass.data[ANLAGE] = anlage
    async_dispatcher_send(hass, ANLAGE_NEU)
    return True


async def _neu_laden(hass: HomeAssistant, entry: SentryEintrag) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: SentryEintrag) -> bool:
    """Alarmanlage anhalten oder die Verbindung zum Gerät beenden."""
    if ist_geraet(entry):
        if not await hass.config_entries.async_unload_platforms(entry, PLATTFORMEN_GERAET):
            return False
        await entry.runtime_data.async_stop()
        return True
    if not await hass.config_entries.async_unload_platforms(entry, PLATTFORMEN):
        return False
    web.panel_weg(hass)
    hass.data.pop(ANLAGE, None)
    async_dispatcher_send(hass, ANLAGE_NEU)
    await entry.runtime_data.async_stop()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: SentryEintrag) -> None:
    """Ein gelöschtes Gerät lässt sich danach neu koppeln."""
    if ist_geraet(entry):
        await async_trenne(hass, dict(entry.data))

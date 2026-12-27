"""Ablösung der früheren Einbindung über ESPHome und eine Vorlage."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.config import AUTOMATION_CONFIG_PATH
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.util.file import WriteError, write_utf8_file_atomic
from homeassistant.util.yaml import dump, load_yaml

_LOGGER = logging.getLogger(__name__)


def _nimm_vorlage(pfad: str, geraet: str) -> dict[str, Any] | None:
    """Automationen aus der Vorlage für dieses Gerät entfernen und sagen, was darin stand."""
    if not Path(pfad).is_file():
        return None
    alle = load_yaml(pfad)
    if not isinstance(alle, list):
        return None

    def eingaben(a: Any) -> dict[str, Any]:
        v = a.get("use_blueprint") if isinstance(a, dict) else None
        return (v.get("input") or {}) if isinstance(v, dict) else {}

    weg = [a for a in alle if eingaben(a).get("sentry") == geraet]
    if not weg:
        return None
    write_utf8_file_atomic(pfad, dump([a for a in alle if a not in weg]))
    return dict(eingaben(weg[0]))


async def async_abloesen(hass: HomeAssistant, mac: str) -> dict[str, Any] | None:
    """Mit dem alten Schlüssel käme ESPHome nicht mehr ans Gerät. Zurück kommt, was die Vorlage angezeigt hat."""
    mac = dr.format_mac(mac)
    eintrag = next((e for e in hass.config_entries.async_entries("esphome") if e.unique_id == mac), None)
    if eintrag is None:
        return None
    eingaben = None
    reg = dr.async_get(hass)
    for g in dr.async_entries_for_config_entry(reg, eintrag.entry_id):
        if (dr.CONNECTION_NETWORK_MAC, mac) not in g.connections:
            continue
        try:
            eingaben = await hass.async_add_executor_job(
                _nimm_vorlage, hass.config.path(AUTOMATION_CONFIG_PATH), g.id
            )
        except (HomeAssistantError, WriteError, OSError):
            _LOGGER.warning("Die Automation aus der Vorlage „Sentry“ ließ sich nicht entfernen", exc_info=True)
    if eingaben and hass.services.has_service("automation", "reload"):
        await hass.services.async_call("automation", "reload", blocking=True)
    await hass.config_entries.async_remove(eintrag.entry_id)
    return eingaben

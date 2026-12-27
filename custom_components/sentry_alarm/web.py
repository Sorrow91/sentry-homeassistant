"""Panel und Karte in Home Assistant anmelden."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

ADRESSE = "sentry"
_DATEIEN = f"/{DOMAIN}_dateien"


async def async_dateien(hass: HomeAssistant) -> None:
    """Einmal je Start: Dateien ausliefern und die Karte überall laden."""
    if hass.http is None:
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(_DATEIEN, str(Path(__file__).parent / "www"), False)]
    )
    version = (await async_get_integration(hass, DOMAIN)).version
    frontend.add_extra_js_url(hass, f"{_DATEIEN}/card.js?v={version}")


async def async_panel(hass: HomeAssistant) -> None:
    """Eintrag in der Seitenleiste, nur für Verwalter."""
    if ADRESSE in hass.data.get(frontend.DATA_PANELS, {}):
        return
    version = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=ADRESSE,
        webcomponent_name="sentry-alarm-panel",
        module_url=f"{_DATEIEN}/panel.js?v={version}",
        sidebar_title="Sentry",
        sidebar_icon="mdi:shield-home",
        require_admin=True,
        config_panel_domain=DOMAIN,
    )


def panel_weg(hass: HomeAssistant) -> None:
    frontend.async_remove_panel(hass, ADRESSE, warn_if_unknown=False)

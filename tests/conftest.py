"""Ein echtes Home Assistant je Test, im eigenen Ordner."""

import asyncio
from pathlib import Path

import pytest

ORDNER = Path(__file__).parent.parent / "custom_components"


async def starte(pfad):
    from homeassistant import auth, bootstrap, core, loader
    from homeassistant.config_entries import ConfigEntries

    hass = core.HomeAssistant(str(pfad))
    hass.config.skip_pip = True
    await hass.config.async_set_time_zone("Europe/Berlin")
    hass.config_entries = ConfigEntries(hass, {})
    loader.async_setup(hass)
    await bootstrap.async_load_base_functionality(hass)
    hass.auth = await auth.auth_manager_from_config(hass, [], [])
    hass.config.components.add("persistent_notification")
    hass.set_state(core.CoreState.running)
    return hass


@pytest.fixture
def pfad(tmp_path):
    (tmp_path / "custom_components").symlink_to(ORDNER)
    (tmp_path / "media").mkdir()
    return tmp_path


@pytest.fixture
async def hass(pfad):
    h = await starte(pfad)
    yield h
    await h.async_stop(force=True)

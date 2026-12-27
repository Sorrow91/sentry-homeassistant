"""Einrichten in Home Assistant."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class SentryAlarmFlow(ConfigFlow, domain=DOMAIN):
    """Die Alarmanlage gibt es einmal."""

    VERSION = 1

    async def async_step_user(self, eingabe: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Von Hand hinzugefügt, auch ohne Gerät."""
        await self.async_set_unique_id("anlage")
        self._abort_if_unique_id_configured()
        if eingabe is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Sentry Alarm", data={})

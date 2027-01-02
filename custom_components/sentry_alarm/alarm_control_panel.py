"""Die Alarmanlage als Entität."""

from __future__ import annotations

from typing import Any

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature as Kann,
    AlarmControlPanelState,
    CodeFormat,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SentryEintrag
from .core import ALARM, AN, AUS, GEHT, KOMMT
from .entity import SentryEntitaet, abgelehnt
from .lights import licht_geregelt

_KANN = {
    "abwesend": Kann.ARM_AWAY,
    "zuhause": Kann.ARM_HOME,
    "nacht": Kann.ARM_NIGHT,
    "urlaub": Kann.ARM_VACATION,
}


async def async_setup_entry(
    hass: HomeAssistant, entry: SentryEintrag, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Entität anlegen."""
    async_add_entities([SentryAlarm(entry.runtime_data, "alarm")])


class SentryAlarm(SentryEntitaet, AlarmControlPanelEntity):
    """Ein- und Ausschalten, Zustand, Auslöser."""

    _attr_name = None  # Heißt wie das Gerät, sonst stünde „Alarm“ doppelt da

    @property
    def alarm_state(self) -> AlarmControlPanelState:
        z = self.anlage.zentrale
        if z.zustand == AN:
            return self.anlage.ha_zustand(z.modus)
        return {
            AUS: AlarmControlPanelState.DISARMED,
            GEHT: AlarmControlPanelState.ARMING,
            KOMMT: AlarmControlPanelState.PENDING,
            ALARM: AlarmControlPanelState.TRIGGERED,
        }[z.zustand]

    @property
    def supported_features(self) -> Kann:
        kann = Kann.TRIGGER
        for modus, wert in _KANN.items():
            if self.anlage.einstellungen["modi"][modus]["an"]:
                kann |= wert
        return kann

    @property
    def code_arm_required(self) -> bool:
        return self.anlage.code_noetig("einschalten")

    @property
    def code_format(self) -> CodeFormat | None:
        aus = self.anlage.zentrale.zustand == AUS
        noetig = self.anlage.code_noetig("einschalten" if aus else "ausschalten")
        return CodeFormat.NUMBER if noetig else None

    @property
    def changed_by(self) -> str | None:
        return self.anlage.zentrale.wer

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        z = self.anlage.zentrale
        return {
            "arm_mode": self.anlage.ha_zustand(z.modus) if z.modus else None,
            "mode_name": self.anlage.modus_name(z.modus) if z.modus else None,
            "controls_lights": licht_geregelt(self.anlage.einstellungen, z.modus) if z.modus else None,
            "delay": z.dauer if z.zustand in (GEHT, KOMMT) else None,
            "open_sensors": z.ausloeser or None,
            "bypassed_sensors": z.umgangen or None,
        }

    async def _ein(self, modus: str, code: str | None) -> None:
        e = await self.anlage.async_einschalten(modus, code=code, wer=await self._async_wer())
        if not e.ok:
            raise abgelehnt(self.hass, e)

    async def async_alarm_disarm(self, code: str | None = None) -> None:
        await self.anlage.async_ausschalten(code=code, wer=await self._async_wer())

    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        await self._ein("abwesend", code)

    async def async_alarm_arm_home(self, code: str | None = None) -> None:
        await self._ein("zuhause", code)

    async def async_alarm_arm_night(self, code: str | None = None) -> None:
        await self._ein("nacht", code)

    async def async_alarm_arm_vacation(self, code: str | None = None) -> None:
        await self._ein("urlaub", code)

    async def async_alarm_trigger(self, code: str | None = None) -> None:
        self.anlage.ausloesen()

"""Einstellungen aus Alarmo übernehmen. Alarmo selbst bleibt unverändert."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util.json import json_loads

_MODI = {
    "armed_away": "abwesend",
    "armed_home": "zuhause",
    "armed_night": "nacht",
    "armed_vacation": "urlaub",
}
_ARTEN = {"door": "tuer", "window": "fenster", "motion": "bewegung", "tamper": "manipulation"}
_UMWELT = {"smoke": "rauch", "moisture": "wasser", "gas": "gas", "carbon_monoxide": "gas"}


def _datei(hass: HomeAssistant) -> Path:
    return Path(hass.config.path(".storage", "alarmo.storage"))


async def async_vorhanden(hass: HomeAssistant) -> bool:
    return await hass.async_add_executor_job(_datei(hass).is_file)


async def async_lade(hass: HomeAssistant) -> dict[str, Any]:
    text = await hass.async_add_executor_job(_datei(hass).read_text, "utf-8")
    return json_loads(text)["data"]


def lies(
    daten: dict[str, Any], klasse: Callable[[str], str | None]
) -> tuple[dict[str, Any], list[tuple[str, list[str]]]]:
    """Einstellungen für uns und was sich nicht übernehmen ließ."""
    bereich, *weitere = daten["areas"]
    hinweise: list[tuple[str, list[str]]] = []
    if weitere:
        hinweise.append(("bereiche", [b["name"] for b in weitere]))
    if namen := [u["name"] for u in daten.get("users", []) if u.get("enabled", True)]:
        hinweise.append(("codes", namen))

    modi = {
        unser: {
            "an": bool(m.get("enabled")),
            **({"gehen": m.get("exit_time") or 0, "kommen": m.get("entry_time") or 0} if m.get("enabled") else {}),
        }
        for ihr, unser in _MODI.items()
        if (m := bereich["modes"].get(ihr))
    }
    dauer = [m["trigger_time"] or 0 for m in bereich["modes"].values() if m.get("enabled")]

    sensoren: dict[str, Any] = {}
    fremd: list[str] = []
    for s in daten.get("sensors", []):
        n = s["entity_id"]
        if s.get("area") != bereich["area_id"]:
            continue
        art = _ARTEN.get(s["type"])
        if s["type"] == "environmental":
            art = _UMWELT.get(klasse(n) or "")
        if art is None:
            if s["type"] == "environmental":
                fremd.append(n)
                continue
            art = "sonstige"
        sensoren[n] = {
            "art": art,
            "an": s.get("enabled", True),
            "modi": [_MODI[m] for m in s["modes"] if m in _MODI],
            "sofort": not s.get("use_entry_delay", True),
            "umgehen": bool(s.get("auto_bypass")),
        }
    if fremd:
        hinweise.append(("sensoren", fremd))

    melder = {n for n, s in sensoren.items() if s["art"] == "bewegung"}
    gruppe = next(
        (g for g in daten.get("sensor_groups", []) if melder & set(g["entities"]) and g["event_count"] > 1),
        None,
    )
    bewegung: dict[str, Any] = {}
    if melder:
        bewegung["regel"] = "zwei" if gruppe else "eins"
    if gruppe and gruppe["timeout"]:
        bewegung["zeit"] = min(3600, max(30, gruppe["timeout"]))

    sirenen: list[str] = []
    lichter: list[str] = []
    dienste: list[str] = []
    rest: list[str] = []
    for a in daten.get("automations", []):
        if not a.get("enabled", True):
            continue
        bei_alarm = any(t.get("event") in ("triggered", "trigger") for t in a["triggers"])
        for tat in a["actions"]:
            dienst, ziele = tat.get("service") or "", tat.get("entity_id") or []
            ziele = [ziele] if isinstance(ziele, str) else ziele
            if a["type"] == "notification" and dienst.startswith("notify.") and dienst != "notify.send_message":
                dienste.append(dienst)
            elif bei_alarm and dienst.endswith("turn_on"):
                for z in ziele:
                    (lichter if z.startswith("light.") else sirenen).append(z)
            elif bei_alarm and dienst:
                rest.append(dienst)
    if rest:
        hinweise.append(("aktionen", list(dict.fromkeys(rest))))

    c = daten["config"]
    return {
        "modi": modi,
        "sensoren": sensoren,
        "bewegung": bewegung,
        "alarm": {
            "dauer": max(dauer, default=180) if all(dauer) else 0,
            "sirenen": list(dict.fromkeys(sirenen)),
            "lichter": list(dict.fromkeys(lichter)),
        },
        "code": {
            "einschalten": bool(c.get("code_arm_required")),
            "ausschalten": bool(c.get("code_disarm_required")),
        },
        "mitteilungen": {"dienste": list(dict.fromkeys(dienste))},
    }, hinweise

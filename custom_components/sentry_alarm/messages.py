"""Mitteilungen aufs Handy."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
import time
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import HomeAssistantError

from . import names
from .core import AUS
from .const import DOMAIN

if TYPE_CHECKING:
    from .hub import Anlage

_LOGGER = logging.getLogger(__name__)

GEFAHR = {
    "rauch": ("Rauch erkannt", "Kein Rauch mehr"),
    "wasser": ("Wasser erkannt", "Kein Wasser mehr"),
    "gas": ("Gas erkannt", "Kein Gas mehr"),
}
STOERUNG = {"batterie": "Batterie fast leer", "stumm": "Meldet sich nicht"}

BILD_ALLE = 3
BILD_BIS = 100
BILDER_BEHALTEN = 30
BILD_SEITE = "/sentry/bild"


class Mitteilungen:
    """Macht aus Ereignissen Texte und verschickt sie."""

    def __init__(self, anlage: Anlage) -> None:
        self._a = anlage
        # Auslöser je Bild, im Dateinamen stehen nur Zeit und Kamera
        self.gruende: dict[str, str] = {}
        self.letztes_bild: float | None = None
        # Beginn jeder laufenden Suche nach einem neuen Bild
        self._suchen: list[float] = []

    def stand(self) -> dict[str, Any]:
        return {"bilder": self.gruende}

    def laden(self, stand: dict[str, Any]) -> None:
        self.gruende = stand.get("bilder", {})

    @property
    def bild_kommt(self) -> float | None:
        """Seit wann ein neues Bild unterwegs ist, ältere gehören zu einem früheren Alarm."""
        return max(self._suchen, default=None)

    def ereignis(self, art: str, daten: dict[str, Any]) -> None:
        for titel, text, kennung, dringend in self._texte(art, daten):
            self._a.hass.async_create_task(self._sende(titel, text, kennung, dringend))
        if art == "alarm":
            for k in self._a.einstellungen["alarm"]["kameras"]:
                self._a.hass.async_create_background_task(
                    self._bild(k, self._grund(daten["ausloeser"])), f"{DOMAIN} Bild {k}"
                )

    def _grund(self, ausloeser: list[str]) -> str:
        return ", ".join(dict.fromkeys(self._name(n) for n in ausloeser)) or "Von Hand ausgelöst"

    def _name(self, entitaet: str) -> str:
        name = names.name(self._a.hass, entitaet)
        s = self._a.einstellungen["sensoren"].get(entitaet, {})
        return f"Bewegung {name}" if s.get("art") == "bewegung" else name

    def _texte(self, art: str, d: dict[str, Any]) -> list[tuple[str, str, str, bool]]:
        """Titel, Text, Kennung (ersetzt die vorige gleicher Kennung) und Dringlichkeit."""
        will = self._a.einstellungen["mitteilungen"]["ereignisse"]
        modus = self._a.modus_name(d.get("modus"))
        wer = f"Von {d['wer']}" if d.get("wer") else ""
        if art == "alarm" or art == "weiterer_ausloeser":
            return [("Alarm", self._grund(d["ausloeser"]), "alarm", True)]
        if art == "gefahr":
            haupt = self._a.rauchmelder.gruppe(d["sensor"])
            einzelne = self._a.rauchmelder.einzelne(haupt) if haupt else []
            if einzelne and d["sensor"] == haupt:
                return []
            text = ", ".join(dict.fromkeys(self._name(n) for n in einzelne or [d["sensor"]]))
            return [(GEFAHR[d["art"]][0], text, haupt or d["sensor"], True)]
        if art == "entwarnung":
            haupt = self._a.rauchmelder.gruppe(d["sensor"])
            if haupt and any(self._a.rauchmelder.gruppe(n) == haupt for n in self._a.zentrale.gefahren):
                return []
            text = GEFAHR.get(d["art"] or "", ("", "Entwarnung"))[1]
            return [(text, self._name(d["sensor"]), haupt or d["sensor"], False)]
        if art == "eingeschaltet":
            aus = []
            if will["eingeschaltet"]:
                aus.append((f"{modus} ist an", wer, "zustand", False))
            if will["offen"] and d["umgangen"]:
                offen = ", ".join(dict.fromkeys(self._name(n) for n in d["umgangen"]))
                aus.append((f"{modus} ist an", f"Noch offen: {offen}", "zustand", False))
            return aus[-1:]
        if art == "ausgeschaltet":
            if d["vorher"] == "alarm":
                return [("Alarm beendet", wer, "alarm", False)]
            if will["ausgeschaltet"] and d["vorher"] != "geht":
                return [("Alarm ist aus", wer, "zustand", False)]
        if art == "fehlgeschlagen" and will[art]:
            offen = ", ".join(dict.fromkeys(self._name(n) for n in d["offen"]))
            jetzt = f"{self._a.modus_name(d['jetzt'])} bleibt an. " if d["jetzt"] else ""
            return [(f"{modus} nicht eingeschaltet", f"{jetzt}Noch offen: {offen}", "zustand", False)]
        if art == "kommt" and will[art]:
            return [("Alarm ausschalten", f"{self._name(d['sensor'])}, noch {d['dauer']} s", "alarm", False)]
        if art == "hinweis" and will[art]:
            schloss = d["sensor"] == self._a.einstellungen["schloss"]["entitaet"]
            titel = "Von innen aufgeschlossen" if schloss else "Bewegung erkannt"
            return [(titel, d.get("raum") or names.name(self._a.hass, d["sensor"]), d["sensor"], False)]
        if art == "manipulation" and will[art]:
            return [("Sensor geöffnet oder entfernt", self._name(d["sensor"]), d["sensor"], True)]
        if art == "stoerung" and will[art]:
            return [(STOERUNG[d["grund"]], self._name(d["sensor"]), d["sensor"], False)]
        if art == "person":
            text = {"neu": "{} hinzugefügt", "code": "Neuer Code für {}", "geaendert": "{} geändert", "weg": "{} gelöscht"}
            return [("Codes geändert", text[d["was"]].format(d["name"]), "codes", False)]
        if art == "code_geloescht":
            return [("Code am Display gelöscht", d["geraet"], "code_geloescht", False)]
        if art == "falscher_code" and will[art] and d["anzahl"] % 5 == 3:
            return [("Falscher Code", f"{d['anzahl']} Versuche", "code", False)]
        return []

    async def async_test(self) -> None:
        await self._sende("Sentry", "Mitteilungen kommen an.", "test", False)

    async def _sende(
        self, titel: str, text: str, kennung: str, dringend: bool, bild: str | None = None, leise: bool = False
    ) -> None:
        daten: dict[str, Any] = {"tag": f"{DOMAIN}_{kennung}", "group": DOMAIN}
        if dringend:
            # Android und iPhone lesen jeweils nur ihren Teil
            daten |= {"ttl": 0, "priority": "high"}
            if leise:
                daten["alert_once"] = True
                daten["push"] = {"interruption-level": "active", "sound": "none"}
            else:
                daten["channel"] = "alarm_stream"
                daten["push"] = {
                    "interruption-level": "critical",
                    "sound": {"name": "default", "critical": 1, "volume": 1.0},
                }
        if bild:
            daten["image"] = bild
        if bild or (kennung == "alarm" and dringend and self._a.einstellungen["alarm"]["kameras"]):
            # iPhone und Android nennen das Ziel beim Antippen verschieden
            daten |= {"url": BILD_SEITE, "clickAction": BILD_SEITE}
        await asyncio.gather(
            *(
                self._a.ruf(*d.split(".", 1), self._inhalt(d, titel, text or titel, daten))
                for d in self._a.einstellungen["mitteilungen"]["dienste"]
            )
        )

    @staticmethod
    def _inhalt(dienst: str, titel: str, text: str, daten: dict[str, Any]) -> dict[str, Any]:
        inhalt: dict[str, Any] = {"title": titel, "message": text}
        if dienst.startswith("notify.mobile_app_"):
            inhalt["data"] = daten
        return inhalt

    async def _bild(self, kamera: str, text: str) -> None:
        """Bild nachreichen, sobald die Kamera ein neues hat, auch wenn der Alarm schon aus ist.

        Türspione liefern erst das gespeicherte Bild und bis zu einer Minute später das neue.
        Ob das erste alt ist, verrät die Kamera nicht. Also zählt erst das nächste, das anders ist.
        """
        seit = time.time()
        self._suchen.append(seit)
        try:
            inhalt, neu = await self._suche_bild(kamera)
            if inhalt is None:
                return
            if not neu:
                text = f"Älteres Bild, {text}"
            adresse = await self._a.hass.async_add_executor_job(self._lege_ab, kamera, inhalt, text)
            if adresse:
                self.letztes_bild = time.time()
        finally:
            self._suchen.remove(seit)
            self._a.bild_da()
        if adresse:
            titel = "Bild vom Alarm" if self._a.zentrale.zustand == AUS else "Alarm"
            await self._sende(titel, text, f"bild_{kamera}", True, adresse, leise=True)

    async def _suche_bild(self, kamera: str) -> tuple[bytes | None, bool]:
        """Das erste neue Bild, sonst nach Ablauf der Zeit das alte."""
        # Erst hier laden: Ohne Kameras fehlt in Home Assistant die Bildbibliothek
        from homeassistant.components import camera  # noqa: PLC0415

        erstes: bytes | None = None
        ende = time.monotonic() + BILD_BIS
        while time.monotonic() < ende:
            try:
                b = await camera.async_get_image(self._a.hass, kamera)
            except HomeAssistantError as err:
                _LOGGER.debug("Kein Bild von %s: %s", kamera, err)
            else:
                if erstes is None:
                    erstes = b.content
                elif b.content != erstes:
                    return b.content, True
            await asyncio.sleep(BILD_ALLE)
        return erstes, False

    def _ordner(self) -> tuple[str, Path] | None:
        """In den Medien, dort sind die Bilder nur angemeldet zu sehen."""
        medien = self._a.hass.config.media_dirs
        if not medien:
            return None
        quelle = "local" if "local" in medien else next(iter(medien))
        return quelle, Path(medien[quelle]) / DOMAIN

    def bilder(self) -> list[dict[str, Any]]:
        """Gespeicherte Bilder, das neueste zuerst. Liest den Ordner, also nicht in der Ereignisschleife."""
        if (wo := self._ordner()) is None:
            return []
        quelle, ordner = wo
        return [
            {
                "wann": datei.stat().st_mtime,
                "kamera": "camera." + datei.stem.split("_", 2)[2],
                "grund": self.gruende.get(datei.name, ""),
                "pfad": f"/media/{quelle}/{DOMAIN}/{datei.name}",
            }
            for datei in sorted(ordner.glob("*_*_*.jpg"), reverse=True)
        ]

    def _lege_ab(self, kamera: str, inhalt: bytes, grund: str) -> str | None:
        if (wo := self._ordner()) is None:
            return None
        quelle, ordner = wo
        ordner.mkdir(parents=True, exist_ok=True)
        datei = ordner / f"{time.strftime('%Y-%m-%d_%H-%M-%S')}_{kamera.split('.')[1]}.jpg"
        datei.write_bytes(inhalt)
        for alt in sorted(ordner.glob("*.jpg"))[:-BILDER_BEHALTEN]:
            alt.unlink(missing_ok=True)
        da = {d.name for d in ordner.glob("*.jpg")}
        self.gruende = {n: g for n, g in {**self.gruende, datei.name: grund}.items() if n in da}
        return f"/media/{quelle}/{DOMAIN}/{datei.name}"

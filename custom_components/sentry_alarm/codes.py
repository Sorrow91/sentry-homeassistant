"""Codes je Person: gespeichert ist nur eine Prüfsumme."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

FEHLER_BIS_SPERRE = 5
SPERREN = (60, 300, 900)


def gueltig(code: Any) -> bool:
    """Wie am Gerät: 4 bis 6 Ziffern."""
    return isinstance(code, str) and code.isascii() and code.isdigit() and 4 <= len(code) <= 6


def neues_salz() -> str:
    return secrets.token_hex(16)


def pruefsumme(code: str, salz: str) -> str:
    """Bewusst langsam. In Home Assistant nicht in der Ereignisschleife aufrufen."""
    return hashlib.scrypt(code.encode(), salt=bytes.fromhex(salz), n=2**14, r=8, p=1).hex()


def geraetesumme(code: str, salz: str) -> str:
    """So rechnet ein Sentry-Gerät. Damit kennt es den Code nicht und nimmt ihn auch ohne Rückfrage an."""
    s = hashlib.sha256(bytes.fromhex(salz) + code.encode()).digest()
    for _ in range(999):
        s = hashlib.sha256(s).digest()
    return s.hex()


def _finde(buch: dict[str, Any], code: str) -> dict[str, Any] | None:
    # Ein Salz für alle: So reicht eine Rechnung, egal wie viele Personen es gibt
    summe = pruefsumme(code, buch["salz"])
    treffer = None
    for p in buch["personen"]:
        if hmac.compare_digest(p["hash"], summe):
            treffer = p
    return treffer


def vergeben(buch: dict[str, Any], code: str, ausser: str | None = None) -> bool:
    """Benutzt schon jemand anderes diesen Code?"""
    p = _finde(buch, code)
    return p is not None and p["id"] != ausser


@dataclass
class Antwort:
    person: dict[str, Any] | None = None
    gesperrt: int = 0


class Pruefer:
    """Prüft Codes und sperrt nach zu vielen falschen."""

    def __init__(self, buch: dict[str, Any], jetzt: Callable[[], float]) -> None:
        self.buch = buch
        self._jetzt = jetzt
        self.fehler = 0
        self._stufe = 0
        self._gesperrt_bis = 0.0

    @property
    def gesperrt(self) -> int:
        """Restliche Sperre in Sekunden."""
        return max(0, round(self._gesperrt_bis - self._jetzt()))

    def pruefe(self, code: Any, *, unbegrenzt: bool = False) -> Antwort:
        """Mit `unbegrenzt` zählt ein Code mit Ablaufdatum als falsch."""
        if self.gesperrt:
            return Antwort(gesperrt=self.gesperrt)
        p = _finde(self.buch, code) if gueltig(code) else None
        if p and p.get("an", True) and (not p.get("bis") or (not unbegrenzt and self._jetzt() < p["bis"])):
            self.fehler = self._stufe = 0
            return Antwort(p)
        self.fehler += 1
        if self.fehler % FEHLER_BIS_SPERRE == 0:
            self._gesperrt_bis = self._jetzt() + SPERREN[min(self._stufe, len(SPERREN) - 1)]
            self._stufe += 1
        return Antwort(gesperrt=self.gesperrt)

    def stand(self) -> dict[str, Any]:
        return {"fehler": self.fehler, "stufe": self._stufe, "bis": self._gesperrt_bis}

    def laden(self, stand: dict[str, Any]) -> None:
        self.fehler = stand.get("fehler", 0)
        self._stufe = stand.get("stufe", 0)
        self._gesperrt_bis = stand.get("bis", 0.0)

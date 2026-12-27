"""Koppeln mit einem Sentry-Gerät.

Im WLAN gibt es kein HTTPS. Beide Seiten tauschen deshalb Schlüssel aus (X25519) und zeigen eine Zahl, die davon
abhängt. Hängt sich jemand dazwischen, sind die Zahlen verschieden. Das Gerät legt sich vorher mit einer Prüfsumme
fest, sonst ließe sich die Zahl durch Probieren treffen. pairing.cpp in der Firmware rechnet genauso.
"""

from __future__ import annotations

import base64
from collections.abc import Awaitable, Callable
import hashlib
import hmac
import secrets
from typing import Any

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey


class Abgelehnt(Exception):
    """Es wird nichts daraus. `grund` ist ein Schlüssel für die Texte."""

    def __init__(self, grund: str) -> None:
        super().__init__(grund)
        self.grund = grund


def _summe(zweck: str, *teile: bytes) -> bytes:
    return hashlib.sha256(zweck.encode() + b"".join(teile)).digest()


class Kopplung:
    """Ein Versuch, ein Gerät zu koppeln."""

    def __init__(self, frage: Callable[[str], Awaitable[dict[str, Any]]]) -> None:
        self._frage = frage
        self._pk = b""
        self.zahl = 0
        self.schluessel = b""

    @property
    def psk(self) -> str:
        """Schlüssel für die Verbindung, wie ihn aioesphomeapi erwartet."""
        return base64.b64encode(self.schluessel).decode()

    async def async_start(self) -> None:
        """Danach steht die Zahl fest und ist am Display zu sehen."""
        sk = X25519PrivateKey.generate()
        meiner = sk.public_key().public_bytes_raw()
        try:
            a = await self._frage(f"start {meiner.hex()}")
            if a["stand"] == "nein":
                raise Abgelehnt(a["grund"])
            self._pk, zusage = bytes.fromhex(a["pk"]), bytes.fromhex(a["zusage"])
            gemeinsam = sk.exchange(X25519PublicKey.from_public_bytes(self._pk))
            meine = secrets.token_bytes(16)
            a = await self._frage(f"zahl {meine.hex()}")
            if a["stand"] == "nein":
                raise Abgelehnt(a["grund"])
            seine = bytes.fromhex(a["nonce"])
        except (KeyError, TypeError, ValueError) as err:
            raise Abgelehnt("fehler") from err
        if not hmac.compare_digest(_summe("sentry-zusage-1", meiner, self._pk, seine), zusage):
            raise Abgelehnt("fehler")
        alles = meiner + self._pk + meine + seine
        self.zahl = 100 + int.from_bytes(_summe("sentry-zahl-1", alles)[:4], "big") % 900
        self.schluessel = _summe("sentry-psk-1", gemeinsam, alles)

    async def async_fertig(self) -> bool:
        """Hat jemand am Display auf „Verbinden“ getippt?"""
        stand = (await self._frage(f"stand {self._pk.hex()[:16]}")).get("stand")
        if stand == "nein":
            raise Abgelehnt("abgebrochen")
        return stand == "ja"

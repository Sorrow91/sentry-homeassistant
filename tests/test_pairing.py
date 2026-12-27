"""Koppeln: gleiche Zahl auf beiden Seiten, danach derselbe Schlüssel."""

import hashlib

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
import pytest

from custom_components.sentry_alarm import pairing


def summe(*teile: bytes) -> bytes:
    return hashlib.sha256(b"".join(teile)).digest()


class Geraet:
    """Rechnet wie die Firmware in pairing.cpp."""

    def __init__(self) -> None:
        self.sk = X25519PrivateKey.from_private_bytes(b"\x11" * 32)
        self.pk = self.sk.public_key().public_bytes_raw()
        self.nonce = b"\x22" * 16
        self.antwort = "wartet"
        self.falsche_zusage = False

    async def frage(self, text: str) -> dict:
        was, _, wert = text.partition(" ")
        if was == "start":
            self.pk_ha = bytes.fromhex(wert)
            nonce = b"\x33" * 16 if self.falsche_zusage else self.nonce
            zusage = summe(b"sentry-zusage-1", self.pk_ha, self.pk, nonce)
            return {"stand": "offen", "pk": self.pk.hex(), "zusage": zusage.hex()}
        if was == "zahl":
            alles = self.pk_ha + self.pk + bytes.fromhex(wert) + self.nonce
            self.zahl = 100 + int.from_bytes(summe(b"sentry-zahl-1", alles)[:4], "big") % 900
            gemeinsam = self.sk.exchange(X25519PublicKey.from_public_bytes(self.pk_ha))
            self.psk = summe(b"sentry-psk-1", gemeinsam, alles)
            return {"stand": "wartet", "nonce": self.nonce.hex()}
        assert (was, wert) == ("stand", self.pk.hex()[:16])
        return {"stand": self.antwort}


async def test_gleiche_zahl_und_gleicher_schluessel() -> None:
    g = Geraet()
    k = pairing.Kopplung(g.frage)
    await k.async_start()
    assert k.zahl == g.zahl
    assert 100 <= k.zahl <= 999
    assert not await k.async_fertig()
    g.antwort = "ja"
    assert await k.async_fertig()
    assert k.schluessel == g.psk


async def test_untergeschobene_nonce_faellt_auf() -> None:
    g = Geraet()
    g.falsche_zusage = True
    with pytest.raises(pairing.Abgelehnt) as e:
        await pairing.Kopplung(g.frage).async_start()
    assert e.value.grund == "fehler"


@pytest.mark.parametrize("grund", ["alarm", "gekoppelt", "warten"])
async def test_sentry_lehnt_ab(grund: str) -> None:
    async def frage(_text: str) -> dict:
        return {"stand": "nein", "grund": grund}

    with pytest.raises(pairing.Abgelehnt) as e:
        await pairing.Kopplung(frage).async_start()
    assert e.value.grund == grund


async def test_am_display_abgebrochen() -> None:
    g = Geraet()
    k = pairing.Kopplung(g.frage)
    await k.async_start()
    g.antwort = "nein"
    with pytest.raises(pairing.Abgelehnt) as e:
        await k.async_fertig()
    assert e.value.grund == "abgebrochen"


async def test_unsinn_vom_geraet() -> None:
    async def frage(_text: str) -> dict:
        return {"stand": "offen", "pk": "00" * 32, "zusage": "zz"}

    with pytest.raises(pairing.Abgelehnt):
        await pairing.Kopplung(frage).async_start()

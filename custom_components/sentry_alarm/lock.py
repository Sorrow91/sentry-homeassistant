"""Das Türschloss schaltet den Alarm ein und aus.

Ein Nuki mit MQTT nennt zu jeder Bewegung, wer sie ausgelöst hat. Bei anderen Schlössern
ist nur „auf“ und „zu“ bekannt, dort gibt es das Einschalten beim Gehen nicht.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

# Auslöser laut Nuki
HAND, KNOPF, VON_SELBST_ZU = 1, 2, 6
AUFSCHLIESSEN = (1, 3, 4, 5)

ZUSAMMEN = 30  # So weit dürfen Nachricht und Bewegung auseinanderliegen
GEHEN = 180  # Vom Knopfdruck bis abgeschlossen ist
NACHT_WARTEN = 60
ZURUECK = 180


def lies_nuki(text: str) -> tuple[int, int, int] | None:
    """`lockActionEvent` lesen: Aktion, Auslöser und Zusatz (1 bei Auto Unlock)."""
    try:
        teile = [int(t) for t in text.split(",")]
    except ValueError:
        return None
    if len(teile) < 2:
        return None
    return teile[0], teile[1], teile[4] if len(teile) > 4 else 0


def _im_zeitraum(jetzt: int, von: str, bis: str) -> bool:
    a, b = (int(z[:2]) * 60 + int(z[3:5]) for z in (von, bis))
    return a <= jetzt < b if a <= b else jetzt >= a or jetzt < b


class Schloss:
    """Merkt sich, was an der Tür geschehen ist, und entscheidet daraus."""

    def __init__(
        self,
        konfig: dict[str, Any],
        nuki: bool,
        jetzt: Callable[[], float],
        minuten: Callable[[], int],
        alarm: Callable[[], tuple[str, str | None]],
        tu: Callable[..., None],
    ) -> None:
        self.konfig = konfig
        self._nuki = nuki
        self._jetzt = jetzt
        self._minuten = minuten
        self._alarm = alarm
        self._tu = tu
        self._lage: str | None = None
        self._bewegt = 0.0
        self._aktion: tuple[int, int, int] | None = None
        self._aktion_um = 0.0
        self._knopf_um: float | None = None
        self._knopf_bei_offen = False  # Beim Drücken stand die Tür schon offen
        self._tuer_offen = False
        self._tuer_klar = False  # Ein Türkontakt ist gewählt und meldet sich
        self._tuer_auf_um: float | None = None
        self._geplant: tuple[float, str] | None = None
        self._zurueck = False  # Geplant ist die Rückkehr nach Auto Unlock

    @property
    def faellig(self) -> float | None:
        return self._geplant[0] if self._geplant else None

    def tick(self) -> None:
        if not self._geplant or self._jetzt() < self._geplant[0]:
            return
        modus = self._geplant[1]
        self._geplant = None
        if self._zurueck and not self._tuer_klar:
            # Vielleicht ist jemand hereingekommen, das wäre sonst ein Fehlalarm
            return
        if self._alarm()[0] == "aus" and not self._tuer_offen:
            self._tu("ein", modus)

    def tuer(self, offen: bool | None) -> None:
        """Neue Lage der Tür, None ist „nicht erreichbar“."""
        self._tuer_klar = offen is not None
        if offen is None:
            return
        if offen and not self._tuer_offen:
            self._tuer_auf_um = self._jetzt()
            self._geplant = None
        self._tuer_offen = offen

    def schloss(self, neu: str) -> None:
        """Neue Lage: auf oder zu."""
        alt, self._lage = self._lage, neu
        if alt is None or alt == neu:
            return
        self._bewegt = self._jetzt()
        if not (self._zurueck and neu == "zu"):
            self._geplant = None
        self._entscheide()

    def aktion(self, aktion: int, ausloeser: int, zusatz: int = 0) -> None:
        """Nachricht vom Nuki, sie kommt vor oder nach der Bewegung."""
        self._aktion = (aktion, ausloeser, zusatz)
        self._aktion_um = self._jetzt()
        if ausloeser == KNOPF:
            self._knopf_um = self._aktion_um
            self._knopf_bei_offen = self._tuer_offen
        if self._bewegt and self._jetzt() - self._bewegt <= ZUSAMMEN:
            self._entscheide()

    def _entscheide(self) -> None:
        if self._lage == "auf":
            self._aufgeschlossen()
        else:
            self._abgeschlossen()

    def _passende_aktion(self, zum_oeffnen: bool) -> tuple[int, int, int] | None:
        a = self._aktion
        if a and self._jetzt() - self._aktion_um <= ZUSAMMEN and (a[0] in AUFSCHLIESSEN) == zum_oeffnen:
            return a
        return None

    def _aufgeschlossen(self) -> None:
        zustand, modus = self._alarm()
        if not self.konfig["aus"] or zustand == "aus":
            return
        a = self._passende_aktion(True)
        if self._nuki and a is None:
            return
        self._aktion = None
        if a and a[1] in (HAND, KNOPF):
            # Von innen: Das kann auch jemand sein, der nicht hier sein sollte
            k = self.konfig
            if (
                k["hand_aus"]
                and modus == "nacht"
                and _im_zeitraum(self._minuten(), k["hand_von"], k["hand_bis"])
            ):
                self._tu("aus")
            else:
                self._tu("hinweis")
            return
        self._tu("aus")
        if a and a[2] == 1 and self.konfig["zurueck"] and self._tuer_klar and modus and zustand == "an":
            self._plane(ZURUECK, modus, zurueck=True)

    def _abgeschlossen(self) -> None:
        if self._alarm()[0] != "aus" or self._tuer_offen or self._geplant:
            return
        jetzt, k = self._jetzt(), self.konfig
        if self._knopf_um is not None and jetzt - self._knopf_um <= GEHEN:
            # Hinausgegangen: Die Tür stand beim Drücken offen oder ging danach auf
            if self._knopf_bei_offen or (
                self._tuer_auf_um is not None and self._tuer_auf_um >= self._knopf_um
            ):
                self._knopf_um = None
                if k["gehen"]:
                    self._tu("ein", k["gehen"])
                return
            von_innen = True
        else:
            a = self._passende_aktion(False)
            von_innen = a is not None and a[1] == HAND if self._nuki else True
        if von_innen and k["nacht"] and _im_zeitraum(self._minuten(), k["nacht_von"], k["nacht_bis"]):
            self._plane(NACHT_WARTEN, "nacht")

    def _plane(self, warten: int, modus: str, *, zurueck: bool = False) -> None:
        self._geplant = (self._jetzt() + warten, modus)
        self._zurueck = zurueck

"""Alarmlogik mit gestellter Uhr und mitgeschriebenen Meldungen."""

import importlib.util
import sys
from pathlib import Path

ORDNER = Path(__file__).parent.parent / "custom_components" / "sentry_alarm"


def lade(name):
    """Ein Modul ohne Home Assistant laden: Der Kern muss allein laufen."""
    voll = f"sentry_kern_{name}"
    if voll not in sys.modules:
        spec = importlib.util.spec_from_file_location(voll, ORDNER / f"{name}.py")
        modul = importlib.util.module_from_spec(spec)
        sys.modules[voll] = modul
        spec.loader.exec_module(modul)
    return sys.modules[voll]


kern = lade("core")

TUER, KUECHE, SCHLAF = "binary_sensor.tuer", "binary_sensor.kueche", "binary_sensor.schlaf"
FLUR, WOHN, DIELE = "binary_sensor.b_flur", "binary_sensor.b_wohn", "binary_sensor.b_diele"
RAUCH, WASSER, DECKEL = "binary_sensor.rauch", "binary_sensor.wasser", "binary_sensor.deckel"
ALLE = ["abwesend", "zuhause", "nacht", "urlaub"]


def einstellungen():
    kontakt = {"art": "fenster", "modi": ["abwesend", "zuhause", "urlaub"], "sofort": True, "umgehen": True}
    melder = {"art": "bewegung", "modi": ["abwesend", "urlaub"], "sofort": True}
    return {
        "modi": {
            "abwesend": {"an": True, "gehen": 60, "kommen": 30},
            "zuhause": {"an": True, "gehen": 60, "kommen": 30},
            "nacht": {"an": True, "gehen": 0, "kommen": 30},
            "urlaub": {"an": False, "gehen": 60, "kommen": 30},
        },
        "sensoren": {
            TUER: {"art": "tuer", "modi": ALLE, "sofort": False, "umgehen": False},
            KUECHE: dict(kontakt),
            SCHLAF: dict(kontakt),
            FLUR: {**melder, "raum": "Flur"},
            DIELE: {**melder, "raum": "Flur"},
            WOHN: {**melder, "raum": "Wohnzimmer"},
            RAUCH: {"art": "rauch"},
            WASSER: {"art": "wasser"},
            DECKEL: {"art": "manipulation"},
        },
        "bewegung": {"regel": "zwei", "zeit": 300},
        "alarm": {"dauer": 180},
    }


class Haus:
    def __init__(self, bereit=True, stand=None, uhr=1000.0, **anders):
        self.uhr = uhr
        self.meldungen = []
        self.konfig = einstellungen()
        self.konfig.update(anders)
        self.z = kern.Zentrale(self.konfig, lambda: self.uhr, lambda art, d: self.meldungen.append((art, d)))
        if stand is not None:
            self.z.laden(stand)
        if bereit:
            for e in self.konfig["sensoren"]:
                self.z.sensor(e, "zu")
            self.z.bereit()

    def warte(self, sekunden):
        """Uhr weiterstellen und jeden fälligen Zeitpunkt genau treffen."""
        ziel = self.uhr + sekunden
        while (f := self.z.faellig) is not None and f <= ziel:
            self.uhr = max(self.uhr, f)
            self.z.tick()
        self.uhr = ziel
        self.z.tick()

    def auf(self, *namen):
        for n in namen:
            self.z.sensor(n, "offen")

    def zu(self, *namen):
        for n in namen:
            self.z.sensor(n, "zu")

    def kurz(self, name):
        self.auf(name)
        self.zu(name)

    def an(self, modus="abwesend"):
        assert self.z.einschalten(modus).ok
        self.warte(self.konfig["modi"][modus]["gehen"])
        assert self.z.zustand == "an", self.z.zustand
        self.meldungen.clear()
        return self

    @property
    def arten(self):
        return [a for a, _ in self.meldungen]

    def letzte(self, art):
        return [d for a, d in self.meldungen if a == art][-1]

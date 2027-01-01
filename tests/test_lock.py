"""Das Schloss schaltet ein und aus, ohne Home Assistant."""

from kern_hilfe import lade

lock = lade("lock")
HAND, KNOPF, APP = 1, 2, 0


class Tuer:
    def __init__(self, nuki=True, uhr="22:00", alarm=("aus", None), schloss="zu", tuer=False, **anders):
        self.t, self.uhr, self.alarm, self.getan = 1000.0, uhr, alarm, []
        self.konfig = {
            "aus": True, "gehen": "abwesend", "nacht": True, "nacht_von": "21:00", "nacht_bis": "06:00",
            "hand_aus": True, "hand_von": "05:00", "hand_bis": "21:00", "zurueck": True, **anders,
        }
        self.s = lock.Schloss(self.konfig, nuki, lambda: self.t, self._minuten, lambda: self.alarm, self._tu)
        if tuer is not None:
            self.s.tuer(tuer)
        self.s.schloss(schloss)

    def _minuten(self):
        h, m = self.uhr.split(":")
        return int(h) * 60 + int(m)

    def _tu(self, was, wert=None):
        self.getan.append((was, wert))
        if was == "ein":
            self.alarm = ("an", wert)
        elif was == "aus":
            self.alarm = ("aus", None)

    def warte(self, s):
        ziel = self.t + s
        while (f := self.s.faellig) is not None and f <= ziel:
            self.t = max(self.t, f)
            self.s.tick()
        self.t = ziel


def test_aufschliessen_von_aussen_schaltet_aus():
    t = Tuer(alarm=("an", "abwesend"))
    t.s.schloss("auf")
    assert t.getan == []
    t.s.aktion(1, APP)
    assert t.getan == [("aus", None)]


def test_reihenfolge_der_nachrichten_ist_egal():
    t = Tuer(alarm=("kommt", "abwesend"))
    t.s.aktion(1, APP)
    assert t.getan == []
    t.s.schloss("auf")
    assert t.getan == [("aus", None)]


def test_angekuendigt_aber_nicht_aufgeschlossen_bleibt_an():
    t = Tuer(alarm=("an", "abwesend"))
    t.s.aktion(1, APP)
    t.warte(60)
    t.s.schloss("auf")
    assert t.getan == []


def test_anderes_schloss_ohne_absender_schaltet_beim_aufschliessen_aus():
    t = Tuer(nuki=False, alarm=("an", "abwesend"))
    t.s.schloss("auf")
    assert t.getan == [("aus", None)]


def test_abgeschaltet_macht_das_schloss_nichts():
    t = Tuer(alarm=("an", "abwesend"), aus=False)
    t.s.schloss("auf")
    t.s.aktion(1, APP)
    assert t.getan == []


def test_von_hand_am_morgen_schaltet_die_nacht_aus():
    t = Tuer(alarm=("an", "nacht"), uhr="06:30")
    t.s.schloss("auf")
    t.s.aktion(1, HAND)
    assert t.getan == [("aus", None)]


def test_von_hand_mitten_in_der_nacht_gibt_nur_einen_hinweis():
    t = Tuer(alarm=("an", "nacht"), uhr="03:00")
    t.s.schloss("auf")
    t.s.aktion(1, HAND)
    assert t.getan == [("hinweis", None)]


def test_von_hand_bei_abwesend_schaltet_nie_aus():
    t = Tuer(alarm=("an", "abwesend"), uhr="12:00")
    t.s.schloss("auf")
    t.s.aktion(1, HAND)
    assert t.getan == [("hinweis", None)]


def test_beim_gehen_schaltet_der_knopf_ein():
    t = Tuer(uhr="12:00")
    t.s.aktion(4, KNOPF)
    t.s.schloss("auf")
    t.s.tuer(True)
    t.warte(5)
    t.s.tuer(False)
    t.warte(20)
    t.s.schloss("zu")
    assert t.getan == [("ein", "abwesend")]


def test_beim_gehen_zaehlt_der_knopf_auch_bei_offener_tuer():
    t = Tuer(uhr="18:33", schloss="auf")
    t.s.tuer(True)
    t.warte(8)
    t.s.aktion(4, KNOPF)
    t.warte(8)
    t.s.tuer(False)
    t.s.schloss("zu")
    assert t.getan == [("ein", "abwesend")]


def test_knopf_bei_offener_tuer_gilt_nur_drei_minuten():
    t = Tuer(uhr="18:33", schloss="auf")
    t.s.tuer(True)
    t.s.aktion(4, KNOPF)
    t.warte(181)
    t.s.tuer(False)
    t.s.schloss("zu")
    assert t.getan == []


def test_heimkommen_und_knopf_bei_geschlossener_tuer_ist_kein_gehen():
    t = Tuer(uhr="18:33", schloss="auf")
    t.s.tuer(True)
    t.warte(5)
    t.s.tuer(False)
    t.warte(5)
    t.s.aktion(4, KNOPF)
    t.warte(20)
    t.s.schloss("zu")
    assert t.getan == []


def test_heimkommen_und_abschliessen_ist_kein_gehen():
    t = Tuer(uhr="12:00")
    t.s.aktion(1, APP)
    t.s.schloss("auf")
    t.s.tuer(True)
    t.s.tuer(False)
    t.s.aktion(2, HAND)
    t.s.schloss("zu")
    t.warte(300)
    assert t.getan == []


def test_abends_von_innen_abschliessen_schaltet_nach_einer_minute_nacht_ein():
    t = Tuer(schloss="auf")
    t.s.aktion(2, HAND)
    t.s.schloss("zu")
    t.warte(59)
    assert t.getan == []
    t.warte(1)
    assert t.getan == [("ein", "nacht")]


def test_wieder_aufgeschlossen_bleibt_die_nacht_aus():
    t = Tuer(schloss="auf")
    t.s.aktion(2, HAND)
    t.s.schloss("zu")
    t.warte(30)
    t.s.schloss("auf")
    t.warte(100)
    assert t.getan == []


def test_tagsueber_wird_nur_abgeschlossen():
    t = Tuer(schloss="auf", uhr="15:00")
    t.s.aktion(2, HAND)
    t.s.schloss("zu")
    t.warte(100)
    assert t.getan == []


def test_automatisches_abschliessen_schaltet_nicht_ein():
    t = Tuer(schloss="auf")
    t.s.aktion(2, 6)
    t.s.schloss("zu")
    t.warte(100)
    assert t.getan == []


def test_anderes_schloss_schaltet_abends_auch_ein():
    t = Tuer(nuki=False, schloss="auf")
    t.s.schloss("zu")
    t.warte(60)
    assert t.getan == [("ein", "nacht")]


def test_schon_eingeschaltet_bleibt_der_modus():
    t = Tuer(schloss="auf", alarm=("an", "zuhause"))
    t.s.aktion(2, HAND)
    t.s.schloss("zu")
    t.warte(100)
    assert t.getan == []


def test_auto_unlock_ohne_tueroeffnen_schaltet_wieder_ein():
    t = Tuer(alarm=("an", "abwesend"), uhr="12:00")
    t.s.aktion(1, 0, 1)
    t.s.schloss("auf")
    t.warte(180)
    assert t.getan == [("aus", None), ("ein", "abwesend")]


def test_auto_unlock_und_von_selbst_wieder_zu_schaltet_trotzdem_wieder_ein():
    t = Tuer(alarm=("an", "abwesend"), uhr="12:00")
    t.s.aktion(1, 0, 1)
    t.s.schloss("auf")
    t.warte(60)
    t.s.schloss("zu")
    t.warte(120)
    assert t.getan == [("aus", None), ("ein", "abwesend")]


def test_auto_unlock_mit_tueroeffnen_bleibt_aus():
    t = Tuer(alarm=("an", "abwesend"), uhr="12:00")
    t.s.aktion(1, 0, 1)
    t.s.schloss("auf")
    t.s.tuer(True)
    t.warte(400)
    assert t.getan == [("aus", None)]


def test_ohne_tuerkontakt_schaltet_auto_unlock_nicht_wieder_ein():
    t = Tuer(tuer=None, alarm=("an", "abwesend"), uhr="12:00")
    t.s.aktion(1, 0, 1)
    t.s.schloss("auf")
    t.warte(400)
    assert t.getan == [("aus", None)]


def test_tuerkontakt_nicht_erreichbar_schaltet_nicht_wieder_ein():
    t = Tuer(alarm=("an", "abwesend"), uhr="12:00")
    t.s.aktion(1, 0, 1)
    t.s.schloss("auf")
    t.warte(60)
    t.s.tuer(None)
    t.warte(400)
    assert t.getan == [("aus", None)]


def test_tuerkontakt_kurz_weg_schaltet_trotzdem_wieder_ein():
    t = Tuer(alarm=("an", "abwesend"), uhr="12:00")
    t.s.aktion(1, 0, 1)
    t.s.schloss("auf")
    t.s.tuer(None)
    t.warte(60)
    t.s.tuer(False)
    t.warte(120)
    assert t.getan == [("aus", None), ("ein", "abwesend")]


def test_ohne_tuerkontakt_schaltet_abends_weiter_ein():
    t = Tuer(tuer=None, schloss="auf")
    t.s.aktion(2, HAND)
    t.s.schloss("zu")
    t.warte(60)
    assert t.getan == [("ein", "nacht")]


def test_start_von_home_assistant_schaltet_nichts():
    t = Tuer(nuki=False, schloss="auf", alarm=("an", "abwesend"))
    assert t.getan == []


def test_nuki_nachricht_lesen():
    assert lock.lies_nuki("4,2,0,0,1") == (4, 2, 1)
    assert lock.lies_nuki("1,0,123") == (1, 0, 0)
    assert lock.lies_nuki("quatsch") is None

"""Szenarien der Alarmlogik, ohne Home Assistant."""

import pytest
from kern_hilfe import DECKEL, DIELE, FLUR, KUECHE, RAUCH, SCHLAF, TUER, WASSER, WOHN, Haus


# Einschalten und Ausschalten


def test_nach_der_zeit_zum_rausgehen_ist_die_anlage_an():
    h = Haus()
    assert h.z.einschalten("abwesend").ok
    assert (h.z.zustand, h.z.modus, h.z.dauer) == ("geht", "abwesend", 60)
    h.warte(59)
    assert h.z.zustand == "geht"
    h.warte(1)
    assert (h.z.zustand, h.z.modus) == ("an", "abwesend")
    assert h.arten == ["geht", "eingeschaltet"]


def test_ohne_zeit_zum_rausgehen_sofort_an():
    h = Haus()
    h.z.einschalten("nacht")
    assert h.z.zustand == "an"
    assert h.arten == ["eingeschaltet"]


def test_sofort_ueberspringt_die_zeit_zum_rausgehen():
    h = Haus()
    h.z.einschalten("abwesend", sofort=True)
    assert h.z.zustand == "an"


def test_abgeschalteter_modus_wird_abgelehnt():
    h = Haus()
    e = h.z.einschalten("urlaub")
    assert (e.ok, e.grund) == (False, "modus")
    assert h.z.zustand == "aus"


def test_ausschalten_waehrend_des_countdowns():
    h = Haus()
    h.z.einschalten("abwesend")
    h.z.ausschalten("Anna")
    h.warte(100)
    assert (h.z.zustand, h.z.modus, h.z.faellig) == ("aus", None, None)
    assert h.letzte("ausgeschaltet")["wer"] == "Anna"


def test_doppelt_ausschalten_meldet_nur_einmal():
    h = Haus().an()
    h.z.ausschalten()
    h.z.ausschalten()
    assert h.arten == ["ausgeschaltet"]


def test_gleicher_modus_noch_einmal_aendert_nichts():
    h = Haus().an()
    assert h.z.einschalten("abwesend").ok
    assert h.z.zustand == "an"
    assert h.arten == []


def test_gleicher_modus_im_countdown_startet_die_zeit_nicht_neu():
    h = Haus()
    h.z.einschalten("abwesend")
    h.warte(40)
    h.z.einschalten("abwesend")
    h.warte(20)
    assert h.z.zustand == "an"


def test_modus_im_countdown_wechseln():
    h = Haus()
    h.z.einschalten("abwesend")
    h.warte(10)
    h.z.einschalten("nacht")
    assert (h.z.zustand, h.z.modus) == ("an", "nacht")


def test_waehrend_alarm_kein_moduswechsel():
    h = Haus().an()
    h.auf(KUECHE)
    e = h.z.einschalten("nacht")
    assert (e.ok, e.grund) == (False, "alarm")
    assert h.z.zustand == "alarm"


# Offene Sensoren beim Einschalten


def test_offenes_fenster_wird_uebergangen_und_genannt():
    h = Haus()
    h.auf(KUECHE)
    h.z.einschalten("abwesend", sofort=True)
    assert h.z.zustand == "an"
    assert h.z.umgangen == [KUECHE]
    assert h.letzte("eingeschaltet")["umgangen"] == [KUECHE]


def test_uebergangenes_fenster_wird_nach_dem_schliessen_wieder_ueberwacht():
    h = Haus()
    h.auf(KUECHE)
    h.z.einschalten("abwesend", sofort=True)
    h.zu(KUECHE)
    assert h.z.umgangen == []
    h.auf(KUECHE)
    assert h.z.zustand == "alarm"


def test_uebergangenes_fenster_mit_funkloch_loest_nicht_aus():
    h = Haus()
    h.auf(KUECHE)
    h.z.einschalten("abwesend", sofort=True)
    h.z.sensor(KUECHE, "unklar")
    h.auf(KUECHE)
    assert h.z.zustand == "an"


def test_offene_wohnungstuer_verhindert_das_sofortige_einschalten():
    h = Haus()
    h.auf(TUER)
    e = h.z.einschalten("nacht")
    assert (e.ok, e.grund, e.offen) == (False, "offen", [TUER])
    assert h.z.zustand == "aus"
    assert h.letzte("fehlgeschlagen")["offen"] == [TUER]


def test_wohnungstuer_darf_beim_rausgehen_auf_und_zu():
    h = Haus()
    h.auf(TUER)
    assert h.z.einschalten("abwesend").ok
    h.warte(30)
    h.zu(TUER)
    h.warte(30)
    assert h.z.zustand == "an"


def test_wohnungstuer_am_ende_noch_offen_schaltet_nicht_ein():
    h = Haus()
    h.z.einschalten("abwesend")
    h.auf(TUER)
    h.warte(60)
    assert h.z.zustand == "aus"
    assert h.letzte("fehlgeschlagen")["offen"] == [TUER]


def test_misslungener_wechsel_laesst_den_alten_modus_an():
    h = Haus().an("zuhause")
    h.z.einschalten("abwesend")
    h.auf(TUER)
    h.warte(60)
    assert (h.z.zustand, h.z.modus) == ("an", "zuhause")
    assert h.z.umgangen == [TUER]


def test_trotzdem_uebergeht_auch_die_tuer():
    h = Haus()
    h.auf(TUER)
    assert h.z.einschalten("nacht", trotzdem=True).ok
    assert h.z.umgangen == [TUER]


def test_sensor_ausserhalb_des_modus_stoert_nicht():
    h = Haus()
    h.auf(KUECHE)
    h.z.einschalten("nacht")
    assert h.z.umgangen == []


def test_bewegung_und_stumme_sensoren_verhindern_das_einschalten_nicht():
    h = Haus()
    h.auf(FLUR)
    h.z.sensor(TUER, "unklar")
    assert h.z.einschalten("abwesend", sofort=True).ok


# Auslösen


def test_fenster_loest_sofort_aus():
    h = Haus().an()
    h.auf(KUECHE)
    assert (h.z.zustand, h.z.ausloeser) == ("alarm", [KUECHE])
    assert h.arten == ["alarm"]


def test_tuer_laesst_zeit_zum_ausschalten():
    h = Haus().an()
    h.auf(TUER)
    assert (h.z.zustand, h.z.dauer) == ("kommt", 30)
    h.warte(29)
    h.z.ausschalten()
    assert "alarm" not in h.arten


def test_nach_der_zeit_zum_ausschalten_kommt_der_alarm():
    h = Haus().an()
    h.kurz(TUER)
    h.warte(30)
    assert (h.z.zustand, h.z.ausloeser) == ("alarm", [TUER])


def test_tuer_ohne_zeit_zum_ausschalten_loest_sofort_aus():
    h = Haus()
    h.konfig["modi"]["nacht"]["kommen"] = 0
    h.an("nacht")
    h.auf(TUER)
    assert h.z.zustand == "alarm"


def test_fenster_waehrend_des_heimkommens_loest_sofort_aus():
    h = Haus().an()
    h.auf(TUER)
    h.auf(KUECHE)
    assert h.z.zustand == "alarm"
    assert h.z.ausloeser == [TUER, KUECHE]


def test_ausgeschaltet_loest_nichts_aus():
    h = Haus()
    h.auf(TUER, KUECHE, FLUR, WOHN)
    assert (h.z.zustand, h.arten) == ("aus", [])


def test_nach_dem_alarm_bleibt_die_anlage_an():
    h = Haus().an()
    h.auf(KUECHE)
    h.warte(180)
    assert (h.z.zustand, h.z.modus, h.z.umgangen) == ("an", "abwesend", [KUECHE])
    assert h.arten == ["alarm", "alarm_ende"]
    h.auf(SCHLAF)
    assert h.z.zustand == "alarm"


def test_ohne_dauer_laeuft_der_alarm_bis_zum_ausschalten():
    h = Haus(alarm={"dauer": 0}).an()
    h.auf(KUECHE)
    h.warte(100000)
    assert h.z.zustand == "alarm"


def test_weitere_ausloeser_werden_waehrend_des_alarms_ergaenzt():
    h = Haus().an()
    h.auf(KUECHE)
    h.auf(SCHLAF)
    assert h.z.ausloeser == [KUECHE, SCHLAF]
    assert h.arten == ["alarm", "weiterer_ausloeser"]


def test_von_hand_ausgeloest_und_danach_wieder_aus():
    h = Haus()
    h.z.ausloesen()
    assert h.z.zustand == "alarm"
    h.warte(180)
    assert h.z.zustand == "aus"


def test_funkloch_bei_geschlossenem_fenster_dann_offen_loest_aus():
    h = Haus().an()
    h.z.sensor(KUECHE, "unklar")
    assert h.z.zustand == "an"
    h.auf(KUECHE)
    assert h.z.zustand == "alarm"


def test_ausgeschalteter_sensor_zaehlt_nicht():
    h = Haus()
    h.konfig["sensoren"][KUECHE]["an"] = False
    h.an()
    h.auf(KUECHE)
    assert h.z.zustand == "an"


# Bewegung


def test_ein_raum_ist_nur_ein_hinweis():
    h = Haus().an()
    h.kurz(FLUR)
    assert (h.z.zustand, h.arten) == ("an", ["hinweis"])
    assert h.letzte("hinweis")["raum"] == "Flur"


def test_zwei_raeume_in_der_zeit_sind_ein_alarm():
    h = Haus().an()
    h.kurz(FLUR)
    h.warte(299)
    h.kurz(WOHN)
    assert (h.z.zustand, h.z.ausloeser) == ("alarm", [FLUR, WOHN])


def test_zwei_raeume_mit_zu_viel_abstand_sind_zwei_hinweise():
    h = Haus().an()
    h.kurz(FLUR)
    h.warte(301)
    h.kurz(WOHN)
    assert (h.z.zustand, h.arten) == ("an", ["hinweis", "hinweis"])


def test_zwei_melder_im_selben_raum_zaehlen_als_einer():
    h = Haus().an()
    h.kurz(FLUR)
    h.kurz(DIELE)
    h.kurz(FLUR)
    assert (h.z.zustand, h.arten) == ("an", ["hinweis"])


def test_dauernd_erkannte_bewegung_zaehlt_weiter():
    h = Haus().an()
    h.auf(FLUR)
    h.warte(1000)
    h.auf(WOHN)
    assert h.z.zustand == "alarm"


def test_auf_wunsch_alarm_schon_bei_einem_raum():
    h = Haus(bewegung={"regel": "eins", "zeit": 300}).an()
    h.kurz(FLUR)
    assert h.z.zustand == "alarm"


def test_beim_heimkommen_loest_bewegung_nicht_aus():
    h = Haus(bewegung={"regel": "eins", "zeit": 300}).an()
    h.auf(TUER)
    h.auf(FLUR, WOHN)
    assert h.z.zustand == "kommt"


def test_bewegung_nur_in_ihren_modi():
    h = Haus().an("zuhause")
    h.kurz(FLUR)
    h.kurz(WOHN)
    assert (h.z.zustand, h.arten) == ("an", [])


def test_bewegung_vor_dem_einschalten_zaehlt_nicht():
    h = Haus()
    h.auf(FLUR)
    h.an()
    h.kurz(WOHN)
    assert (h.z.zustand, h.arten) == ("an", ["hinweis"])


def test_funkloch_bei_laufender_bewegung_ist_keine_neue_bewegung():
    h = Haus()
    h.auf(FLUR)
    h.an()
    h.z.sensor(FLUR, "unklar")
    h.auf(FLUR)
    assert h.arten == []


def test_ausschalten_vergisst_gesehene_bewegung():
    h = Haus().an()
    h.kurz(FLUR)
    h.z.ausschalten()
    h.z.einschalten("abwesend", sofort=True)
    h.kurz(WOHN)
    assert h.z.zustand == "an"


# Saugroboter


def test_saugroboter_haelt_nur_die_bewegungsmelder_an():
    h = Haus().an()
    h.z.saugt(True)
    h.kurz(FLUR)
    h.kurz(WOHN)
    assert (h.z.zustand, h.arten) == ("an", [])
    h.auf(KUECHE)
    assert h.z.zustand == "alarm"


def test_nach_dem_saugen_noch_eine_minute_pause():
    h = Haus().an()
    h.z.saugt(True)
    h.z.saugt(False)
    h.warte(59)
    h.kurz(FLUR)
    assert h.arten == []
    h.warte(2)
    h.kurz(FLUR)
    assert h.arten == ["hinweis"]


# Rauch, Wasser, Manipulation


@pytest.mark.parametrize("sensor,art", [(RAUCH, "rauch"), (WASSER, "wasser")])
def test_gefahr_wird_auch_ausgeschaltet_gemeldet(sensor, art):
    h = Haus()
    h.auf(sensor)
    assert h.letzte("gefahr") == {"sensor": sensor, "art": art}
    assert (h.z.zustand, h.z.gefahren) == ("aus", [sensor])


def test_entwarnung_erst_wenn_der_melder_sie_gibt():
    h = Haus()
    h.auf(RAUCH)
    h.z.sensor(RAUCH, "unklar")
    h.auf(RAUCH)
    assert h.arten == ["gefahr"]
    h.zu(RAUCH)
    assert h.arten == ["gefahr", "entwarnung"]
    assert h.z.gefahren == []


@pytest.mark.parametrize("neu", [None, {"art": "rauch", "an": False}, {"art": "fenster", "modi": ["abwesend"]}])
def test_ohne_den_melder_gibt_es_keine_gefahr_mehr(neu):
    h = Haus()
    h.auf(RAUCH)
    h.auf(WASSER)
    if neu:
        h.konfig["sensoren"][RAUCH] = neu
    else:
        del h.konfig["sensoren"][RAUCH]
    h.z.sensoren_geaendert()
    assert h.z.gefahren == [WASSER]
    # Niemand weiß, ob der Rauch weg ist
    assert "entwarnung" not in h.arten


def test_ausschalten_beendet_keine_gefahr():
    h = Haus().an()
    h.auf(RAUCH)
    h.z.ausschalten()
    assert h.z.gefahren == [RAUCH]


def test_manipulation_wird_gemeldet_ohne_alarm():
    h = Haus()
    h.auf(DECKEL)
    h.z.sensor(DECKEL, "unklar")
    h.auf(DECKEL)
    assert (h.z.zustand, h.arten) == ("aus", ["manipulation"])


# Neustart


def neustart(h, pause=0, offen=()):
    n = Haus(bereit=False, stand=h.z.stand(), uhr=h.uhr + pause)
    for e in n.konfig["sensoren"]:
        n.z.sensor(e, "offen" if e in offen else "zu")
    n.z.bereit()
    return n


def test_neustart_schaltet_nicht_aus():
    h = Haus()
    h.auf(KUECHE)
    h.z.einschalten("abwesend", sofort=True)
    n = neustart(h, 30, [KUECHE])
    assert (n.z.zustand, n.z.modus, n.z.umgangen, n.arten) == ("an", "abwesend", [KUECHE], [])


def test_waehrend_des_neustarts_geoeffnet_loest_aus():
    n = neustart(Haus().an(), 30, [KUECHE])
    assert n.z.zustand == "alarm"


def test_countdown_laeuft_ueber_den_neustart_weiter():
    h = Haus()
    h.z.einschalten("abwesend")
    n = neustart(h, 20)
    assert n.z.zustand == "geht"
    n.warte(40)
    assert n.z.zustand == "an"


def test_abgelaufene_zeit_zum_ausschalten_wird_nach_dem_neustart_zum_alarm():
    h = Haus().an()
    h.auf(TUER)
    assert neustart(h, 45).z.zustand == "alarm"


def test_vor_dem_ende_des_starts_wird_nichts_ausgeloest():
    n = Haus(bereit=False, stand=Haus().an().z.stand())
    n.auf(KUECHE)
    assert n.z.zustand == "an"
    n.z.bereit()
    assert n.z.zustand == "alarm"


def test_bewegung_beim_start_ist_keine_neue_bewegung():
    assert neustart(Haus().an(), 5, [FLUR]).arten == []


def test_spaet_gemeldetes_offenes_fenster_loest_nach_dem_start_aus():
    n = Haus(bereit=False, stand=Haus().an().z.stand())
    n.z.bereit()
    n.auf(KUECHE)
    assert n.z.zustand == "alarm"


def test_entwarnung_nach_dem_neustart():
    h = Haus()
    h.auf(RAUCH)
    assert neustart(h).arten == ["entwarnung"]
    n = neustart(h, 0, [RAUCH])
    assert (n.arten, n.z.gefahren) == ([], [RAUCH])


def test_kaputter_stand_startet_ausgeschaltet():
    n = Haus(stand={"zustand": "unsinn", "modus": 5})
    assert n.z.zustand == "aus"

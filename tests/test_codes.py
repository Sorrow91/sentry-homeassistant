"""Codes je Person."""

from kern_hilfe import lade

codes = lade("codes")


class Uhr:
    t = 1000.0

    def __call__(self):
        return self.t


def buch(*personen):
    salz = codes.neues_salz()
    b = {"salz": salz, "personen": []}
    for i, (name, code, extra) in enumerate(personen):
        b["personen"].append({"id": str(i), "name": name, "an": True, "hash": codes.pruefsumme(code, salz), **extra})
    return b


def test_jede_person_wird_an_ihrem_code_erkannt():
    u = Uhr()
    p = codes.Pruefer(buch(("Anna", "1234", {}), ("Ben", "5678", {})), u)
    assert p.pruefe("5678").person["name"] == "Ben"
    assert p.pruefe("1234").person["name"] == "Anna"
    assert p.pruefe("0000").person is None


def test_code_steht_nicht_im_klartext():
    assert "1234" not in str(buch(("Anna", "1234", {})))


def test_gast_nur_bis_zum_datum():
    u = Uhr()
    p = codes.Pruefer(buch(("Gast", "1234", {"bis": 2000.0})), u)
    assert p.pruefe("1234").person
    u.t = 2001
    assert p.pruefe("1234").person is None


def test_abgeschaltete_person_kommt_nicht_hinein():
    p = codes.Pruefer(buch(("Anna", "1234", {"an": False})), Uhr())
    assert p.pruefe("1234").person is None


def test_fuenf_falsche_sperren_eine_minute():
    u = Uhr()
    p = codes.Pruefer(buch(("Anna", "1234", {})), u)
    for _ in range(4):
        assert not p.pruefe("0000").gesperrt
    assert p.pruefe("0000").gesperrt == 60
    r = p.pruefe("1234")
    assert (r.person, r.gesperrt) == (None, 60)
    u.t += 60
    assert p.pruefe("1234").person


def test_sperren_werden_laenger_bis_der_richtige_code_kommt():
    u = Uhr()
    p = codes.Pruefer(buch(("Anna", "1234", {})), u)
    dauer = []
    for _ in range(4):
        for _ in range(5):
            r = p.pruefe("0000")
        dauer.append(r.gesperrt)
        u.t += r.gesperrt
    assert dauer == [60, 300, 900, 900]
    assert p.pruefe("1234").person
    assert p.fehler == 0


def test_sperre_ueberlebt_den_neustart():
    u = Uhr()
    b = buch(("Anna", "1234", {}))
    p = codes.Pruefer(b, u)
    for _ in range(5):
        p.pruefe("0000")
    n = codes.Pruefer(b, u)
    n.laden(p.stand())
    assert n.pruefe("1234").person is None


def test_nur_vier_bis_sechs_ziffern():
    assert [codes.gueltig(c) for c in ("123", "1234", "123456", "1234567", "12a4", "", None)] == [
        False, True, True, False, False, False, False]


def test_vergebener_code_wird_erkannt():
    b = buch(("Anna", "1234", {}))
    assert codes.vergeben(b, "1234")
    assert not codes.vergeben(b, "1234", ausser="0")
    assert not codes.vergeben(b, "4321")

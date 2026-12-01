"""Zufall: die vektorisierte Fassung gegen die skalare Vorlage `uuh_rng` (decimal), Ströme je Zweck, Aufträge und Uhren des Krans."""

import decimal

import numpy as np
import pytest

import uuh_rng
import uuh_zufall as F

CTX = decimal.Context(prec=45)


def ulp_abstand(a, b):
    """Zahl der darstellbaren Gleitkommazahlen zwischen a und b (gleiches Vorzeichen vorausgesetzt)."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    assert np.all(np.signbit(a) == np.signbit(b))
    return np.abs(np.abs(a).view(np.int64) - np.abs(b).view(np.int64))


def test_splitmix64_startwerte():
    """Veröffentlichte erste Ausgabe von SplitMix64 mit Zustand 0."""
    assert uuh_rng.SplitMix64(0).next_u64() == 0xE220A8397B1DCDAF


@pytest.mark.parametrize("zustand", [0, 1, 35, 2**63 + 12345, 2**64 - 1])
def test_gleichverteilung_ist_bitgleich_zur_vorlage(zustand):
    ref = uuh_rng.SplitMix64(zustand)
    erwartet = [ref.random() for _ in range(500)]
    assert F.gleichverteilt(zustand, 500).tolist() == erwartet
    assert F.gleichverteilt(zustand, 100, ab=137).tolist() == erwartet[137:237]


def test_logarithmus_hoechstens_ein_ulp():
    x = 1.0 - F.gleichverteilt(7, 3000)
    x = np.concatenate([x, [1.0, 2.0**-53, 1.0 - 2.0**-53, 1e-12, 0.5, 0.75, 1.4142135623730951]])
    ref = np.array([uuh_rng.exact_log(float(v)) for v in x])
    assert ulp_abstand(F.vln(x)[ref != 0], ref[ref != 0]).max() <= 1
    assert F.vln(np.array([1.0]))[0] == 0.0


def test_kosinus_hoechstens_ein_ulp():
    x = np.concatenate([2.0 * np.pi * F.gleichverteilt(8, 600), 2.0 * np.pi * np.array([0.0, 0.25, 0.5, 0.75, 0.125, 0.999999])])
    ref = np.array([uuh_rng.exact_cos(float(v)) for v in x])
    assert ulp_abstand(F.vcos(x), ref).max() <= 1


def test_exponentialfunktion_hoechstens_ein_ulp():
    x = F.LOG_MITTEL + F.LOG_STREUUNG * (F.gleichverteilt(9, 3000) * 12.0 - 6.0)
    ref = np.array([float(CTX.exp(decimal.Decimal(float(v)))) for v in x])
    assert ulp_abstand(F.vexp(x), ref).max() <= 1


def test_konstante_der_lognormalverteilung():
    assert F.LOG_VAR == uuh_rng.exact_log(1.25)


def test_exponentielle_werte_gegen_die_vorlage():
    """Dieselbe Rechnung wie `expovariate(1)` der Vorlage, Abweichung höchstens 1 ulp (aus dem Logarithmus)."""
    zustand = F.strom_zustand(35, F.ANKUNFT)
    ref = uuh_rng.SplitMix64(zustand)
    erwartet = np.array([ref.expovariate(1.0) for _ in range(2000)])
    assert ulp_abstand(F.standard_exponential(F.gleichverteilt(zustand, 2000)), erwartet).max() <= 1


@pytest.mark.parametrize("art", ["exp", "erlang", "logn"])
def test_dauern_in_ticks_gleich_der_skalaren_vorlage(art):
    """Auf Ticks aufgerundet liefern die skalare Vorlage und die vektorisierte Fassung an dieser Stichprobe dieselben Dauern."""
    zustand = F.strom_zustand(35, F.DAUER)
    ref = uuh_rng.SplitMix64(zustand)
    if art == "exp":
        skalar = [2.0 * ref.expovariate(1.0) for _ in range(1000)]
    elif art == "erlang":
        skalar = []
        for _ in range(300):
            teile = [ref.expovariate(1.0) for _ in range(4)]
            skalar.append(0.5 * (teile[0] + teile[1] + teile[2] + teile[3]))
    else:
        skalar = [2.0 * float(CTX.exp(decimal.Decimal(F.LOG_MITTEL + F.LOG_STREUUNG * ref.normal()))) for _ in range(300)]
    assert F.ticks_aufgerundet(F.dauern_minuten(art, zustand, len(skalar))).tolist() == F.ticks_aufgerundet(np.array(skalar)).tolist()


def test_aufrunden_und_mindestdauer():
    assert F.ticks_aufgerundet(np.array([0.0, 1e-9, 1 / 60000, 2.0, 2.0 + 1e-9])).tolist() == [1, 1, 1, 120000, 120001]


@pytest.mark.parametrize("art", ["exp", "fest", "uni", "erlang", "logn"])
def test_dauer_haengt_am_auftrag_nicht_an_anzahl_oder_stelle(art):
    zustand = F.strom_zustand(4, F.DAUER)
    lang = F.dauern_minuten(art, zustand, 3000)
    assert F.dauern_minuten(art, zustand, 100).tolist() == lang[:100].tolist()
    assert F.dauern_minuten(art, zustand, 64, ab=1000).tolist() == lang[1000:1064].tolist()
    kurz, viel = F.Auftraege(art, 0.36, 100, 4), F.Auftraege(art, 0.36, 5000, 4)
    assert kurz.ankunft.tolist() == viel.ankunft[:100].tolist() and kurz.dauer.tolist() == viel.dauer[:100].tolist()


@pytest.mark.parametrize("art", ["exp", "uni", "erlang", "logn"])
def test_neu_gezogene_dauer_haengt_nur_an_seed_auftrag_und_versuch(art):
    a, b = F.Auftraege(art, 0.36, 2000, 9), F.Auftraege(art, 0.2, 5000, 9)
    for versuch in (2, 3, 40):
        ganz = F.ticks_aufgerundet(F.dauern_minuten(art, F.versuch_zustand(9, versuch), 2000))
        stellen = [1999, 0, F.NEU_BLOCK - 1, F.NEU_BLOCK, 731]
        assert [a.neue_dauer(i, versuch) for i in stellen] == [int(ganz[i]) for i in stellen]
        assert [b.neue_dauer(i, versuch) for i in stellen] == [int(ganz[i]) for i in stellen]
    assert a.neue_dauer(5, 2) != a.neue_dauer(5, 3) and a.neue_dauer(5, 2) != a.dauer[5]


def test_stroeme_je_zweck_seed_und_versuch_verschieden():
    zwecke = (F.ANKUNFT, F.DAUER, F.NEUDAUER, F.ARBEITSZEIT, F.REPARATUR, F.SCHICHT_ANKUNFT, F.SCHICHT_DAUER)
    zustaende = [F.strom_zustand(s, z) for s in range(50) for z in zwecke]
    zustaende += [F.versuch_zustand(s, v) for s in range(50) for v in range(2, 40)]
    assert len(set(zustaende)) == len(zustaende)
    assert len(set(zwecke)) == len(zwecke)


def test_uhren_des_krans_wachsen_ohne_die_werte_zu_aendern():
    kurz, lang = F.Uhrfolge(35, F.ARBEITSZEIT, 60.0, block=4), F.Uhrfolge(35, F.ARBEITSZEIT, 60.0, block=5000)
    assert [kurz[k] for k in range(3000)] == lang.erste(3000).tolist()
    assert kurz.erste(10).tolist() == lang.erste(10).tolist()


def test_alle_regeln_sehen_dieselbe_ausfallfolge_auch_bei_anderer_ausfallrate_dieselben_standardwerte():
    arbeit, reparatur = F.uhren_des_krans(7, 1 / 60, 20 / 3)
    doppelt, _ = F.uhren_des_krans(7, 1 / 30, 20 / 3)
    assert np.max(np.abs(2 * doppelt.erste(500) - arbeit.erste(500))) <= 2
    assert reparatur[0] != arbeit[0]


@pytest.mark.parametrize("art,mittel,cv", [("exp", 2.0, 1.0), ("fest", 2.0, 0.0), ("uni", 2.0, 1 / (2 * 3 ** 0.5)),
                                           ("erlang", 2.0, 0.5), ("logn", 2.0, 0.5)])
def test_mittel_und_variationskoeffizient(art, mittel, cv):
    w = F.dauern_minuten(art, F.strom_zustand(7, F.DAUER), 400_000)
    assert w.mean() == pytest.approx(mittel, rel=0.01)
    assert w.std() / w.mean() == pytest.approx(cv, abs=0.01)
    if art == "uni":
        assert w.min() >= 1.0 and w.max() <= 3.0


def test_unbekannte_verteilung():
    with pytest.raises(ValueError):
        F.dauern_minuten("x", 1, 3)

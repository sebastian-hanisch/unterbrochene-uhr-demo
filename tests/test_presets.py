"""Presets: vollständig, gültige Werte, Standard-Preset gleich Standardeinstellung; Permalink begrenzt und rastet ein."""

import pytest

import uuh_constants as C
import uuh_evaluation as E
import uuh_presets as P


def test_jedes_preset_hat_hilfe_und_alle_schluessel():
    assert list(C.PRESETS) == list(C.PRESET_HELP) and len(C.PRESETS) == 6
    for name, preset in C.PRESETS.items():
        assert set(preset) == set(P.PRESET_KEYS), name
        assert C.PRESET_HELP[name]


def test_preset_werte_liegen_in_den_reglern():
    for name, preset in C.PRESETS.items():
        for key, state_key in P.PRESET_KEYS.items():
            spec = P.SETTING_SPECS[state_key]
            if spec.options:
                assert preset[key] in spec.options, (name, key)
            else:
                assert spec.lo <= preset[key] <= spec.hi, (name, key)


def test_alle_presets_nutzen_den_vorab_festgelegten_seed_und_20000_auftraege():
    assert {p["seed"] for p in C.PRESETS.values()} == {C.DEFAULT_SEED} == {35}
    assert {p["auftraege"] for p in C.PRESETS.values()} == {20000}


def test_jedes_preset_unterscheidet_sich_in_genau_einem_regler_vom_standard():
    standard = C.PRESETS[next(iter(C.PRESETS))]
    for name, preset in list(C.PRESETS.items())[1:]:
        assert sum(preset[k] != standard[k] for k in standard) == 1, name


def test_standard_preset_gleich_standardeinstellung():
    assert E.settings_aus_preset(next(iter(C.PRESETS))) == E.Settings()
    assert all(P.SETTING_SPECS[P.PRESET_KEYS[k]].default == v for k, v in C.PRESETS[next(iter(C.PRESETS))].items())


def test_setting_specs_decken_jeden_preset_schluessel():
    assert set(P.PRESET_KEYS.values()) == set(P.SETTING_SPECS)


def test_reglerbereiche_wie_im_plan():
    assert C.REPARATUREN == (1.0, 2.0, 5.0, 20 / 3, 10.0, 20.0, 30.0, 60.0)
    assert (C.VERF_MIN, C.VERF_MAX, C.LAST_MIN, C.LAST_MAX) == (80, 99, 50, 95)
    assert (min(C.AUFTRAGSZAHLEN), max(C.AUFTRAGSZAHLEN), C.SEED_MIN, C.SEED_MAX) == (1000, 50000, 1, 9999)
    assert list(C.DAUER_NAMEN) == ["exp", "fest", "uni", "erlang"]                    # lognormal ist keine Auswahl


@pytest.mark.parametrize("state_key,text,erwartet", [
    ("dauer_select", "uni", "uni"), ("dauer_select", "logn", None), ("dauer_select", "EXP", None),
    ("reparatur_slider", "6.67", 20 / 3), ("reparatur_slider", "6.666666666666667", 20 / 3), ("reparatur_slider", "7", 20 / 3),
    ("reparatur_slider", "1000", 60.0), ("reparatur_slider", "-3", 1.0), ("reparatur_slider", "abc", None),
    ("reparatur_slider", "nan", None),
    ("verf_slider", "79", 80), ("verf_slider", "100", 99), ("verf_slider", "90", 90), ("verf_slider", "90.5", None),
    ("last_slider", "10", 50), ("last_slider", "99", 95),
    ("auftraege_slider", "20000", 20000), ("auftraege_slider", "80000", 50000), ("auftraege_slider", "1500", 1000),
    ("seed_input", "-5", 1), ("seed_input", "0", 1), ("seed_input", "99999999", 9999), ("seed_input", "12", 12),
    ("seed_input", "x", None),
])
def test_permalink_werte_werden_begrenzt_eingerastet_oder_verworfen(state_key, text, erwartet):
    assert P.lies_wert(P.SETTING_SPECS[state_key], text) == erwartet


def test_preset_hilfe_nennt_die_exakten_werte():
    for name, woerter in (("Kranwerte: drei Regeln, zwei Ergebnisse", ("13,78", "18,42")),
                          ("Gleichverteilt: alle drei verschieden", ("9,70", "10,93", "11,19")),
                          ("Viele kurze Ausfälle: gleiche Dauer überlastet", ("102,9 %", "alle 9 min")),
                          ("Wenige lange Ausfälle: Abstand unter 6 %", ("35,11", "36,75")),
                          ("Fast volle Last (95 %)", ("57,11", "193,80"))):
        zellen = E.exakte_zellen(E.settings_aus_preset(name))
        for wort in woerter:
            assert wort in C.PRESET_HELP[name], (name, wort)
        if name != "Viele kurze Ausfälle: gleiche Dauer überlastet":
            vorhanden = {E.zahl(z.durchlauf, 2) for z in zellen.values()}
            assert set(woerter) == vorhanden, name
        else:
            assert E.zahl(100 * zellen["gleich"].auslastung) == "102,9"

"""Permalink (Begrenzen und Einrasten), Presets und Zufalls-Seed-Button (Standardmuster aus dem Demo-Portfolio)."""

import random
from dataclasses import dataclass

import streamlit as st

import uuh_constants as C


@dataclass(frozen=True)
class SettingSpec:
    url_param: str
    caster: type
    default: object
    lo: object = None
    hi: object = None
    options: tuple = ()          # feste Auswahl: Werte außerhalb werden verworfen (Text) oder eingerastet (Zahl)


def _auswahl(url_param, optionen, default):
    optionen = tuple(optionen)
    return SettingSpec(url_param, type(default), default, optionen[0], optionen[-1], optionen)


SETTING_SPECS = {
    "dauer_select": _auswahl("dauer", C.DAUER_NAMEN, C.DEFAULT_DAUER),
    "reparatur_slider": _auswahl("reparatur", C.REPARATUREN, C.DEFAULT_REPARATUR),
    "verf_slider": SettingSpec("verf", int, C.DEFAULT_VERF, C.VERF_MIN, C.VERF_MAX),
    "last_slider": SettingSpec("last", int, C.DEFAULT_LAST, C.LAST_MIN, C.LAST_MAX),
    "auftraege_slider": _auswahl("n", C.AUFTRAGSZAHLEN, C.DEFAULT_AUFTRAEGE),
    "seed_input": SettingSpec("seed", int, C.DEFAULT_SEED, C.SEED_MIN, C.SEED_MAX),
}
PRESET_KEYS = {"dauer": "dauer_select", "reparatur": "reparatur_slider", "verfuegbarkeit": "verf_slider", "last": "last_slider",
               "auftraege": "auftraege_slider", "seed": "seed_input"}


def init_session_state_defaults():
    for state_key, spec in SETTING_SPECS.items():
        if state_key not in st.session_state:
            st.session_state[state_key] = spec.default


def bounds(state_key):
    spec = SETTING_SPECS[state_key]
    return spec.lo, spec.hi


def lies_wert(spec: SettingSpec, text: str):
    """Ein Wert aus der Adresszeile: begrenzt bzw. eingerastet, oder None, wenn er unbrauchbar ist."""
    try:
        value = spec.caster(text)
    except (ValueError, TypeError, OverflowError):
        return None
    if spec.options:
        if isinstance(spec.default, str):
            return value if value in spec.options else None
        if value != value:                      # nan
            return None
        return min(spec.options, key=lambda o: abs(o - value))
    return min(spec.hi, max(spec.lo, value))


def load_permalink_settings():
    """Einmal je Sitzung: Werte aus der Adresszeile übernehmen, auf die erlaubten Werte begrenzt."""
    if "permalink_loaded" in st.session_state:
        return
    qp = st.query_params
    for state_key, spec in SETTING_SPECS.items():
        if spec.url_param in qp:
            value = lies_wert(spec, qp[spec.url_param])
            if value is not None:
                st.session_state[state_key] = value
    st.session_state["permalink_loaded"] = True


def sync_query_params(values):
    """`values`: {state_key: aktueller Wert}; die Adresszeile spiegelt die Konfiguration."""
    try:
        for state_key, value in values.items():
            st.query_params[SETTING_SPECS[state_key].url_param] = str(value)
    except Exception:
        pass


def apply_preset(name):
    for key, state_key in PRESET_KEYS.items():
        if key in C.PRESETS[name]:
            st.session_state[state_key] = C.PRESETS[name][key]


def aktives_preset():
    """Name des Presets, dessen Werte GENAU den aktuellen Einstellungen entsprechen, sonst None.

    Zustandslos: verglichen wird jeder Regler aus SETTING_SPECS (ein Preset ohne Eintrag für einen Regler meint dessen
    Standardwert) mit dem Session State. Ein später ergänzter Regler braucht nur seinen Eintrag in SETTING_SPECS,
    dann hebt auch seine Änderung die Markierung auf (tests/test_layout.py prüft das für jeden Regler)."""
    preset_key_of = {state_key: key for key, state_key in PRESET_KEYS.items()}
    for name, preset in C.PRESETS.items():
        if all(
            st.session_state.get(state_key, spec.default) == preset.get(preset_key_of.get(state_key), spec.default)
            for state_key, spec in SETTING_SPECS.items()
        ):
            return name
    return None


def sidebar_presets():
    """Schnellstart oben in der Seitenleiste; das aktive Preset ist hervorgehoben (`type="primary"`)."""
    st.header("🎯 Schnellstart")
    st.caption("Ein Beispielszenario laden:")
    aktiv = aktives_preset()
    for name in C.PRESETS:
        st.button(
            name, width="stretch", on_click=apply_preset, args=(name,), help=C.PRESET_HELP.get(name, ""), key=f"preset_{name}",
            type="primary" if aktiv == name else "secondary",
        )


def randomize_seed():
    st.session_state["seed_input"] = random.randint(C.SEED_MIN, C.SEED_MAX)

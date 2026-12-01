"""Die beiden Modellregeln des Ausfalls, je als eine Funktion: was mit dem angefangenen Auftrag geschieht und wann die Ausfalluhr läuft."""

FORTSETZEN, NEU, GLEICH = "fortsetzen", "neu", "gleich"
REGELN = (FORTSETZEN, NEU, GLEICH)

ARBEITSZEIT, KALENDER = "arbeit", "kalender"
UHRARTEN = (ARBEITSZEIT, KALENDER)

FREI, ARBEITET, REPARIERT = "frei", "arbeitet", "repariert"


def restarbeit_nach_ausfall(regel: str, dauer: int, rest: int, neu_ziehen):
    """DIE Regel. Ein Versuch der Länge `dauer` wird bei Restarbeit `rest` unterbrochen. Rückgabe (dauer, rest, verloren):

    * fortsetzen (preemptive resume): Dauer und Restarbeit bleiben, nichts geht verloren.
    * neu (preemptive repeat different): Die geleistete Arbeit geht verloren, die Dauer wird mit `neu_ziehen()` neu gezogen.
    * gleich (preemptive repeat identical): Die geleistete Arbeit geht verloren, dieselbe Dauer beginnt von vorn.
    """
    if regel == FORTSETZEN:
        return dauer, rest, 0
    if regel == NEU:
        neu = neu_ziehen()
        return neu, neu, dauer - rest
    if regel == GLEICH:
        return dauer, dauer, dauer - rest
    raise ValueError(f"unbekannte Regel: {regel}")


def uhr_laeuft(art: str, kranzustand: str) -> bool:
    """Läuft die Ausfalluhr? Nach Arbeitszeit nur, während der Kran arbeitet; nach Kalenderzeit auch im Leerlauf. Nie während der Reparatur."""
    if art not in UHRARTEN:
        raise ValueError(f"unbekannte Ausfalluhr: {art}")
    if kranzustand == ARBEITET:
        return True
    if kranzustand == FREI:
        return art == KALENDER
    if kranzustand == REPARIERT:
        return False
    raise ValueError(f"unbekannter Kranzustand: {kranzustand}")

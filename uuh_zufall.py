"""Zufall: SplitMix64 blockweise mit numpy, je Zweck ein eigener Strom; Dauern, Ankünfte und die Uhren des Krans in Ticks.

`uuh_rng.py` ist die unveränderte skalare Vorlage (`exact_log` und `exact_cos` mit `decimal`). Sie ist für zehntausende Aufträge je
Lauf zu langsam, deshalb stehen hier dieselben Zahlen vektorisiert: SplitMix64 mit `numpy.uint64` (bitgleich) sowie Logarithmus,
Exponentialfunktion und Kosinus nach den Verfahren der Bibliothek fdlibm. Sie benutzen nur Grundrechenarten, `frexp` und `ldexp`;
diese sind nach IEEE 754 auf jeder Plattform gleich gerundet. `numpy.log`, `numpy.exp` und `math.cos` werden hier nicht benutzt.
Abweichung von der Vorlage: siehe tests/test_zufall.py (höchstens 1 ulp je Funktionswert).

Zeit: ganze Ticks von 1 ms. Jede gezogene Dauer wird aufgerundet und ist mindestens 1 Tick lang.

Bindung der Zahlen: Ankunftsabstand und erste Dauer gehören zum Auftrag (die i-te Zahl bzw. die i-te Gruppe von Zahlen des Stroms),
eine neu gezogene Dauer gehört zum Paar (Auftrag, Versuch), die Arbeitszeit bis zum n-ten Ausfall und die n-te Reparaturdauer
gehören zum Kran. Alle drei Unterbrechungsregeln sehen deshalb dieselben Aufträge.
"""

import numpy as np

from uuh_rng import SplitMix64

TICKS_JE_MINUTE = 60_000
MITTLERE_DAUER_MIN = 2.0
NEU_BLOCK = 256                  # neu gezogene Dauern werden in Blöcken von so vielen Aufträgen berechnet

# Zwecke: je Zweck ein eigener Strom. Eine neue Verwendung bekommt eine neue Nummer, nie einen schon benutzten Strom.
ANKUNFT, DAUER, NEUDAUER, ARBEITSZEIT, REPARATUR, SCHICHT_ANKUNFT, SCHICHT_DAUER = 1, 2, 3, 4, 5, 6, 7

# Lognormal mit Variationskoeffizient 0,5: Varianz des Logarithmus ln(1 + 0,5^2).
LOG_VAR = 0.22314355131420976          # = exact_log(1.25)
LOG_MITTEL = -0.5 * LOG_VAR
LOG_STREUUNG = float(np.sqrt(LOG_VAR))

# So viele Zahlen eines Stroms braucht eine Dauer je Verteilung.
ZAHLEN_JE_DAUER = {"exp": 1, "fest": 0, "uni": 1, "erlang": 4, "logn": 2}

_GAMMA = np.uint64(0x9E3779B97F4A7C15)
_M1 = np.uint64(0xBF58476D1CE4E5B9)
_M2 = np.uint64(0x94D049BB133111EB)


def strom_zustand(seed: int, zweck: int) -> int:
    """Startzustand des Stroms (Zufalls-Seed, Zweck): einmal durchmischt, damit sich benachbarte Seeds nicht überlappen."""
    return SplitMix64(int(seed) * 256 + zweck).next_u64()


def versuch_zustand(seed: int, versuch: int) -> int:
    """Startzustand des Stroms der neu gezogenen Dauern für den Versuch Nummer `versuch` (ab 2); die i-te Dauer gehört zum Auftrag i."""
    return SplitMix64(strom_zustand(seed, NEUDAUER) + int(versuch)).next_u64()


def gleichverteilt(zustand: int, n: int, ab: int = 0) -> np.ndarray:
    """n Zahlen in [0, 1) des Stroms mit diesem Startzustand ab der Stelle `ab`: bitgleich zu den Aufrufen ab + 1 bis ab + n von
    `SplitMix64(zustand).random()`. Jede Stelle lässt sich direkt berechnen."""
    with np.errstate(over="ignore"):
        z = np.uint64(zustand) + _GAMMA * np.arange(ab + 1, ab + n + 1, dtype=np.uint64)
        z = (z ^ (z >> np.uint64(30))) * _M1
        z = (z ^ (z >> np.uint64(27))) * _M2
        z = z ^ (z >> np.uint64(31))
    return (z >> np.uint64(11)).astype(np.float64) / float(1 << 53)


# ---------------------------------------------------------------------- Funktionen aus Grundrechenarten (Verfahren nach fdlibm)

_LN2_HI = 6.93147180369123816490e-01
_LN2_LO = 1.90821492927058770002e-10
_LG = (6.666666666666735130e-01, 3.999999999940941908e-01, 2.857142874366239149e-01, 2.222219843214978396e-01,
       1.818357216161805012e-01, 1.531383769920937332e-01, 1.479819860511658591e-01)
_WURZEL_HALB = 0.7071067811865476


def vln(x: np.ndarray) -> np.ndarray:
    """Natürlicher Logarithmus für x > 0."""
    m, e = np.frexp(np.asarray(x, dtype=np.float64))
    klein = m < _WURZEL_HALB
    m = np.where(klein, 2.0 * m, m)
    k = (e - klein).astype(np.float64)
    f = m - 1.0
    s = f / (2.0 + f)
    z = s * s
    w = z * z
    t1 = w * (_LG[1] + w * (_LG[3] + w * _LG[5]))
    t2 = z * (_LG[0] + w * (_LG[2] + w * (_LG[4] + w * _LG[6])))
    r = t2 + t1
    hfsq = 0.5 * f * f
    return k * _LN2_HI - ((hfsq - (s * (hfsq + r) + k * _LN2_LO)) - f)


_INV_LN2 = 1.44269504088896338700e+00
_P = (1.66666666666666019037e-01, -2.77777777770154933936e-03, 6.61375632143793436117e-05, -1.65339022054652515390e-06,
      4.13813679705723846039e-08)


def vexp(x: np.ndarray) -> np.ndarray:
    """Exponentialfunktion für |x| < 700."""
    x = np.asarray(x, dtype=np.float64)
    k = np.floor(_INV_LN2 * x + 0.5)
    hi = x - k * _LN2_HI
    lo = k * _LN2_LO
    r = hi - lo
    t = r * r
    c = r - t * (_P[0] + t * (_P[1] + t * (_P[2] + t * (_P[3] + t * _P[4]))))
    y = 1.0 - ((lo - (r * c) / (2.0 - c)) - hi)
    return np.ldexp(y, k.astype(np.int32))


_PIO2_1 = 1.57079632673412561417e+00
_PIO2_2 = 6.07710050630396597660e-11
_PIO2_2T = 2.02226624879595063154e-21
_INV_PIO2 = 6.36619772367581382433e-01
_C = (4.16666666666666019037e-02, -1.38888888888741095749e-03, 2.48015872894767294178e-05, -2.75573143513906633035e-07,
      2.08757232129817482790e-09, -1.13596475577881948265e-11)
_S = (-1.66666666666666324348e-01, 8.33333333332248946124e-03, -1.98412698298579493134e-04, 2.75573137070700676789e-06,
      -2.50507602534068634195e-08, 1.58969099521155010221e-10)


def vcos(x: np.ndarray) -> np.ndarray:
    """Kosinus für 0 <= x < 7 (Argument in Viertelkreise zerlegt, dann Polynome auf [-pi/4, pi/4])."""
    x = np.asarray(x, dtype=np.float64)
    n = np.floor(x * _INV_PIO2 + 0.5)
    t = x - n * _PIO2_1
    w = n * _PIO2_2
    r = t - w
    w = n * _PIO2_2T - ((t - r) - w)
    y0 = r - w
    y1 = (r - y0) - w

    z = y0 * y0
    # Kosinus-Kern
    rc = z * (_C[0] + z * (_C[1] + z * (_C[2] + z * (_C[3] + z * (_C[4] + z * _C[5])))))
    hz = 0.5 * z
    eins = 1.0 - hz
    kos = eins + (((1.0 - eins) - hz) + (z * rc - y0 * y1))
    # Sinus-Kern
    v = z * y0
    rs = _S[1] + z * (_S[2] + z * (_S[3] + z * (_S[4] + z * _S[5])))
    sin = y0 - ((z * (0.5 * y1 - v * rs) - y1) - v * _S[0])

    q = n.astype(np.int64) % 4
    return np.where(q == 0, kos, np.where(q == 1, -sin, np.where(q == 2, -kos, sin)))


# ---------------------------------------------------------------------- Verteilungen


def standard_exponential(u: np.ndarray) -> np.ndarray:
    """Exponentialverteilt mit Mittel 1 (Inversionsverfahren)."""
    return -vln(1.0 - u)


def standard_lognormal(u1: np.ndarray, u2: np.ndarray) -> np.ndarray:
    """Lognormalverteilt mit Mittel 1 und Variationskoeffizient 0,5 (Box-Muller, dann Exponentialfunktion)."""
    normal = np.sqrt(-2.0 * vln(np.maximum(u1, 1e-12))) * vcos(2.0 * np.pi * u2)
    return vexp(LOG_MITTEL + LOG_STREUUNG * normal)


def dauern_minuten(art: str, zustand: int, n: int, ab: int = 0) -> np.ndarray:
    """Die Dauern Nummer ab bis ab + n - 1 in Minuten (Mittel 2 min) eines Stroms in der Verteilung `art`; Dauer i hängt weder von n
    noch von ab ab."""
    if art == "fest":
        return np.full(n, MITTLERE_DAUER_MIN)
    k = ZAHLEN_JE_DAUER.get(art)
    if k is None:
        raise ValueError(f"unbekannte Verteilung: {art}")
    u = gleichverteilt(zustand, k * n, k * ab)
    if art == "exp":
        return MITTLERE_DAUER_MIN * standard_exponential(u)
    if art == "uni":
        return 1.0 + 2.0 * u                                   # gleichverteilt von 1 bis 3 min
    if art == "erlang":                                        # Summe aus vier exponentiellen Teilen zu je 0,5 min
        teile = standard_exponential(u).reshape(n, 4)
        summe = teile[:, 0] + teile[:, 1] + teile[:, 2] + teile[:, 3]
        return MITTLERE_DAUER_MIN / 4.0 * summe
    return MITTLERE_DAUER_MIN * standard_lognormal(u[0::2], u[1::2])


def ticks_aufgerundet(minuten) -> np.ndarray:
    """Minuten auf ganze Ticks (1 ms), aufgerundet, mindestens 1 Tick."""
    return np.maximum(np.ceil(np.asarray(minuten, dtype=np.float64) * TICKS_JE_MINUTE).astype(np.int64), 1)


# ---------------------------------------------------------------------- Aufträge und Uhren des Krans


class Auftraege:
    """Ein Satz Aufträge in Ankunftsreihenfolge: Ankunft und erste Dauer in Ticks; neu gezogene Dauern auf Abruf."""

    def __init__(self, art: str, ankunftsrate_je_min: float, n: int, seed: int):
        self.art, self.n, self.seed = art, int(n), int(seed)
        abstand = standard_exponential(gleichverteilt(strom_zustand(seed, ANKUNFT), n)) / ankunftsrate_je_min
        self.ankunft = np.cumsum(ticks_aufgerundet(abstand))
        self.dauer = ticks_aufgerundet(dauern_minuten(art, strom_zustand(seed, DAUER), n))
        self._neu = {}

    def neue_dauer(self, auftrag: int, versuch: int) -> int:
        """Neu gezogene Dauer des Auftrags für seinen Versuch Nummer `versuch` (2, 3, ...), aus demselben Gesetz wie die erste.
        Berechnet wird blockweise auf Abruf; der Wert hängt nur an (Zufalls-Seed, Auftrag, Versuch)."""
        block = auftrag // NEU_BLOCK
        folge = self._neu.get((versuch, block))
        if folge is None:
            zustand = versuch_zustand(self.seed, versuch)
            folge = ticks_aufgerundet(dauern_minuten(self.art, zustand, NEU_BLOCK, block * NEU_BLOCK)).tolist()
            self._neu[(versuch, block)] = folge
        return folge[auftrag - block * NEU_BLOCK]


class Uhrfolge:
    """Eine Folge exponentieller Zeiten des Krans in Ticks (Arbeitszeit bis zum Ausfall oder Reparaturdauer), wächst bei Bedarf."""

    def __init__(self, seed: int, zweck: int, mittel_min: float, block: int = 1024):
        self.zustand, self.mittel = strom_zustand(seed, zweck), float(mittel_min)
        self.feld = np.empty(0, dtype=np.int64)
        self.liste = []
        self._wachse(block)

    def _wachse(self, mindestens: int):
        n = max(mindestens, 2 * len(self.liste))
        self.feld = ticks_aufgerundet(self.mittel * standard_exponential(gleichverteilt(self.zustand, n)))
        self.liste = self.feld.tolist()

    def __getitem__(self, k: int) -> int:
        if k >= len(self.liste):
            self._wachse(k + 1)
        return self.liste[k]

    def erste(self, n: int) -> np.ndarray:
        """Die ersten n Zeiten als Feld."""
        if n > len(self.liste):
            self._wachse(n)
        return self.feld[:n]


def uhren_des_krans(seed: int, ausfallrate_je_min: float, reparatur_min: float):
    """(Arbeitszeit bis zum n-ten Ausfall, n-te Reparaturdauer) als zwei Folgen, n ab 0."""
    return (Uhrfolge(seed, ARBEITSZEIT, 1.0 / ausfallrate_je_min), Uhrfolge(seed, REPARATUR, reparatur_min))

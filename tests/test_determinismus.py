"""Gleicher Zufalls-Seed, gleiches Ergebnis, auch in zwei getrennten Prozessen mit verschiedener Hash-Randomisierung."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROGRAMM = (
    "import hashlib, sys; sys.path.insert(0, sys.argv[1]); import uuh_evaluation as E; "
    "a = E.analyse(E.Settings('erlang', 2.0, 85, 70, 3000, 7)); "
    "print(repr({r: (a.lauf[r]['durchlauf'], a.lauf[r]['ausfaelle']) for r in ('fortsetzen', 'neu', 'gleich')}), "
    "hashlib.sha256(b''.join(a.ergebnisse[r].ende.tobytes() for r in ('fortsetzen', 'neu', 'gleich'))).hexdigest())"
)


def test_zwei_prozesse_liefern_dasselbe():
    ausgaben = []
    for hashseed in ("1", "2"):
        umgebung = dict(os.environ, PYTHONHASHSEED=hashseed)
        lauf = subprocess.run([sys.executable, "-c", PROGRAMM, str(ROOT)], capture_output=True, text=True, check=True,
                              env=umgebung, stdin=subprocess.DEVNULL)
        ausgaben.append(lauf.stdout)
    assert ausgaben[0] == ausgaben[1] and ausgaben[0].strip()

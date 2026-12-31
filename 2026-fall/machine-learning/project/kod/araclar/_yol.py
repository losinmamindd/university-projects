"""Betiklerin supheli paketini bulması için kod/ klasörünü yola ekler."""
import sys
from pathlib import Path

KOD = Path(__file__).resolve().parent.parent
PROJE = KOD.parent
if str(KOD) not in sys.path:
    sys.path.insert(0, str(KOD))

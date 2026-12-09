"""Gemeinsame Bausteine der Hintergrundaufgaben: Logger, Marker „einmal je Schlüssel“ (verhindert Mehrfachläufe nach Neustart)."""
import logging
import threading

from .db import tx

log = logging.getLogger("jobs")
_lauf_lokal = threading.local()


def _marker(schluessel: str) -> bool:
    """True genau einmal je Schlüssel (verhindert Mehrfachläufe nach Neustart).
    Stürzt der Job danach ab, gibt _lauf den Schlüssel wieder frei, damit er in der nächsten Minute erneut versucht wird."""
    with tx("system") as cur:
        cur.execute("INSERT INTO job_marker (schluessel) VALUES (%s) ON CONFLICT DO NOTHING", (schluessel,))
        neu = cur.rowcount == 1
    if neu and getattr(_lauf_lokal, "marker", None) is not None:
        _lauf_lokal.marker.append(schluessel)
    return neu

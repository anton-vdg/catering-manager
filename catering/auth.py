"""Zugangsschutz für die gesamte Anwendung."""

import hmac

from flask import Response, request

from .config import APP_PASS, APP_USER


def sicher_vergleichen(eingabe, erwartet):
    """Vergleicht Zugangsdaten auch mit Umlauten zuverlässig."""
    return hmac.compare_digest(
        (eingabe or "").encode("utf-8"),
        erwartet.encode("utf-8"),
    )


def zugangsschutz():
    """Fordert eine Anmeldung an, sofern ein Passwort konfiguriert ist."""
    if not APP_PASS:
        return None

    auth = request.authorization

    if (
        not auth
        or not sicher_vergleichen(auth.username, APP_USER)
        or not sicher_vergleichen(auth.password, APP_PASS)
    ):
        return Response(
            "Anmeldung nötig.",
            401,
            {"WWW-Authenticate": 'Basic realm="Catering Manager"'},
        )

    return None
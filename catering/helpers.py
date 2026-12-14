"""Gemeinsame Hilfsfunktionen für Preise und Datumsbereiche."""

import calendar
import re
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import quote_plus


WEEKDAYS = [
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
    "Sonntag",
]

MONTHS = [
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
]


def euro(cents):
    """Formatiert einen Betrag in Cent als deutschen Eurobetrag."""
    return f"{cents / 100:.2f}".replace(".", ",") + " €"


def format_uhrzeit(start, ende=""):
    """Formatiert eine Uhrzeit oder einen Zeitraum, z. B. '17:00–17:30 Uhr'."""
    if ende:
        return f"{start}–{ende} Uhr"
    return f"{start} Uhr"


def maps_url(adresse):
    """Erzeugt einen Google-Maps-Link für eine Adresse."""
    text = (adresse or "").strip()
    if not text:
        return ""
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(text)}"


def tel_href(telefon):
    """Erzeugt eine saubere tel:-URL aus einer Telefonnummer."""
    bereinigt = re.sub(r"[^0-9+]", "", (telefon or "").strip())
    return f"tel:{bereinigt}" if bereinigt else ""


def parse_preis(text):
    """Wandelt beispielsweise '4,50' oder '4.50' in Cent um."""
    fehler = "Bitte einen gültigen Preis eingeben, z. B. 4,50."

    try:
        wert = Decimal(text.strip().replace(",", "."))

        if not wert.is_finite():
            raise ValueError(fehler)

        cents = int(
            (wert * 100).to_integral_value(ROUND_HALF_UP)
        )

    except ArithmeticError:
        raise ValueError(fehler)

    if cents < 0:
        raise ValueError("Der Preis darf nicht negativ sein.")

    return cents


def week_range(datum):
    """Liefert Montag und Sonntag der Woche eines Datums."""
    montag = datum - timedelta(days=datum.weekday())
    sonntag = montag + timedelta(days=6)
    return montag, sonntag


def resolve_ansicht(modus, datum_text, ganze_woche=False):
    """Bestimmt Zeitraum, Navigation und Beschriftung einer Auswertung."""
    if modus not in ("tag", "woche", "monat", "jahr"):
        modus = "woche"

    heute = date.today()
    ist_laufende_woche = False

    try:
        datum = date.fromisoformat(datum_text)
    except (ValueError, TypeError):
        datum = heute

    if modus == "tag":
        start = ende = datum
        vorherige = datum - timedelta(days=1)
        naechste = datum + timedelta(days=1)

        zeitraum = (
            f"{WEEKDAYS[datum.weekday()]}, "
            f"{datum.strftime('%d.%m.%Y')}"
        )
        dateiname = f"Tagesansicht_{datum.isoformat()}.pdf"

    elif modus == "woche":
        montag, sonntag = week_range(datum)
        ist_laufende_woche = montag <= heute <= sonntag and heute > montag

        # In der laufenden Woche standardmäßig ab heute, optional ganze Woche.
        start = (
            heute
            if ist_laufende_woche and not ganze_woche
            else montag
        )
        ende = sonntag

        vorherige = montag - timedelta(days=7)
        naechste = montag + timedelta(days=7)
        kalenderwoche = montag.isocalendar()[1]

        zeitraum = (
            f"KW {kalenderwoche} · "
            f"{start.strftime('%d.%m.%Y')} – "
            f"{ende.strftime('%d.%m.%Y')}"
        )
        dateiname = f"Wochenansicht_KW{kalenderwoche}.pdf"

    elif modus == "monat":
        letzter_tag = calendar.monthrange(
            datum.year,
            datum.month,
        )[1]

        start = date(datum.year, datum.month, 1)
        ende = date(datum.year, datum.month, letzter_tag)

        vorherige = start - timedelta(days=1)
        naechste = ende + timedelta(days=1)

        zeitraum = f"{MONTHS[datum.month - 1]} {datum.year}"
        dateiname = (
            f"Monatsansicht_{datum.year}-{datum.month:02d}.pdf"
        )

    else:
        start = date(datum.year, 1, 1)
        ende = date(datum.year, 12, 31)

        vorherige = date(datum.year - 1, 1, 1)
        naechste = date(datum.year + 1, 1, 1)

        zeitraum = str(datum.year)
        dateiname = f"Jahresansicht_{datum.year}.pdf"

    return {
        "modus": modus,
        "datum": datum,
        "start": start,
        "ende": ende,
        "vorherige": vorherige,
        "naechste": naechste,
        "zeitraum": zeitraum,
        "dateiname": dateiname,
        "ist_laufende_woche": ist_laufende_woche,
        "ganze_woche": bool(ganze_woche),
    }
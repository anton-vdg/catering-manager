"""Produktbezogene Auswertungen und deren PDF-Export."""

import re
from contextlib import closing
from datetime import date

from flask import (
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from ..database import connect_db
from ..helpers import WEEKDAYS, resolve_ansicht
from ..pdfs import create_report_pdf


def get_week_summary(start, ende):
    """Summiert Positionen und zählt Bestellungen eines Zeitraums."""
    with closing(connect_db()) as connection:
        rows = connection.execute(
            """
            SELECT p.id, p.name, p.unit,
                   COALESCE(c.name, 'Ohne Kategorie') AS category_name,
                   COALESCE(c.sort_order, 9999) AS category_sort,
                   SUM(oi.quantity) AS total_quantity,
                   SUM(
                       oi.quantity * oi.unit_price_cents
                   ) AS total_cents
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            JOIN products p ON p.id = oi.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE o.order_date BETWEEN ? AND ?
            GROUP BY p.id
            ORDER BY COALESCE(c.sort_order, 9999), p.name
            """,
            (start, ende),
        ).fetchall()

        bestellungen = connection.execute(
            """
            SELECT COUNT(*) FROM orders
            WHERE order_date BETWEEN ? AND ?
            """,
            (start, ende),
        ).fetchone()[0]

    return rows, bestellungen


def get_week_positions(start, ende):
    """Liest Einzelpositionen mit Kunde, Datum, Uhrzeit und Kategorie."""
    with closing(connect_db()) as connection:
        return connection.execute(
            """
            SELECT p.id AS product_id,
                   p.name AS product_name,
                   p.unit,
                   COALESCE(c.name, 'Ohne Kategorie') AS category_name,
                   COALESCE(c.sort_order, 9999) AS category_sort,
                   o.customer_name,
                   o.order_date,
                   o.order_time,
                   oi.quantity,
                   oi.bundle_id
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            JOIN products p ON p.id = oi.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE o.order_date BETWEEN ? AND ?
            ORDER BY COALESCE(c.sort_order, 9999),
                     c.id, p.id, o.order_date, o.order_time
            """,
            (start, ende),
        ).fetchall()


def get_week_categories(start, ende):
    """Gruppiert Positionen nach Kategorie und Produkt."""
    kategorien = []

    for row in get_week_positions(start, ende):
        if (
            not kategorien
            or kategorien[-1]["name"] != row["category_name"]
        ):
            kategorien.append({
                "name": row["category_name"],
                "mit_kg": row["category_name"] == "Spanferkel",
                "produkte": [],
            })

        kategorie = kategorien[-1]

        if (
            not kategorie["produkte"]
            or kategorie["produkte"][-1]["id"] != row["product_id"]
        ):
            treffer = re.search(
                r"(\d+(?:,\d+)?)\s*kg",
                row["product_name"],
            )

            kategorie["produkte"].append({
                "id": row["product_id"],
                "name": row["product_name"],
                "unit": row["unit"],
                "kg": (
                    f"{treffer.group(1)} kg"
                    if treffer
                    else "–"
                ),
                "total": 0,
                "positionen": [],
            })

        produkt = kategorie["produkte"][-1]
        tag = date.fromisoformat(row["order_date"])

        produkt["total"] += row["quantity"]
        produkt["positionen"].append({
            "kunde": row["customer_name"],
            "tag": (
                f"{WEEKDAYS[tag.weekday()][:2]}, "
                f"{tag.strftime('%d.%m.')}"
            ),
            "uhrzeit": row["order_time"],
            "anzahl": row["quantity"],
            "im_buefett": row["bundle_id"] is not None,
        })

    return kategorien


def ansicht():
    """Zeigt die gewählte Tages-, Wochen-, Monats- oder Jahresansicht."""
    zeitraum = resolve_ansicht(
        request.args.get("modus"),
        request.args.get(
            "date",
            date.today().isoformat(),
        ),
    )

    start = zeitraum["start"].isoformat()
    ende = zeitraum["ende"].isoformat()

    rows, bestellungen = get_week_summary(start, ende)
    gesamt_cents = sum(
        row["total_cents"]
        for row in rows
    )

    return render_template(
        "ansicht.html",
        modus=zeitraum["modus"],
        selected_date=zeitraum["datum"].isoformat(),
        zeitraum=zeitraum["zeitraum"],
        kategorien=get_week_categories(start, ende),
        bestellungen=bestellungen,
        gesamt_cents=gesamt_cents,
        vorherige=zeitraum["vorherige"].isoformat(),
        naechste=zeitraum["naechste"].isoformat(),
    )


def ansicht_pdf():
    """Liefert ein A4-PDF der Tages- oder Wochenansicht."""
    zeitraum = resolve_ansicht(
        request.args.get("modus"),
        request.args.get(
            "date",
            date.today().isoformat(),
        ),
    )

    if zeitraum["modus"] in ("monat", "jahr"):
        return redirect(
            url_for(
                "ansicht",
                modus=zeitraum["modus"],
                date=zeitraum["datum"].isoformat(),
            )
        )

    kategorien = get_week_categories(
        zeitraum["start"].isoformat(),
        zeitraum["ende"].isoformat(),
    )

    art = (
        "Tagesansicht"
        if zeitraum["modus"] == "tag"
        else "Wochenansicht"
    )

    buffer = create_report_pdf(
        kategorien,
        zeitraum["zeitraum"],
        art,
    )

    return send_file(
        buffer,
        mimetype="application/pdf",
        download_name=zeitraum["dateiname"],
    )


def register_routes(app):
    app.add_url_rule(
        "/ansicht",
        view_func=ansicht,
    )
    app.add_url_rule(
        "/ansicht/pdf",
        view_func=ansicht_pdf,
    )
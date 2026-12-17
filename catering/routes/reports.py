"""Produktbezogene Auswertungen und deren PDF-Export."""

import re
from contextlib import closing
from datetime import date

from flask import (
    redirect,
    request,
    send_file,
    url_for,
)

from ..database import connect_db
from ..helpers import WEEKDAYS, format_uhrzeit, resolve_ansicht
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


def _ist_spanferkel_zerlegen(row):
    """Erkennt die Zusatzleistung 'Spanferkel zerlegen' als Option statt Produkt."""
    return (
        row["category_name"] == "Spanferkel"
        and "zerlegen" in row["product_name"].lower()
    )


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
                   o.id AS order_id,
                   o.customer_name,
                   o.order_date,
                   o.order_time,
                   o.order_time_end,
                   o.fulfillment_type,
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
    rows = get_week_positions(start, ende)
    zerlegen_order_ids = {
        row["order_id"]
        for row in rows
        if _ist_spanferkel_zerlegen(row)
    }

    kategorien = []

    for row in rows:
        if _ist_spanferkel_zerlegen(row):
            continue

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
            "order_date": row["order_date"],
            "order_time": row["order_time"],
            "tag": (
                f"{WEEKDAYS[tag.weekday()][:2]}, "
                f"{tag.strftime('%d.%m.')}"
            ),
            "uhrzeit": format_uhrzeit(
                row["order_time"],
                row["order_time_end"],
            ),
            "uebergabe": (
                "Abholung"
                if row["fulfillment_type"] == "abholung"
                else "Lieferung"
            ),
            "zerlegen": row["order_id"] in zerlegen_order_ids,
            "anzahl": row["quantity"],
            "im_buefett": row["bundle_id"] is not None,
        })

    return kategorien


def ansicht():
    """Leitet die bisherige URL /ansicht auf die gemeinsame Seite um."""
    modus = request.args.get("modus", "woche")
    params = {"modus": modus}

    if request.args.get("date"):
        params["date"] = request.args.get("date")
    if request.args.get("ganze_woche") == "1":
        params["ganze_woche"] = "1"
    if modus == "tag":
        params["darstellung"] = "kueche"

    return redirect(url_for("day_view", **params))


def ansicht_pdf():
    """Liefert ein A4-PDF der Tages- oder Wochenansicht."""
    ganze_woche = request.args.get("ganze_woche") == "1"
    zeitraum = resolve_ansicht(
        request.args.get("modus"),
        request.args.get(
            "date",
            date.today().isoformat(),
        ),
        ganze_woche=ganze_woche,
    )

    if zeitraum["modus"] in ("monat", "jahr"):
        return redirect(
            url_for(
                "day_view",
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
    app.add_url_rule(
        "/bestellungen/pdf",
        view_func=ansicht_pdf,
    )
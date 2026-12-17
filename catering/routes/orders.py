"""Bestellungen anlegen, anzeigen, bearbeiten und löschen."""

import re
import sqlite3
from contextlib import closing
from datetime import date

from flask import (
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from ..database import connect_db
from ..helpers import WEEKDAYS, format_uhrzeit, resolve_ansicht
from ..pdfs import create_order_pdf
from .reports import get_week_categories, get_week_summary


_TIME_PATTERN = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


class _Bestellfehler(Exception):
    """Fachlicher Validierungsfehler mit verständlicher Meldung."""


def _ist_gueltige_uhrzeit(wert):
    """Prüft das Format HH:MM (00:00 bis 23:59)."""
    return bool(_TIME_PATTERN.fullmatch(wert))


def _pruefe_uhrzeit_bereich(start, ende):
    """Prüft Start- und optionale End-Uhrzeit; liefert Fehlermeldung oder None."""
    if not _ist_gueltige_uhrzeit(start):
        return "Ungültige Start-Uhrzeit (Format HH:MM)."

    if ende:
        if not _ist_gueltige_uhrzeit(ende):
            return "Ungültige End-Uhrzeit (Format HH:MM)."
        if ende <= start:
            return "Die End-Uhrzeit muss nach der Start-Uhrzeit liegen."

    return None


def _speichere_kunde(connection, name, phone, address):
    """Legt einen neuen Kunden im Kundenstamm an oder ergänzt fehlende Adresse."""
    vorhanden = connection.execute(
        """
        SELECT id, address FROM customers
        WHERE lower(name) = lower(?) AND phone = ?
        """,
        (name, phone),
    ).fetchone()

    if vorhanden is None:
        connection.execute(
            """
            INSERT OR IGNORE INTO customers (name, phone, address)
            VALUES (?, ?, ?)
            """,
            (name, phone, address),
        )
    elif address and not vorhanden["address"]:
        connection.execute(
            "UPDATE customers SET address = ? WHERE id = ?",
            (address, vorhanden["id"]),
        )


def _format_order_date(iso_date):
    """Formatiert ein ISO-Datum kurz für Bestellkarten, z. B. Mi, 09.12.2026."""
    tag = date.fromisoformat(iso_date)
    return f"{WEEKDAYS[tag.weekday()][:2]}, {tag.strftime('%d.%m.%Y')}"


def _attach_order_items(connection, order_rows):
    """Ergänzt Bestellzeilen um Positionen, Gesamtbetrag und Datumslabel."""
    orders = []

    for order_row in order_rows:
        order = dict(order_row)
        order["date_label"] = _format_order_date(order["order_date"])
        order["time_label"] = format_uhrzeit(
            order["order_time"],
            order.get("order_time_end", ""),
        )

        item_rows = connection.execute(
            """
            SELECT products.name, products.unit,
                   order_items.quantity,
                   order_items.unit_price_cents,
                   order_items.bundle_id
            FROM order_items
            JOIN products ON products.id = order_items.product_id
            WHERE order_items.order_id = ?
            ORDER BY order_items.id
            """,
            (order["id"],),
        ).fetchall()

        order["items"] = [
            dict(item)
            for item in item_rows
        ]
        order["total_cents"] = sum(
            item["quantity"] * item["unit_price_cents"]
            for item in item_rows
        )

        orders.append(order)

    return orders


def get_orders_for_day(selected_date):
    """Liest die Bestellungen eines Tages mit Positionen und Gesamtbetrag."""
    return get_orders_for_range(selected_date, selected_date)


def get_orders_for_range(start_date, end_date):
    """Liest alle Bestellungen eines Zeitraums mit Positionen und Summe."""
    with closing(connect_db()) as connection:
        order_rows = connection.execute(
            """
            SELECT * FROM orders
            WHERE order_date BETWEEN ? AND ?
            ORDER BY order_date, order_time
            """,
            (start_date, end_date),
        ).fetchall()
        return _attach_order_items(connection, order_rows)


def search_orders(search_term):
    """Sucht Bestellungen nach Kundenname, Telefon, Adresse, Notiz oder Nr."""
    muster = f"%{search_term.lower()}%"
    nr_text = search_term.lstrip("#").strip()
    order_id = int(nr_text) if nr_text.isdigit() else None

    with closing(connect_db()) as connection:
        if order_id is not None:
            order_rows = connection.execute(
                """
                SELECT * FROM orders
                WHERE id = ?
                   OR lower(customer_name) LIKE ?
                   OR lower(customer_phone) LIKE ?
                   OR lower(COALESCE(delivery_address, '')) LIKE ?
                   OR lower(COALESCE(notes, '')) LIKE ?
                ORDER BY order_date DESC, order_time DESC
                LIMIT 50
                """,
                (order_id, muster, muster, muster, muster),
            ).fetchall()
        else:
            order_rows = connection.execute(
                """
                SELECT * FROM orders
                WHERE lower(customer_name) LIKE ?
                   OR lower(customer_phone) LIKE ?
                   OR lower(COALESCE(delivery_address, '')) LIKE ?
                   OR lower(COALESCE(notes, '')) LIKE ?
                ORDER BY order_date DESC, order_time DESC
                LIMIT 50
                """,
                (muster, muster, muster, muster),
            ).fetchall()
        return _attach_order_items(connection, order_rows)


def get_order_details(order_id):
    """Liest eine Bestellung samt Positionen für das Bestell-PDF."""
    with closing(connect_db()) as connection:
        order = connection.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,),
        ).fetchone()

        if order is None:
            return None, [], 0

        items = connection.execute(
            """
            SELECT products.name AS product_name,
                   products.unit,
                   order_items.product_id,
                   order_items.bundle_id,
                   order_items.quantity,
                   order_items.unit_price_cents
            FROM order_items
            JOIN products ON products.id = order_items.product_id
            WHERE order_items.order_id = ?
            ORDER BY order_items.id
            """,
            (order_id,),
        ).fetchall()

    total_cents = sum(
        item["quantity"] * item["unit_price_cents"]
        for item in items
    )

    return order, items, total_cents


def lade_positionen(connection, order_id):
    """Liest Bestellpositionen mit Büfett-Zuordnung und Menge pro Person."""
    return connection.execute(
        """
        SELECT order_items.id,
               order_items.product_id,
               order_items.bundle_id,
               order_items.quantity,
               order_items.unit_price_cents,
               products.name,
               products.unit,
               1.0 * bi.quantity / bp.bundle_persons AS per_person
        FROM order_items
        JOIN products ON products.id = order_items.product_id
        LEFT JOIN bundle_items bi
               ON bi.bundle_id = order_items.bundle_id
              AND bi.component_id = order_items.product_id
        LEFT JOIN products bp ON bp.id = order_items.bundle_id
        WHERE order_items.order_id = ?
        ORDER BY order_items.id
        """,
        (order_id,),
    ).fetchall()


def order_api():
    """Speichert eine neue Bestellung mit allen Positionen."""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Ungültige Bestelldaten."
        }), 400

    text_fields = (
        "customer_name",
        "delivery_address",
        "customer_phone",
        "order_date",
        "order_time",
        "order_time_end",
        "fulfillment_type",
        "notes",
    )

    if any(
        not isinstance(data.get(field, ""), str)
        for field in text_fields
    ):
        return jsonify({
            "error": "Ungültige Bestelldaten."
        }), 400

    customer_name = data.get("customer_name", "").strip()
    delivery_address = data.get("delivery_address", "").strip()
    customer_phone = data.get("customer_phone", "").strip()
    order_date = data.get("order_date", "").strip()
    order_time = data.get("order_time", "").strip()
    order_time_end = data.get("order_time_end", "").strip()
    fulfillment_type = data.get("fulfillment_type", "").strip()
    notes = data.get("notes", "").strip()
    items = data.get("items", [])

    if (
        not customer_name
        or not customer_phone
        or not order_date
        or not order_time
        or not items
    ):
        return jsonify({
            "error": (
                "Bitte alle Pflichtfelder und "
                "mindestens ein Produkt angeben."
            )
        }), 400

    if not isinstance(items, list) or any(
        not isinstance(item, dict)
        for item in items
    ):
        return jsonify({
            "error": "Ungültige Produktdaten."
        }), 400

    if fulfillment_type not in {"abholung", "lieferung"}:
        return jsonify({
            "error": "Ungültige Art der Bestellung."
        }), 400

    if fulfillment_type == "lieferung" and not delivery_address:
        return jsonify({
            "error": "Bei Lieferung bitte eine Lieferadresse angeben."
        }), 400

    try:
        date.fromisoformat(order_date)
    except ValueError:
        return jsonify({
            "error": "Ungültiges Datum."
        }), 400

    zeit_fehler = _pruefe_uhrzeit_bereich(order_time, order_time_end)
    if zeit_fehler:
        return jsonify({
            "error": zeit_fehler
        }), 400

    with closing(connect_db()) as connection:
        try:
            cursor = connection.execute(
                """
                INSERT INTO orders
                    (customer_name, delivery_address, customer_phone,
                     order_date, order_time, order_time_end,
                     fulfillment_type, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    customer_name,
                    delivery_address,
                    customer_phone,
                    order_date,
                    order_time,
                    order_time_end,
                    fulfillment_type,
                    notes,
                ),
            )
            order_id = cursor.lastrowid

            normal_ids = {
                int(item["product_id"])
                for item in items
                if not item.get("bundle_id")
            }

            for item in items:
                product_id = int(item["product_id"])
                quantity = int(item["quantity"])

                if quantity < 1:
                    raise _Bestellfehler(
                        "Die Menge muss mindestens 1 sein."
                    )

                bundle_id = item.get("bundle_id")
                bundle_id = (
                    int(bundle_id)
                    if bundle_id
                    else None
                )

                if bundle_id:
                    gehoert_dazu = connection.execute(
                        """
                        SELECT 1 FROM bundle_items
                        WHERE bundle_id = ? AND component_id = ?
                        """,
                        (bundle_id, product_id),
                    ).fetchone()

                    if (
                        bundle_id not in normal_ids
                        or gehoert_dazu is None
                    ):
                        raise _Bestellfehler(
                            "Ungültiger Büfett-Bestandteil."
                        )

                    price_cents = 0
                    tax_rate = 7

                else:
                    product = connection.execute(
                        """
                        SELECT price_cents, tax_rate FROM products
                        WHERE id = ? AND active = 1
                        """,
                        (product_id,),
                    ).fetchone()

                    if product is None:
                        raise _Bestellfehler(
                            "Ein ausgewähltes Produkt "
                            "existiert nicht mehr."
                        )

                    price_cents = product["price_cents"]
                    tax_rate = product["tax_rate"]

                connection.execute(
                    """
                    INSERT INTO order_items
                        (order_id, product_id, quantity,
                         unit_price_cents, tax_rate, bundle_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        product_id,
                        quantity,
                        price_cents,
                        tax_rate,
                        bundle_id,
                    ),
                )

            _speichere_kunde(
                connection,
                customer_name,
                customer_phone,
                delivery_address,
            )

            connection.commit()

        except _Bestellfehler as fehler:
            connection.rollback()

            return jsonify({
                "error": str(fehler)
            }), 400

        except (
            KeyError,
            TypeError,
            ValueError,
            OverflowError,
            sqlite3.IntegrityError,
        ):
            connection.rollback()

            return jsonify({
                "error": "Ungültige Produktdaten."
            }), 400

    return jsonify({
        "message": "Bestellung gespeichert.",
        "order_id": order_id,
    }), 201


def day_view():
    """Zentrale Bestellungen-Seite: Tag, Woche, Monat, Jahr & Suche."""
    heute = date.today().isoformat()
    search_term = request.args.get("q", "").strip()
    modus = request.args.get("modus", "").strip()

    if modus not in ("tag", "woche", "monat", "jahr"):
        modus = "tag"

    ganze_woche = request.args.get("ganze_woche") == "1"
    darstellung = request.args.get("darstellung", "").strip()

    if darstellung not in ("bestellungen", "kueche"):
        darstellung = "kueche" if modus == "woche" else "bestellungen"

    zeitraum = resolve_ansicht(
        modus,
        request.args.get("date", heute),
        ganze_woche=ganze_woche,
    )

    orders = []
    kategorien = []
    bestellungen = 0
    gesamt_cents = 0

    if search_term:
        orders = search_orders(search_term)
    else:
        start = zeitraum["start"].isoformat()
        ende = zeitraum["ende"].isoformat()
        rows, bestellungen = get_week_summary(start, ende)
        gesamt_cents = sum(row["total_cents"] for row in rows)

        if modus in ("tag", "woche") and darstellung == "bestellungen":
            orders = get_orders_for_range(start, ende)
        else:
            kategorien = get_week_categories(start, ende)

    return render_template(
        "bestellungen.html",
        modus=modus,
        darstellung=darstellung,
        search_term=search_term,
        heute=heute,
        selected_date=zeitraum["datum"].isoformat(),
        zeitraum=zeitraum["zeitraum"],
        ist_laufende_woche=zeitraum["ist_laufende_woche"],
        ganze_woche=zeitraum["ganze_woche"],
        vorherige=zeitraum["vorherige"].isoformat(),
        naechste=zeitraum["naechste"].isoformat(),
        orders=orders,
        kategorien=kategorien,
        bestellungen=bestellungen,
        gesamt_cents=gesamt_cents,
        hinweis=request.args.get("hinweis"),
    )


def legacy_bestelluebersicht():
    """Leitet die bisherige URL /bestelluebersicht auf /bestellungen um."""
    params = dict(request.args)
    params.pop("ansicht", None)
    return redirect(url_for("day_view", **params))


def delete_order(order_id):
    """Löscht eine Bestellung einschließlich ihrer Positionen."""
    selected_date = request.form.get(
        "date",
        date.today().isoformat(),
    )
    modus = request.form.get("modus", "tag").strip()
    darstellung = request.form.get("darstellung", "").strip()
    ganze_woche = request.form.get("ganze_woche", "").strip()
    search_term = request.form.get("q", "").strip()

    with closing(connect_db()) as connection:
        connection.execute(
            "DELETE FROM orders WHERE id = ?",
            (order_id,),
        )
        connection.commit()

    if search_term:
        return redirect(url_for("day_view", q=search_term))

    params = {"modus": modus, "date": selected_date}
    if darstellung in ("bestellungen", "kueche"):
        params["darstellung"] = darstellung
    if ganze_woche == "1":
        params["ganze_woche"] = "1"

    return redirect(url_for("day_view", **params))


def order_bearbeiten(order_id):
    """Zeigt und speichert eine bestehende Bestellung."""
    with closing(connect_db()) as connection:
        order = connection.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,),
        ).fetchone()

        if order is None:
            return redirect(url_for("day_view"))

        items = lade_positionen(connection, order_id)

        def zeige_formular(werte, positionen, fehler_text=None):
            return render_template(
                "bestellung_bearbeiten.html",
                order=werte,
                items=positionen,
                fehler=fehler_text,
                hinweis=request.args.get("hinweis"),
            )

        if request.method == "GET":
            return zeige_formular(
                dict(order),
                [dict(item) for item in items],
            )

        customer_name = request.form.get(
            "customer_name",
            "",
        ).strip()
        customer_phone = request.form.get(
            "customer_phone",
            "",
        ).strip()
        delivery_address = request.form.get(
            "delivery_address",
            "",
        ).strip()
        order_date = request.form.get(
            "order_date",
            "",
        ).strip()
        order_time = request.form.get(
            "order_time",
            "",
        ).strip()
        order_time_end = request.form.get(
            "order_time_end",
            "",
        ).strip()
        fulfillment_type = request.form.get(
            "fulfillment_type",
            "",
        ).strip()
        notes = request.form.get("notes", "").strip()

        neue_werte = {
            "id": order_id,
            "customer_name": customer_name,
            "customer_phone": customer_phone,
            "delivery_address": delivery_address,
            "order_date": order_date,
            "order_time": order_time,
            "order_time_end": order_time_end,
            "fulfillment_type": fulfillment_type,
            "notes": notes,
        }

        if (
            not customer_name
            or not customer_phone
            or not order_date
            or not order_time
        ):
            return zeige_formular(
                neue_werte,
                [dict(item) for item in items],
                "Bitte Name, Telefon, Datum und Uhrzeit ausfüllen.",
            )

        if fulfillment_type not in {"abholung", "lieferung"}:
            return zeige_formular(
                neue_werte,
                [dict(item) for item in items],
                "Bitte Abholung oder Lieferung wählen.",
            )

        if fulfillment_type == "lieferung" and not delivery_address:
            return zeige_formular(
                neue_werte,
                [dict(item) for item in items],
                "Bei Lieferung bitte eine Lieferadresse angeben.",
            )

        try:
            date.fromisoformat(order_date)
        except ValueError:
            return zeige_formular(
                neue_werte,
                [dict(item) for item in items],
                "Ungültiges Datum.",
            )

        zeit_fehler = _pruefe_uhrzeit_bereich(order_time, order_time_end)
        if zeit_fehler:
            return zeige_formular(
                neue_werte,
                [dict(item) for item in items],
                zeit_fehler,
            )

        try:
            connection.execute(
                """
                UPDATE orders
                SET customer_name = ?, customer_phone = ?,
                    delivery_address = ?, order_date = ?,
                    order_time = ?, order_time_end = ?,
                    fulfillment_type = ?, notes = ?
                WHERE id = ?
                """,
                (
                    customer_name,
                    customer_phone,
                    delivery_address,
                    order_date,
                    order_time,
                    order_time_end,
                    fulfillment_type,
                    notes,
                    order_id,
                ),
            )

            # Bestehende Positionen: Menge 0 entfernt die Position.
            for item in items:
                roh = request.form.get(
                    f"menge_{item['id']}",
                    "",
                ).strip()

                if not roh:
                    continue

                try:
                    menge = int(roh)
                except ValueError:
                    continue

                if menge < 0:
                    continue

                if menge == 0:
                    connection.execute(
                        "DELETE FROM order_items WHERE id = ?",
                        (item["id"],),
                    )
                else:
                    connection.execute(
                        """
                        UPDATE order_items
                        SET quantity = ?
                        WHERE id = ?
                        """,
                        (menge, item["id"]),
                    )

            # Neue normale Positionen bzw. Büfett-Hauptpositionen.
            for feldname, wert in list(request.form.items()):
                if not feldname.startswith("neu_menge_"):
                    continue

                try:
                    produkt_id = int(
                        feldname[len("neu_menge_"):]
                    )
                    menge = int(wert)
                except ValueError:
                    continue

                if menge < 1:
                    continue

                produkt = connection.execute(
                    """
                    SELECT price_cents, tax_rate FROM products
                    WHERE id = ? AND active = 1
                    """,
                    (produkt_id,),
                ).fetchone()

                if produkt is None:
                    continue

                vorhanden = connection.execute(
                    """
                    SELECT id FROM order_items
                    WHERE order_id = ?
                      AND product_id = ?
                      AND bundle_id IS NULL
                    """,
                    (order_id, produkt_id),
                ).fetchone()

                if vorhanden:
                    connection.execute(
                        """
                        UPDATE order_items
                        SET quantity = quantity + ?
                        WHERE id = ?
                        """,
                        (menge, vorhanden["id"]),
                    )
                else:
                    connection.execute(
                        """
                        INSERT INTO order_items
                            (order_id, product_id,
                             quantity, unit_price_cents, tax_rate)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            order_id,
                            produkt_id,
                            menge,
                            produkt["price_cents"],
                            produkt["tax_rate"],
                        ),
                    )

            # Bestandteile neu hinzugefügter Büfetts.
            for feldname, wert in list(request.form.items()):
                if not feldname.startswith("neu_teil_"):
                    continue

                try:
                    _, _, buffet_text, produkt_text = (
                        feldname.split("_")
                    )
                    buffet_id = int(buffet_text)
                    produkt_id = int(produkt_text)
                    menge = int(wert)
                except ValueError:
                    continue

                if menge < 1:
                    continue

                gehoert_dazu = connection.execute(
                    """
                    SELECT 1 FROM bundle_items
                    WHERE bundle_id = ? AND component_id = ?
                    """,
                    (buffet_id, produkt_id),
                ).fetchone()

                buffet_da = connection.execute(
                    """
                    SELECT 1 FROM order_items
                    WHERE order_id = ?
                      AND product_id = ?
                      AND bundle_id IS NULL
                    """,
                    (order_id, buffet_id),
                ).fetchone()

                if gehoert_dazu is None or buffet_da is None:
                    continue

                vorhanden = connection.execute(
                    """
                    SELECT id FROM order_items
                    WHERE order_id = ?
                      AND product_id = ?
                      AND bundle_id = ?
                    """,
                    (order_id, produkt_id, buffet_id),
                ).fetchone()

                if vorhanden:
                    connection.execute(
                        """
                        UPDATE order_items
                        SET quantity = quantity + ?
                        WHERE id = ?
                        """,
                        (menge, vorhanden["id"]),
                    )
                else:
                    connection.execute(
                        """
                        INSERT INTO order_items
                            (order_id, product_id, quantity,
                             unit_price_cents, tax_rate, bundle_id)
                        VALUES (?, ?, ?, 0, 7, ?)
                        """,
                        (
                            order_id,
                            produkt_id,
                            menge,
                            buffet_id,
                        ),
                    )

            # Bestandteile entfernter Büfetts ebenfalls entfernen.
            connection.execute(
                """
                DELETE FROM order_items
                WHERE order_id = ?
                  AND bundle_id IS NOT NULL
                  AND bundle_id NOT IN (
                      SELECT product_id FROM order_items
                      WHERE order_id = ? AND bundle_id IS NULL
                  )
                """,
                (order_id, order_id),
            )

            anzahl = connection.execute(
                """
                SELECT COUNT(*) FROM order_items
                WHERE order_id = ?
                """,
                (order_id,),
            ).fetchone()[0]

            if anzahl == 0:
                raise ValueError(
                    "Eine Bestellung braucht mindestens eine Position."
                )

            connection.commit()

        except (ValueError, sqlite3.IntegrityError) as fehler:
            connection.rollback()
            items = lade_positionen(connection, order_id)

            return zeige_formular(
                neue_werte,
                [dict(item) for item in items],
                str(fehler),
            )

    return redirect(
        url_for(
            "day_view",
            date=order_date,
            hinweis=(
                f"Bestellung Nr. {order_id} wurde gespeichert."
            ),
        )
    )


def order_duplizieren(order_id):
    """Legt eine Kopie einer Bestellung an und öffnet sie zum Bearbeiten."""
    with closing(connect_db()) as connection:
        order = connection.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,),
        ).fetchone()

        if order is None:
            return redirect(url_for("day_view"))

        items = connection.execute(
            """
            SELECT oi.product_id,
                   oi.quantity,
                   oi.unit_price_cents,
                   oi.tax_rate,
                   oi.bundle_id,
                   p.price_cents AS current_price_cents,
                   p.tax_rate AS current_tax_rate,
                   p.active AS product_active
            FROM order_items oi
            LEFT JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id = ?
            ORDER BY oi.id
            """,
            (order_id,),
        ).fetchall()

        cursor = connection.execute(
            """
            INSERT INTO orders
                (customer_name, delivery_address, customer_phone,
                 order_date, order_time, order_time_end,
                 fulfillment_type, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order["customer_name"],
                order["delivery_address"],
                order["customer_phone"],
                date.today().isoformat(),
                order["order_time"],
                order["order_time_end"],
                order["fulfillment_type"],
                order["notes"],
            ),
        )
        neue_id = cursor.lastrowid

        for item in items:
            if item["bundle_id"]:
                price_cents = 0
                tax_rate = item["tax_rate"]
            elif item["product_active"]:
                price_cents = item["current_price_cents"]
                tax_rate = item["current_tax_rate"]
            else:
                price_cents = item["unit_price_cents"]
                tax_rate = item["tax_rate"]

            connection.execute(
                """
                INSERT INTO order_items
                    (order_id, product_id, quantity,
                     unit_price_cents, tax_rate, bundle_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    neue_id,
                    item["product_id"],
                    item["quantity"],
                    price_cents,
                    tax_rate,
                    item["bundle_id"],
                ),
            )

        connection.commit()

    return redirect(
        url_for(
            "order_bearbeiten",
            order_id=neue_id,
            hinweis=(
                f"Kopie von Bestellung Nr. {order_id} angelegt – "
                "bitte Datum und Positionen prüfen."
            ),
        )
    )


def order_pdf(order_id):
    """Liefert das PDF einer Bestellung an den Browser."""
    order, items, total_cents = get_order_details(order_id)

    if order is None:
        abort(404)

    buffer = create_order_pdf(
        order,
        items,
        total_cents,
    )

    return send_file(
        buffer,
        mimetype="application/pdf",
        download_name=f"Bestellung_{order_id}.pdf",
    )


def register_routes(app):
    app.add_url_rule(
        "/api/orders",
        view_func=order_api,
        methods=["POST"],
    )
    app.add_url_rule(
        "/bestellungen",
        view_func=day_view,
    )
    app.add_url_rule(
        "/bestelluebersicht",
        view_func=legacy_bestelluebersicht,
    )
    app.add_url_rule(
        "/bestellungen/<int:order_id>/loeschen",
        view_func=delete_order,
        methods=["POST"],
    )
    app.add_url_rule(
        "/bestellungen/<int:order_id>/bearbeiten",
        view_func=order_bearbeiten,
        methods=["GET", "POST"],
    )
    app.add_url_rule(
        "/bestellungen/<int:order_id>/duplizieren",
        view_func=order_duplizieren,
        methods=["POST"],
    )
    app.add_url_rule(
        "/bestellungen/<int:order_id>/pdf",
        view_func=order_pdf,
    )
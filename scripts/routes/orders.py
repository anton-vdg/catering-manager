"""Bestellungen anlegen, anzeigen, bearbeiten und löschen."""

import sqlite3
from contextlib import closing
from datetime import date, timedelta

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
from ..pdfs import create_order_pdf


def get_orders_for_day(selected_date):
    """Liest die Bestellungen eines Tages mit Positionen und Gesamtbetrag."""
    with closing(connect_db()) as connection:
        order_rows = connection.execute(
            """
            SELECT * FROM orders
            WHERE order_date = ?
            ORDER BY order_time
            """,
            (selected_date,),
        ).fetchall()

        orders = []

        for order_row in order_rows:
            order = dict(order_row)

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

    with closing(connect_db()) as connection:
        try:
            cursor = connection.execute(
                """
                INSERT INTO orders
                    (customer_name, delivery_address, customer_phone,
                     order_date, order_time, fulfillment_type, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    customer_name,
                    delivery_address,
                    customer_phone,
                    order_date,
                    order_time,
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
                    raise ValueError(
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
                        raise ValueError(
                            "Ungültiger Büfett-Bestandteil."
                        )

                    price_cents = 0

                else:
                    product = connection.execute(
                        """
                        SELECT price_cents FROM products
                        WHERE id = ? AND active = 1
                        """,
                        (product_id,),
                    ).fetchone()

                    if product is None:
                        raise ValueError(
                            "Ein ausgewähltes Produkt "
                            "existiert nicht mehr."
                        )

                    price_cents = product["price_cents"]

                connection.execute(
                    """
                    INSERT INTO order_items
                        (order_id, product_id, quantity,
                         unit_price_cents, bundle_id)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        product_id,
                        quantity,
                        price_cents,
                        bundle_id,
                    ),
                )

            connection.commit()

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
    """Zeigt alle Bestellungen eines Tages."""
    selected_date = request.args.get(
        "date",
        date.today().isoformat(),
    )

    try:
        date.fromisoformat(selected_date)
    except ValueError:
        selected_date = date.today().isoformat()

    tag = date.fromisoformat(selected_date)

    return render_template(
        "bestelluebersicht.html",
        selected_date=selected_date,
        orders=get_orders_for_day(selected_date),
        hinweis=request.args.get("hinweis"),
        vorheriger_tag=(
            tag - timedelta(days=1)
        ).isoformat(),
        naechster_tag=(
            tag + timedelta(days=1)
        ).isoformat(),
    )


def delete_order(order_id):
    """Löscht eine Bestellung einschließlich ihrer Positionen."""
    selected_date = request.form.get(
        "date",
        date.today().isoformat(),
    )

    with closing(connect_db()) as connection:
        connection.execute(
            "DELETE FROM orders WHERE id = ?",
            (order_id,),
        )
        connection.commit()

    return redirect(
        url_for(
            "day_view",
            date=selected_date,
        )
    )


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

        products = connection.execute(
            """
            SELECT id, name, price_cents, unit
            FROM products
            WHERE active = 1
            ORDER BY name
            """
        ).fetchall()

        def zeige_formular(werte, positionen, fehler_text=None):
            return render_template(
                "order_edit.html",
                order=werte,
                items=positionen,
                products=products,
                fehler=fehler_text,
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

        try:
            connection.execute(
                """
                UPDATE orders
                SET customer_name = ?, customer_phone = ?,
                    delivery_address = ?, order_date = ?,
                    order_time = ?, fulfillment_type = ?, notes = ?
                WHERE id = ?
                """,
                (
                    customer_name,
                    customer_phone,
                    delivery_address,
                    order_date,
                    order_time,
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
                    SELECT price_cents FROM products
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
                             quantity, unit_price_cents)
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            order_id,
                            produkt_id,
                            menge,
                            produkt["price_cents"],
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
                             unit_price_cents, bundle_id)
                        VALUES (?, ?, ?, 0, ?)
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
        "/bestelluebersicht",
        view_func=day_view,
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
        "/bestellungen/<int:order_id>/pdf",
        view_func=order_pdf,
    )
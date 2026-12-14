"""Kundenverwaltung und Kunden-API."""

import sqlite3
from contextlib import closing

from flask import (
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from ..database import connect_db


def search_customers(search_term):
    """Sucht Kunden anhand des Anfangs eines Namenswortes."""
    term = search_term.lower()
    with closing(connect_db()) as connection:
        return connection.execute(
            """
            SELECT id, name, address, phone, notes
            FROM customers
            WHERE lower(name) LIKE ? OR lower(name) LIKE ?
            ORDER BY name
            LIMIT 8
            """,
            (f"{term}%", f"% {term}%"),
        ).fetchall()


def get_customers(search_term=""):
    """Liest Kunden, optional mit Suche in allen relevanten Feldern."""
    with closing(connect_db()) as connection:
        if search_term:
            muster = f"%{search_term.lower()}%"

            return connection.execute(
                """
                SELECT id, name, phone, address, notes
                FROM customers
                WHERE lower(name) LIKE ?
                   OR lower(phone) LIKE ?
                   OR lower(address) LIKE ?
                   OR lower(notes) LIKE ?
                ORDER BY name
                """,
                (muster, muster, muster, muster),
            ).fetchall()

        return connection.execute(
            """
            SELECT id, name, phone, address, notes
            FROM customers
            ORDER BY name
            """
        ).fetchall()


def kunden():
    """Zeigt die Kundenliste."""
    search_term = request.args.get("q", "").strip()

    return render_template(
        "kunden.html",
        customers=get_customers(search_term),
        search_term=search_term,
        hinweis=request.args.get("hinweis"),
        fehler=request.args.get("fehler"),
    )


def kunde_hinzufuegen():
    """Legt einen Kunden an."""
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    notes = request.form.get("notes", "").strip()

    def zurueck_url(**kwargs):
        return redirect(url_for("kunden", **kwargs))

    if not name:
        return zurueck_url(
            fehler="Bitte einen Namen eingeben."
        )

    if not phone:
        return zurueck_url(
            fehler="Bitte eine Telefonnummer eingeben."
        )

    with closing(connect_db()) as connection:
        try:
            connection.execute(
                """
                INSERT INTO customers (name, phone, address, notes)
                VALUES (?, ?, ?, ?)
                """,
                (name, phone, address, notes),
            )
            connection.commit()

        except sqlite3.IntegrityError:
            connection.rollback()
            return zurueck_url(
                fehler=(
                    f"„{name}“ mit dieser Telefonnummer "
                    "gibt es schon."
                )
            )

    return zurueck_url(
        hinweis=f"„{name}“ wurde hinzugefügt."
    )


def kunde_bearbeiten(customer_id):
    """Zeigt und speichert Kundendaten."""
    with closing(connect_db()) as connection:
        customer = connection.execute(
            """
            SELECT id, name, phone, address, notes
            FROM customers
            WHERE id = ?
            """,
            (customer_id,),
        ).fetchone()

        if customer is None:
            return redirect(
                url_for(
                    "kunden",
                    fehler="Kunde nicht gefunden.",
                )
            )

        def zeige_formular(werte, fehler_text=None):
            return render_template(
                "kunde_bearbeiten.html",
                customer=werte,
                fehler=fehler_text,
            )

        if request.method == "GET":
            return zeige_formular(dict(customer))

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        notes = request.form.get("notes", "").strip()

        werte = {
            "id": customer_id,
            "name": name,
            "phone": phone,
            "address": address,
            "notes": notes,
        }

        if not name:
            return zeige_formular(
                werte,
                "Bitte einen Namen eingeben.",
            )

        if not phone:
            return zeige_formular(
                werte,
                "Bitte eine Telefonnummer eingeben.",
            )

        try:
            connection.execute(
                """
                UPDATE customers
                SET name = ?, phone = ?, address = ?, notes = ?
                WHERE id = ?
                """,
                (name, phone, address, notes, customer_id),
            )
            connection.commit()

        except sqlite3.IntegrityError:
            connection.rollback()
            return zeige_formular(
                werte,
                f"„{name}“ mit dieser Telefonnummer gibt es schon.",
            )

    return redirect(
        url_for(
            "kunden",
            hinweis=f"„{name}“ wurde gespeichert.",
        )
    )


def kunde_loeschen(customer_id):
    """Löscht einen Kunden; vorhandene Bestellungen bleiben unverändert."""
    with closing(connect_db()) as connection:
        row = connection.execute(
            "SELECT name FROM customers WHERE id = ?",
            (customer_id,),
        ).fetchone()

        if row is None:
            return redirect(
                url_for(
                    "kunden",
                    fehler="Kunde nicht gefunden.",
                )
            )

        connection.execute(
            "DELETE FROM customers WHERE id = ?",
            (customer_id,),
        )
        connection.commit()

    return redirect(
        url_for(
            "kunden",
            hinweis=f"„{row['name']}“ wurde gelöscht.",
        )
    )


def customer_api():
    """Liefert Kundenvorschläge für die Bestellformulare."""
    search_term = request.args.get("query", "").strip()

    if not search_term:
        return jsonify([])

    return jsonify([
        {
            "id": kunde["id"],
            "name": kunde["name"],
            "address": kunde["address"],
            "phone": kunde["phone"],
            "notes": kunde["notes"],
        }
        for kunde in search_customers(search_term)
    ])


def register_routes(app):
    app.add_url_rule(
        "/kunden",
        view_func=kunden,
    )
    app.add_url_rule(
        "/kunden/hinzufuegen",
        view_func=kunde_hinzufuegen,
        methods=["POST"],
    )
    app.add_url_rule(
        "/kunden/<int:customer_id>/bearbeiten",
        view_func=kunde_bearbeiten,
        methods=["GET", "POST"],
    )
    app.add_url_rule(
        "/kunden/<int:customer_id>/loeschen",
        view_func=kunde_loeschen,
        methods=["POST"],
    )
    app.add_url_rule(
        "/api/customers",
        view_func=customer_api,
    )
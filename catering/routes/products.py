"""Produktverwaltung, Büfett-Bestandteile und Produkt-API."""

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
from ..helpers import parse_preis


def get_products(category_id=None, search_term=""):
    """Liest aktive Produkte, optional nach Kategorie und Suchbegriff gefiltert."""
    sql = """
        SELECT p.id, p.name, p.price_cents, p.unit, p.tax_rate,
               COALESCE(c.name, 'Ohne Kategorie') AS category_name,
               COALESCE(c.sort_order, 9999) AS category_sort
        FROM products p
        LEFT JOIN categories c ON c.id = p.category_id
        WHERE p.active = 1
    """
    params = []

    if category_id is not None:
        sql += " AND p.category_id = ?"
        params.append(category_id)

    if search_term:
        sql += " AND lower(p.name) LIKE ?"
        params.append(f"%{search_term.lower()}%")

    sql += " ORDER BY COALESCE(c.sort_order, 9999), p.name"

    with closing(connect_db()) as connection:
        return connection.execute(sql, params).fetchall()


def search_products(search_term):
    """Sucht aktive Produkte nach einem Teil ihres Namens."""
    with closing(connect_db()) as connection:
        return connection.execute(
            """
            SELECT id, name, price_cents, unit, tax_rate, bundle_persons
            FROM products
            WHERE active = 1 AND lower(name) LIKE ?
            ORDER BY name
            """,
            (f"%{search_term.lower()}%",),
        ).fetchall()


def get_bundle_components(bundle_id, persons):
    """Liest Bestandteile und deren Menge pro Person."""
    with closing(connect_db()) as connection:
        rows = connection.execute(
            """
            SELECT p.id, p.name, p.unit, bi.quantity
            FROM bundle_items bi
            JOIN products p ON p.id = bi.component_id
            WHERE bi.bundle_id = ? AND p.active = 1
            ORDER BY p.name
            """,
            (bundle_id,),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "name": row["name"],
            "unit": row["unit"],
            "per_person": row["quantity"] / persons,
            "quantity": row["quantity"],
        }
        for row in rows
    ]


def products():
    """Zeigt die Produktliste."""
    kategorie = request.args.get("kategorie", "").strip()
    search_term = request.args.get("q", "").strip()
    selected_category = (
        int(kategorie)
        if kategorie.isdigit()
        else None
    )

    rows = get_products(selected_category, search_term)
    gruppen = []

    for row in rows:
        if (
            not gruppen
            or gruppen[-1]["name"] != row["category_name"]
        ):
            gruppen.append({
                "name": row["category_name"],
                "produkte": [],
            })

        gruppen[-1]["produkte"].append(dict(row))

    with closing(connect_db()) as connection:
        categories = connection.execute(
            "SELECT id, name, sort_order FROM categories ORDER BY sort_order, name"
        ).fetchall()

    return render_template(
        "produkte.html",
        gruppen=gruppen,
        categories=categories,
        selected_category=selected_category,
        search_term=search_term,
        kategorien_offen=request.args.get("kategorien") == "1",
        hinweis=request.args.get("hinweis"),
        fehler=request.args.get("fehler"),
    )


def produkt_hinzufuegen():
    """Legt ein Produkt an oder reaktiviert ein inaktives Produkt."""
    name = request.form.get("name", "").strip()
    unit = request.form.get("unit", "").strip() or "Stück"
    preis_text = request.form.get("price", "").strip()
    tax_text = request.form.get("tax_rate", "7").strip()
    zurueck = request.form.get("kategorie", "").strip()

    category_id = request.form.get("category_id") or None

    try:
        category_id = int(category_id) if category_id else None
    except ValueError:
        category_id = None

    def zurueck_url(**kwargs):
        if zurueck:
            kwargs["kategorie"] = zurueck

        return redirect(url_for("products", **kwargs))

    if not name:
        return zurueck_url(fehler="Bitte einen Namen eingeben.")

    try:
        price_cents = parse_preis(preis_text)
    except ValueError as fehler:
        return zurueck_url(fehler=str(fehler))

    if tax_text not in ("7", "19"):
        return zurueck_url(fehler="Bitte einen Steuersatz wählen.")

    with closing(connect_db()) as connection:
        try:
            schon_da = connection.execute(
                """
                SELECT id FROM products
                WHERE active = 1 AND lower(name) = lower(?)
                """,
                (name,),
            ).fetchone()

            if schon_da:
                return zurueck_url(
                    fehler=f"„{name}“ gibt es schon."
                )

            inaktiv = connection.execute(
                """
                SELECT id FROM products
                WHERE active = 0 AND name = ?
                """,
                (name,),
            ).fetchone()

            if inaktiv:
                connection.execute(
                    """
                    UPDATE products
                    SET active = 1, price_cents = ?, unit = ?,
                        tax_rate = ?, category_id = ?
                    WHERE id = ?
                    """,
                    (
                        price_cents,
                        unit,
                        int(tax_text),
                        category_id,
                        inaktiv["id"],
                    ),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO products
                        (name, price_cents, unit, tax_rate, category_id)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        price_cents,
                        unit,
                        int(tax_text),
                        category_id,
                    ),
                )

            connection.commit()

        except sqlite3.IntegrityError:
            connection.rollback()
            return zurueck_url(
                fehler=f"„{name}“ gibt es schon."
            )

    return zurueck_url(
        hinweis=f"„{name}“ wurde hinzugefügt."
    )


def produkt_loeschen(product_id):
    """Blendet ein Produkt aus, ohne alte Bestellungen zu beschädigen."""
    zurueck = request.form.get("kategorie", "").strip()

    def zurueck_url(**kwargs):
        if zurueck:
            kwargs["kategorie"] = zurueck

        return redirect(url_for("products", **kwargs))

    with closing(connect_db()) as connection:
        row = connection.execute(
            """
            SELECT name FROM products
            WHERE id = ? AND active = 1
            """,
            (product_id,),
        ).fetchone()

        if row is None:
            return zurueck_url(
                fehler="Produkt nicht gefunden."
            )

        connection.execute(
            "UPDATE products SET active = 0 WHERE id = ?",
            (product_id,),
        )
        connection.commit()

    return zurueck_url(
        hinweis=f"„{row['name']}“ wurde gelöscht."
    )


def produkt_bearbeiten(product_id):
    """Zeigt und speichert ein Produkt samt Büfett-Bestandteilen."""
    zurueck = request.values.get("kategorie", "").strip()

    def zurueck_url(**kwargs):
        if zurueck:
            kwargs["kategorie"] = zurueck

        return redirect(url_for("products", **kwargs))

    with closing(connect_db()) as connection:
        product = connection.execute(
            """
            SELECT id, name, price_cents, unit, tax_rate,
                   category_id, bundle_persons
            FROM products
            WHERE id = ? AND active = 1
            """,
            (product_id,),
        ).fetchone()

        if product is None:
            return zurueck_url(
                fehler="Produkt nicht gefunden."
            )

        categories = connection.execute(
            "SELECT id, name FROM categories ORDER BY sort_order, name"
        ).fetchall()

        def lade_teile():
            return connection.execute(
                """
                SELECT bi.component_id AS id,
                       p.name, p.unit, bi.quantity
                FROM bundle_items bi
                JOIN products p ON p.id = bi.component_id
                WHERE bi.bundle_id = ? AND p.active = 1
                ORDER BY p.name
                """,
                (product_id,),
            ).fetchall()

        def lade_neue_teile(roh_eintraege):
            """Lädt Name und Einheit für ausgewählte neue Bestandteile (bei Fehlern)."""
            if not roh_eintraege:
                return []

            ids = [cid for cid, _ in roh_eintraege]
            platzhalter = ",".join("?" for _ in ids)
            rows = connection.execute(
                f"""
                SELECT id, name, unit
                FROM products
                WHERE id IN ({platzhalter})
                  AND active = 1
                  AND id != ?
                  AND bundle_persons IS NULL
                """,
                (*ids, product_id),
            ).fetchall()
            produkt_map = {row["id"]: row for row in rows}

            ergebnis = []
            for cid, menge_text in roh_eintraege:
                row = produkt_map.get(cid)
                if row is not None:
                    ergebnis.append({
                        "id": cid,
                        "name": row["name"],
                        "unit": row["unit"],
                        "quantity": menge_text or "1",
                    })
            return ergebnis

        def zeige_formular(werte, fehler_text=None, neue_teile=None):
            teile = lade_teile()

            return render_template(
                "produkt_bearbeiten.html",
                product=werte,
                categories=categories,
                teile=teile,
                neue_teile=neue_teile or [],
                selected_category=zurueck,
                fehler=fehler_text,
            )

        if request.method == "GET":
            werte = dict(product)
            werte["price_text"] = (
                f"{product['price_cents'] / 100:.2f}"
                .replace(".", ",")
            )
            return zeige_formular(werte)

        name = request.form.get("name", "").strip()
        unit = request.form.get("unit", "").strip() or "Stück"
        preis_text = request.form.get("price", "").strip()
        tax_text = request.form.get("tax_rate", "").strip()
        bundle_text = request.form.get("bundle_persons", "").strip()
        category_id = request.form.get("category_id") or None

        try:
            category_id = int(category_id) if category_id else None
        except ValueError:
            category_id = None

        neue_teil_eintraege = []
        gesehene_ids = set()
        for feldname, roh_menge in request.form.items():
            if not feldname.startswith("neu_teil_"):
                continue

            id_text = feldname[len("neu_teil_"):]
            if not id_text.isdigit():
                continue

            cid = int(id_text)
            if cid in gesehene_ids:
                continue

            gesehene_ids.add(cid)
            neue_teil_eintraege.append((cid, roh_menge.strip()))

        neue_teile_anzeige = lade_neue_teile(neue_teil_eintraege)

        werte = {
            "id": product_id,
            "name": name,
            "unit": unit,
            "price_text": preis_text.replace(".", ","),
            "tax_rate": tax_text,
            "category_id": category_id,
            "bundle_persons": bundle_text,
        }

        if not name:
            return zeige_formular(
                werte,
                "Bitte einen Namen eingeben.",
                neue_teile_anzeige,
            )

        try:
            price_cents = parse_preis(preis_text)
        except ValueError as fehler:
            return zeige_formular(werte, str(fehler), neue_teile_anzeige)

        if tax_text not in ("7", "19"):
            return zeige_formular(
                werte,
                "Bitte einen Steuersatz wählen.",
                neue_teile_anzeige,
            )

        try:
            bundle_persons = (
                int(bundle_text)
                if bundle_text
                else None
            )

            if bundle_persons is not None and bundle_persons < 1:
                raise ValueError

        except ValueError:
            return zeige_formular(
                werte,
                "Die Personenzahl muss eine ganze Zahl ab 1 sein.",
                neue_teile_anzeige,
            )

        doppelt = connection.execute(
            """
            SELECT id FROM products
            WHERE active = 1
              AND lower(name) = lower(?)
              AND id != ?
            """,
            (name, product_id),
        ).fetchone()

        if doppelt:
            return zeige_formular(
                werte,
                f"„{name}“ gibt es schon.",
                neue_teile_anzeige,
            )

        try:
            connection.execute(
                """
                UPDATE products
                SET name = ?, price_cents = ?, unit = ?,
                    tax_rate = ?, category_id = ?, bundle_persons = ?
                WHERE id = ?
                """,
                (
                    name,
                    price_cents,
                    unit,
                    int(tax_text),
                    category_id,
                    bundle_persons,
                    product_id,
                ),
            )

            if bundle_persons is None:
                connection.execute(
                    "DELETE FROM bundle_items WHERE bundle_id = ?",
                    (product_id,),
                )

                if neue_teil_eintraege:
                    raise ValueError(
                        "Für Bestandteile bitte zuerst "
                        "eine Personenzahl eintragen."
                    )

            else:
                for teil in lade_teile():
                    roh = request.form.get(
                        f"teil_{teil['id']}",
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
                            """
                            DELETE FROM bundle_items
                            WHERE bundle_id = ? AND component_id = ?
                            """,
                            (product_id, teil["id"]),
                        )
                    else:
                        connection.execute(
                            """
                            UPDATE bundle_items SET quantity = ?
                            WHERE bundle_id = ? AND component_id = ?
                            """,
                            (menge, product_id, teil["id"]),
                        )

                for neu_id, roh_menge in neue_teil_eintraege:
                    try:
                        neu_menge = int(roh_menge)
                    except ValueError:
                        raise ValueError(
                            "Bitte eine Menge für jeden "
                            "neuen Bestandteil eingeben."
                        )

                    if neu_menge < 1:
                        raise ValueError(
                            "Die Menge muss mindestens 1 sein."
                        )

                    gueltig = connection.execute(
                        """
                        SELECT 1 FROM products
                        WHERE id = ?
                          AND active = 1
                          AND id != ?
                          AND bundle_persons IS NULL
                        """,
                        (neu_id, product_id),
                    ).fetchone()

                    if gueltig is None:
                        raise ValueError(
                            "Ungültiger Bestandteil."
                        )

                    connection.execute(
                        """
                        INSERT OR REPLACE INTO bundle_items
                            (bundle_id, component_id, quantity)
                        VALUES (?, ?, ?)
                        """,
                        (product_id, neu_id, neu_menge),
                    )

            connection.commit()

        except (ValueError, sqlite3.IntegrityError) as fehler:
            connection.rollback()
            return zeige_formular(werte, str(fehler), neue_teile_anzeige)

    return zurueck_url(
        hinweis=f"„{name}“ wurde gespeichert."
    )


def product_api():
    """Liefert Produktsuchergebnisse einschließlich Büfett-Bestandteilen."""
    search_term = request.args.get("query", "").strip()

    if not search_term:
        return jsonify([])

    result = []

    for product in search_products(search_term):
        eintrag = {
            "id": product["id"],
            "name": product["name"],
            "price_cents": product["price_cents"],
            "unit": product["unit"],
            "tax_rate": product["tax_rate"],
            "bundle_persons": product["bundle_persons"],
        }

        if product["bundle_persons"]:
            eintrag["components"] = get_bundle_components(
                product["id"],
                product["bundle_persons"],
            )

        result.append(eintrag)

    return jsonify(result)


def kategorie_hinzufuegen():
    """Legt eine neue Produktkategorie am Ende der Liste an."""
    name = request.form.get("name", "").strip()

    if not name:
        return redirect(
            url_for(
                "products",
                kategorien=1,
                fehler="Bitte einen Kategorienamen eingeben.",
            )
        )

    with closing(connect_db()) as connection:
        vorhanden = connection.execute(
            "SELECT id FROM categories WHERE lower(name) = lower(?)",
            (name,),
        ).fetchone()
        if vorhanden:
            return redirect(
                url_for(
                    "products",
                    kategorien=1,
                    fehler=f"Die Kategorie „{name}“ gibt es schon.",
                )
            )

        max_sort = connection.execute(
            "SELECT COALESCE(MAX(sort_order), 0) FROM categories"
        ).fetchone()[0]

        try:
            connection.execute(
                "INSERT INTO categories (name, sort_order) VALUES (?, ?)",
                (name, max_sort + 10),
            )
            connection.commit()
        except sqlite3.IntegrityError:
            connection.rollback()
            return redirect(
                url_for(
                    "products",
                    kategorien=1,
                    fehler=f"Die Kategorie „{name}“ gibt es schon.",
                )
            )

    return redirect(
        url_for(
            "products",
            kategorien=1,
            hinweis=f"Kategorie „{name}“ wurde hinzugefügt.",
        )
    )


def kategorie_bearbeiten(category_id):
    """Ändert den Namen einer bestehenden Kategorie."""
    name = request.form.get("name", "").strip()

    if not name:
        return redirect(
            url_for(
                "products",
                kategorien=1,
                fehler="Bitte einen Kategorienamen eingeben.",
            )
        )

    with closing(connect_db()) as connection:
        vorhanden = connection.execute(
            "SELECT id FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        if vorhanden is None:
            return redirect(
                url_for(
                    "products",
                    kategorien=1,
                    fehler="Kategorie nicht gefunden.",
                )
            )

        doppelt = connection.execute(
            """
            SELECT id FROM categories
            WHERE lower(name) = lower(?) AND id != ?
            """,
            (name, category_id),
        ).fetchone()
        if doppelt:
            return redirect(
                url_for(
                    "products",
                    kategorien=1,
                    fehler=f"Die Kategorie „{name}“ gibt es schon.",
                )
            )

        try:
            connection.execute(
                "UPDATE categories SET name = ? WHERE id = ?",
                (name, category_id),
            )
            connection.commit()
        except sqlite3.IntegrityError:
            connection.rollback()
            return redirect(
                url_for(
                    "products",
                    kategorien=1,
                    fehler=f"Die Kategorie „{name}“ gibt es schon.",
                )
            )

    return redirect(
        url_for(
            "products",
            kategorien=1,
            hinweis=f"Kategorie „{name}“ wurde gespeichert.",
        )
    )


def kategorie_verschieben(category_id):
    """Verschiebt eine Kategorie eine Position nach oben oder unten."""
    richtung = request.form.get("richtung", "").strip()
    if richtung not in ("hoch", "runter"):
        return redirect(url_for("products", kategorien=1))

    with closing(connect_db()) as connection:
        liste = [
            row["id"]
            for row in connection.execute(
                "SELECT id FROM categories ORDER BY sort_order, name, id"
            ).fetchall()
        ]

        if category_id not in liste:
            return redirect(
                url_for(
                    "products",
                    kategorien=1,
                    fehler="Kategorie nicht gefunden.",
                )
            )

        index = liste.index(category_id)
        if richtung == "hoch" and index > 0:
            liste[index - 1], liste[index] = liste[index], liste[index - 1]
        elif richtung == "runter" and index < len(liste) - 1:
            liste[index + 1], liste[index] = liste[index], liste[index + 1]

        for pos, cid in enumerate(liste):
            connection.execute(
                "UPDATE categories SET sort_order = ? WHERE id = ?",
                ((pos + 1) * 10, cid),
            )
        connection.commit()

    return redirect(url_for("products", kategorien=1))


def kategorie_loeschen(category_id):
    """Löscht eine Kategorie; ihre Produkte bleiben ohne Kategorie erhalten."""
    with closing(connect_db()) as connection:
        row = connection.execute(
            "SELECT name FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()
        if row is None:
            return redirect(
                url_for(
                    "products",
                    kategorien=1,
                    fehler="Kategorie nicht gefunden.",
                )
            )

        connection.execute(
            "DELETE FROM categories WHERE id = ?",
            (category_id,),
        )
        connection.commit()

    return redirect(
        url_for(
            "products",
            kategorien=1,
            hinweis=f"Kategorie „{row['name']}“ wurde gelöscht.",
        )
    )


def register_routes(app):
    app.add_url_rule(
        "/produkte",
        view_func=products,
    )
    app.add_url_rule(
        "/produkte/hinzufuegen",
        view_func=produkt_hinzufuegen,
        methods=["POST"],
    )
    app.add_url_rule(
        "/produkte/<int:product_id>/loeschen",
        view_func=produkt_loeschen,
        methods=["POST"],
    )
    app.add_url_rule(
        "/produkte/<int:product_id>/bearbeiten",
        view_func=produkt_bearbeiten,
        methods=["GET", "POST"],
    )
    app.add_url_rule(
        "/kategorien/hinzufuegen",
        view_func=kategorie_hinzufuegen,
        methods=["POST"],
    )
    app.add_url_rule(
        "/kategorien/<int:category_id>/bearbeiten",
        view_func=kategorie_bearbeiten,
        methods=["POST"],
    )
    app.add_url_rule(
        "/kategorien/<int:category_id>/verschieben",
        view_func=kategorie_verschieben,
        methods=["POST"],
    )
    app.add_url_rule(
        "/kategorien/<int:category_id>/loeschen",
        view_func=kategorie_loeschen,
        methods=["POST"],
    )
    app.add_url_rule(
        "/api/products",
        view_func=product_api,
    )
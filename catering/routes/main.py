"""Startseite und kompatible URLs für CSS und JavaScript."""

from flask import render_template, send_from_directory

from ..config import BASE_DIR


def home():
    return render_template("neue_bestellung.html")


def stylesheet():
    return send_from_directory(
        BASE_DIR / "static" / "css",
        "style.css",
    )


def order_script():
    return send_from_directory(
        BASE_DIR / "static" / "js",
        "order.js",
    )


def order_edit_script():
    return send_from_directory(
        BASE_DIR / "static" / "js",
        "order_edit.js",
    )


def product_edit_script():
    return send_from_directory(
        BASE_DIR / "static" / "js",
        "product_edit.js",
    )


def register_routes(app):
    app.add_url_rule(
        "/",
        view_func=home,
    )
    app.add_url_rule(
        "/style.css",
        view_func=stylesheet,
    )
    app.add_url_rule(
        "/order.js",
        view_func=order_script,
    )
    app.add_url_rule(
        "/order_edit.js",
        view_func=order_edit_script,
    )
    app.add_url_rule(
        "/product_edit.js",
        view_func=product_edit_script,
    )
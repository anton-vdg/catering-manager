"""Erstellung und Konfiguration der Flask-Anwendung."""

from flask import Flask

from .auth import zugangsschutz
from .config import APP_VERSION, BASE_DIR
from .helpers import euro, maps_url, tel_href
from .pdfs import register_pdf_fonts


def create_app():
    """Erstellt die Anwendung und registriert alle Routen."""
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )

    app.jinja_env.filters["euro"] = euro
    app.jinja_env.filters["maps_url"] = maps_url
    app.jinja_env.filters["tel_href"] = tel_href
    app.jinja_env.globals["app_version"] = APP_VERSION

    # Gilt für alle Seiten, APIs und statischen Dateien.
    app.before_request(zugangsschutz)

    register_pdf_fonts()

    from .routes import customers, main, orders, products, reports

    main.register_routes(app)
    products.register_routes(app)
    customers.register_routes(app)
    orders.register_routes(app)
    reports.register_routes(app)

    return app
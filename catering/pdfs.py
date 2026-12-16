"""PDF-Schriften und Erstellung der Bestell- und Auswertungs-PDFs."""

import re
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, A5
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .config import FONT_DIR
from .helpers import WEEKDAYS, euro, format_uhrzeit


def register_pdf_fonts():
    """Registriert die bisherigen Comic-Sans-Schriften."""
    pdfmetrics.registerFont(
        TTFont(
            "ComicSans",
            str(FONT_DIR / "Comic Sans MS.ttf"),
        )
    )
    pdfmetrics.registerFont(
        TTFont(
            "ComicSans-Bold",
            str(FONT_DIR / "Comic Sans MS Bold.ttf"),
        )
    )

    pdfmetrics.registerFontFamily(
        "ComicSans",
        normal="ComicSans",
        bold="ComicSans-Bold",
        italic="ComicSans",
        boldItalic="ComicSans-Bold",
    )


def create_order_pdf(order, items, total_cents):
    """Erzeugt das A5-PDF einer Bestellung und liefert einen BytesIO-Puffer."""
    order_id = order["id"]

    day = date.fromisoformat(order["order_date"])
    date_text = (
        f"{WEEKDAYS[day.weekday()]}, "
        f"{day.strftime('%d.%m.')}"
    )

    fulfillment = (
        "Abholung"
        if order["fulfillment_type"] == "abholung"
        else "Lieferung"
    )

    base = ParagraphStyle(
        "base",
        fontName="ComicSans",
        fontSize=14,
        leading=19,
    )
    center = ParagraphStyle(
        "center",
        parent=base,
        fontName="ComicSans-Bold",
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
    )
    zeit_text = format_uhrzeit(
        order["order_time"],
        order["order_time_end"],
    )

    right = ParagraphStyle(
        "right",
        parent=base,
        fontName="ComicSans-Bold",
        fontSize=14 if order["order_time_end"] else 16,
        leading=18 if order["order_time_end"] else 20,
        alignment=TA_RIGHT,
    )
    heading = ParagraphStyle(
        "heading",
        parent=base,
        fontName="ComicSans-Bold",
        fontSize=12,
        leading=16,
        spaceBefore=14,
        spaceAfter=4,
    )
    bundle_style = ParagraphStyle(
        "bundle",
        parent=base,
        fontName="ComicSans-Bold",
        alignment=TA_RIGHT,
        spaceBefore=6,
    )

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A5,
        leftMargin=2.5 * cm,
        rightMargin=1 * cm,
        topMargin=1 * cm,
        bottomMargin=1 * cm,
        title=f"Bestellung Nr. {order_id}",
    )

    header = Table(
        [[
            "",
            Paragraph(escape(date_text), center),
            Paragraph(
                f"{escape(zeit_text)}<br/>{fulfillment}",
                right,
            ),
        ]],
        colWidths=[1.3 * cm, 5.5 * cm, 4.5 * cm],
    )

    header.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ])
    )

    story = [
        header,
        Spacer(1, 0.5 * cm),
        Paragraph(
            f"<b>{escape(order['customer_name'])}</b>",
            base,
        ),
    ]

    if order["delivery_address"]:
        story.append(
            Paragraph(escape(order["delivery_address"]), base)
        )

    if order["customer_phone"]:
        story.append(
            Paragraph(escape(order["customer_phone"]), base)
        )

    if order["notes"]:
        story.append(Paragraph("Notizen", heading))
        story.append(
            Paragraph(
                escape(order["notes"]).replace("\n", "<br/>"),
                base,
            )
        )

    story.append(Paragraph("Bestellung", heading))

    bundle_ids = {
        item["bundle_id"]
        for item in items
        if item["bundle_id"]
    }

    def position_text(item):
        return (
            f"{item['quantity']} × "
            f"{escape(item['product_name'])} "
            f"({escape(item['unit'])})"
        )

    for item in items:
        if item["bundle_id"]:
            continue

        if item["product_id"] in bundle_ids:
            basis = re.sub(
                r"\s+ab\s+\d+\s+Personen?$",
                "",
                item["product_name"],
            )
            wort = (
                "Person"
                if item["quantity"] == 1
                else "Personen"
            )

            story.append(
                Paragraph(
                    f"{escape(basis)} für "
                    f"{item['quantity']} {wort}",
                    bundle_style,
                )
            )

            for teil in items:
                if teil["bundle_id"] == item["product_id"]:
                    story.append(
                        Paragraph(position_text(teil), base)
                    )
        else:
            story.append(
                Paragraph(position_text(item), base)
            )

    if total_cents:
        story.append(Spacer(1, 0.3 * cm))
        story.append(
            Paragraph(
                f"<b>Gesamtbetrag: {euro(total_cents)}</b>",
                right,
            )
        )

    doc.build(story)
    buffer.seek(0)
    return buffer


def create_report_pdf(kategorien, zeitraum, art):
    """Erzeugt das A4-PDF einer Tages- oder Wochenauswertung."""
    base = ParagraphStyle(
        "wbase",
        fontName="ComicSans",
        fontSize=10,
        leading=13,
    )
    bold = ParagraphStyle(
        "wbold",
        parent=base,
        fontName="ComicSans-Bold",
    )
    titel = ParagraphStyle(
        "wtitel",
        parent=base,
        fontName="ComicSans-Bold",
        fontSize=20,
        leading=24,
    )
    klein = ParagraphStyle(
        "wklein",
        parent=base,
        textColor=colors.grey,
    )

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=f"{art} {zeitraum}",
    )

    story = []

    if not kategorien:
        story.append(Paragraph(art, titel))
        story.append(Paragraph(escape(zeitraum), klein))
        story.append(Spacer(1, 0.5 * cm))
        story.append(
            Paragraph(
                "In diesem Zeitraum gibt es keine Bestellungen.",
                base,
            )
        )

    for index, kategorie in enumerate(kategorien):
        if index > 0:
            story.append(PageBreak())

        story.append(
            Paragraph(escape(kategorie["name"]), titel)
        )
        story.append(
            Paragraph(escape(zeitraum), klein)
        )
        story.append(Spacer(1, 0.5 * cm))

        mit_kg = kategorie["mit_kg"]

        if mit_kg:
            # Spanferkel im PDF chronologisch nach Tag und Uhrzeit listen
            # (nicht getrennt nach Gewicht/Produkt).
            spalten = 7
            breiten = [
                2.3 * cm,
                3.4 * cm,
                4.5 * cm,
                1.6 * cm,
                2.3 * cm,
                2.1 * cm,
                1.8 * cm,
            ]
            kopf = [
                "Tag",
                "Uhrzeit",
                "Kundenname",
                "kg",
                "Übergabe",
                "Zerlegen",
                "Anzahl",
            ]

            daten = [[Paragraph(text, bold) for text in kopf]]
            stil = [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
            ]

            alle_positionen = []
            for produkt in kategorie["produkte"]:
                kg_text = (
                    produkt["kg"]
                    if produkt["kg"] != "–"
                    else produkt["name"]
                )
                for pos in produkt["positionen"]:
                    alle_positionen.append((pos, kg_text))

            alle_positionen.sort(
                key=lambda eintrag: (
                    eintrag[0].get("order_date", ""),
                    eintrag[0].get("order_time", ""),
                    eintrag[0]["kunde"].lower(),
                )
            )

            gesamt_anzahl = 0
            vorheriger_tag = None

            for pos, kg_text in alle_positionen:
                aktueller_tag = pos.get("order_date", pos["tag"])
                if vorheriger_tag is not None and aktueller_tag != vorheriger_tag:
                    stil.append(
                        (
                            "LINEABOVE",
                            (0, len(daten)),
                            (-1, len(daten)),
                            0.5,
                            colors.grey,
                        )
                    )
                vorheriger_tag = aktueller_tag

                anzahl = str(pos["anzahl"])
                if pos["im_buefett"]:
                    anzahl += " (im Büfett)"

                gesamt_anzahl += pos["anzahl"]
                daten.append([
                    Paragraph(escape(pos["tag"]), bold),
                    Paragraph(escape(pos["uhrzeit"]), base),
                    Paragraph(escape(pos["kunde"]), base),
                    Paragraph(escape(kg_text), base),
                    Paragraph(escape(pos["uebergabe"]), base),
                    Paragraph(
                        "Ja" if pos["zerlegen"] else "Nein",
                        bold if pos["zerlegen"] else base,
                    ),
                    Paragraph(escape(anzahl), base),
                ])

            zeile = len(daten)
            daten.append(
                [Paragraph("Gesamt", bold)]
                + [""] * (spalten - 2)
                + [Paragraph(str(gesamt_anzahl), bold)]
            )
            stil.append(("SPAN", (0, zeile), (spalten - 2, zeile)))
            stil.append(("LINEABOVE", (0, zeile), (-1, zeile), 1, colors.black))

            tabelle = Table(
                daten,
                colWidths=breiten,
                repeatRows=1,
            )
            tabelle.setStyle(TableStyle(stil))
            story.append(tabelle)

            groessen = [
                f"{p['total']} × {p['kg'] if p['kg'] != '–' else p['name']}"
                for p in kategorie["produkte"]
                if p["total"] > 0
            ]
            if groessen:
                story.append(Spacer(1, 0.35 * cm))
                story.append(
                    Paragraph(
                        f"<b>Größen:</b> {escape(' · '.join(groessen))}",
                        base,
                    )
                )
            continue

        spalten = 4
        breiten = [
            7.4 * cm,
            3.5 * cm,
            3.6 * cm,
            3.5 * cm,
        ]
        kopf = ["Kundenname", "Tag", "Uhrzeit", "Anzahl"]

        daten = [
            [Paragraph(text, bold) for text in kopf]
        ]

        stil = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
        ]

        for produkt in kategorie["produkte"]:
            zeile = len(daten)

            daten.append(
                [Paragraph(escape(produkt["name"]), bold)]
                + [""] * (spalten - 1)
            )

            stil.append(
                ("SPAN", (0, zeile), (-1, zeile))
            )
            stil.append(
                (
                    "BACKGROUND",
                    (0, zeile),
                    (-1, zeile),
                    colors.HexColor("#e8e8e0"),
                )
            )

            for pos in produkt["positionen"]:
                anzahl = str(pos["anzahl"])

                if pos["im_buefett"]:
                    anzahl += " (im Büfett)"

                zellen = [
                    Paragraph(escape(pos["kunde"]), base),
                    Paragraph(escape(pos["tag"]), base),
                    Paragraph(
                        escape(pos["uhrzeit"]),
                        base,
                    ),
                    Paragraph(escape(anzahl), base),
                ]

                daten.append(zellen)

            zeile = len(daten)

            daten.append(
                [Paragraph("Gesamt", bold)]
                + [""] * (spalten - 2)
                + [Paragraph(str(produkt["total"]), bold)]
            )

            stil.append(
                (
                    "SPAN",
                    (0, zeile),
                    (spalten - 2, zeile),
                )
            )
            stil.append(
                (
                    "LINEBELOW",
                    (0, zeile),
                    (-1, zeile),
                    0.5,
                    colors.grey,
                )
            )

        tabelle = Table(
            daten,
            colWidths=breiten,
            repeatRows=1,
        )
        tabelle.setStyle(TableStyle(stil))
        story.append(tabelle)

    doc.build(story)
    buffer.seek(0)
    return buffer
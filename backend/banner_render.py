from __future__ import annotations

from reportlab.graphics import renderSVG
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth


WIDTH = 1200
HEIGHT = 360
BACKGROUND = HexColor("#F4F4F0")
FOREGROUND = HexColor("#1A1A1A")
MUTED = HexColor("#666666")
MINT = HexColor("#34D399")


def _fit_text(value: str, font_name: str, font_size: int, max_width: int) -> str:
    value = str(value or "")
    if stringWidth(value, font_name, font_size) <= max_width:
        return value
    while value and stringWidth(f"{value}...", font_name, font_size) > max_width:
        value = value[:-1]
    return f"{value.rstrip()}..."


def _add_qr(drawing: Drawing, value: str, x: int, y: int, size: int) -> None:
    qr = QrCodeWidget(value)
    qr.barWidth = 1
    qr.barHeight = 1
    bounds = qr.getBounds()
    qr.barWidth = size / (bounds[2] - bounds[0])
    qr.barHeight = size / (bounds[3] - bounds[1])
    qr.x = x
    qr.y = y
    drawing.add(qr)


def render_banner_svg(
    *,
    organisation: str,
    year: int | None,
    co2_kg: float,
    verification_url: str,
    lang: str = "nl",
) -> str:
    drawing = Drawing(WIDTH, HEIGHT)
    drawing.add(Rect(0, 0, WIDTH, HEIGHT, fillColor=BACKGROUND, strokeColor=None))
    drawing.add(Rect(0, 0, 18, HEIGHT, fillColor=MINT, strokeColor=None))

    def text(value: str, x: int, y: int, size: int, *, font: str = "Helvetica", color=FOREGROUND, max_width: int | None = None) -> None:
        if max_width is not None:
            value = _fit_text(value, font, size, max_width)
        drawing.add(String(x, y, value, fontName=font, fontSize=size, fillColor=color))

    french = lang == "fr"
    if year is None:
        period = "Total" if french else "Totaal"
    else:
        period = str(year)
    text("IN LIMBO", 48, 315, 18, font="Helvetica-Bold", color=MUTED)
    text(organisation, 48, 265, 32, font="Helvetica-Bold", max_width=800)
    text(f"CO2-impact - {period}", 48, 220, 20, color=MUTED)
    text(f"{co2_kg:.2f} kg CO2-eq", 48, 145, 42, font="Helvetica-Bold", max_width=800)
    text("économisée" if french else "bespaard", 48, 105, 20, color=MUTED)

    _add_qr(drawing, verification_url, 940, 70, 220)
    text("Scanner pour vérifier" if french else "Scan voor verificatie", 940, 45, 14, color=MUTED, max_width=220)
    return renderSVG.drawToString(drawing)

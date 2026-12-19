from __future__ import annotations

from reportlab.graphics import renderSVG
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Circle, Drawing, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth


WIDTH = 1200
BACKGROUND = HexColor("#F7F3EA")
FOREGROUND = HexColor("#20332A")
MUTED = HexColor("#5F6B62")
MINT = HexColor("#34D399")
LINK = HexColor("#2F6B4F")
SOFT_GREEN = HexColor("#E3F1E7")
SOFT_GOLD = HexColor("#F1E3BD")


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
    variant: str = "static",
    site_url: str = "https://inlimbo.brussels",
) -> str:
    if variant not in ("embedded", "static"):
        raise ValueError("Onbekende bannervariant")
    french = lang == "fr"
    embedded = variant == "embedded"
    height = 420 if embedded else 640
    drawing = Drawing(WIDTH, height)
    drawing.add(Rect(0, 0, WIDTH, height, fillColor=BACKGROUND, strokeColor=None))
    drawing.add(Rect(0, 0, 18, height, fillColor=MINT, strokeColor=None))
    drawing.add(Circle(1090, height - 65, 85, fillColor=SOFT_GREEN, strokeColor=None))
    drawing.add(Circle(85, 45, 32, fillColor=SOFT_GOLD, strokeColor=None))

    def text(value: str, x: int, y: int, size: int, *, font: str = "Helvetica", color=FOREGROUND, max_width: int | None = None) -> None:
        if max_width is not None:
            value = _fit_text(value, font, size, max_width)
        drawing.add(String(x, y, value, fontName=font, fontSize=size, fillColor=color))

    site_label = site_url.replace("https://", "").replace("http://", "").rstrip("/")
    scan_label = "Scanner pour vérifier" if french else "Scan voor verificatie"

    if embedded:
        text("IN LIMBO · EN DIRECT" if french else "IN LIMBO · LIVE", 48, height - 45, 16, font="Helvetica-Bold", color=MUTED)
        headline = f"{organisation} est partenaire d’In Limbo" if french else f"{organisation} is partner van In Limbo"
        text(headline, 48, height - 100, 28, font="Helvetica-Bold", max_width=800)
        text(f"{co2_kg:.2f} kg CO2-eq", 48, height - 185, 38, font="Helvetica-Bold", max_width=800)
        if year is None:
            period = "Impact total" if french else "Totale impact"
        else:
            period = str(year)
        text(period, 48, height - 230, 20, color=MUTED)
        short_line = "Le réemploi donne une seconde vie aux matériaux." if french else "Hergebruik geeft materialen een tweede leven."
        text(short_line, 48, height - 275, 18, color=MUTED, max_width=800)
        text(site_label, 48, 70, 16, font="Helvetica-Bold", color=LINK)
        _add_qr(drawing, verification_url, 1000, 75, 120)
        text(scan_label, 1000, 45, 12, color=MUTED, max_width=150)
        return renderSVG.drawToString(drawing)

    text("IN LIMBO · PARTENAIRE" if french else "IN LIMBO · PARTNER", 48, height - 45, 16, font="Helvetica-Bold", color=MUTED)
    text("INSTANTANÉ" if french else "MOMENTOPNAME", 950, height - 45, 14, font="Helvetica-Bold", color=MUTED, max_width=200)
    headline = f"{organisation} est partenaire d’In Limbo" if french else f"{organisation} is trotse partner van In Limbo"
    text(headline, 48, height - 105, 30, font="Helvetica-Bold", max_width=850)
    if french:
        text("Ensemble, nous faisons du réemploi une partie de notre fonctionnement", 48, height - 155, 20, color=MUTED, max_width=850)
        text("et réduisons notre impact écologique.", 48, height - 185, 20, color=MUTED, max_width=850)
    else:
        text("Samen geven we hergebruik een vaste plek in onze werking", 48, height - 155, 20, color=MUTED, max_width=850)
        text("en verkleinen we onze ecological impact.", 48, height - 185, 20, color=MUTED, max_width=850)

    if year is None:
        period = "Depuis le début" if french else "Sinds het begin"
    else:
        period = f"En {year}" if french else f"In {year}"
    text(f"{period}: {co2_kg:.2f} kg CO2-eq", 48, height - 255, 34, font="Helvetica-Bold", max_width=850)
    reason = "en optimisant collectivement notre politique matière." if french else "door ons materiaalbeleid collectief te optimaliseren."
    text(reason, 48, height - 295, 20, color=MUTED, max_width=850)

    if french:
        text("In Limbo relie des organisations pour partager les surplus", 48, height - 370, 18, color=MUTED, max_width=850)
        text("et leur donner une seconde vie.", 48, height - 405, 18, color=MUTED, max_width=850)
        text("Ensemble, nous réduisons nos déchets.", 48, height - 440, 18, color=MUTED, max_width=850)
    else:
        text("In Limbo verbindt partners om overtollige materialen te delen", 48, height - 370, 18, color=MUTED, max_width=850)
        text("en een tweede leven te geven.", 48, height - 405, 18, color=MUTED, max_width=850)
        text("Zo dragen we samen bij aan minder afval.", 48, height - 440, 18, color=MUTED, max_width=850)

    text(site_label, 48, 80, 16, font="Helvetica-Bold", color=LINK)
    _add_qr(drawing, verification_url, 1000, 95, 140)
    text(scan_label, 1000, 60, 12, color=MUTED, max_width=150)
    return renderSVG.drawToString(drawing)

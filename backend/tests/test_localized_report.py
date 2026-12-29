from routes.organisations import TRANSLATIONS, _draw_co2_highlight


class Canvas:
    def __init__(self):
        self.links = []

    def setFillColor(self, _color):
        pass

    def rect(self, *_args, **_kwargs):
        pass

    def setFont(self, *_args):
        pass

    def drawString(self, *_args):
        pass

    def stringWidth(self, text, _font, _size):
        return len(text) * 4

    def linkURL(self, url, *_args, **_kwargs):
        self.links.append(url)


def test_report_methodology_link_uses_report_language(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test/")

    for lang, expected in (
        ("nl", "https://example.test/nl/impact-methodologie"),
        ("fr", "https://example.test/fr/methodologie-impact"),
    ):
        canvas = Canvas()
        _draw_co2_highlight(canvas, 500, TRANSLATIONS[lang], 12.5, lang)
        assert canvas.links == [expected]

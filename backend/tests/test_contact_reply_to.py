"""Unit-tests voor de mail-parameteropbouw van send_email (reply-to / cc)."""
import asyncio

import notifications


def _capture_send(monkeypatch):
    captured = {}

    def fake_send(params):
        captured.update(params)
        return {"id": "test-id"}

    monkeypatch.setattr(notifications.resend.Emails, "send", fake_send)
    monkeypatch.setattr(notifications.resend, "api_key", "test-key")
    return captured


def test_send_email_sets_reply_to_and_cc(monkeypatch):
    captured = _capture_send(monkeypatch)
    asyncio.run(notifications.send_email(
        "bestuur@inlimbo.brussels", "Contactbericht: Jan", "<p>hoi</p>",
        reply_to=["jan@voorbeeld.be"], cc=["info@inlimbo.brussels"],
    ))
    assert captured["reply_to"] == ["jan@voorbeeld.be"], "reply moet naar de verzender gaan, niet naar noreply"
    assert captured["cc"] == ["info@inlimbo.brussels"]
    assert captured["to"] == ["bestuur@inlimbo.brussels"]


def test_send_email_filters_cc_equal_to_recipient(monkeypatch):
    captured = _capture_send(monkeypatch)
    asyncio.run(notifications.send_email(
        "info@inlimbo.brussels", "Contactbericht: Jan", "<p>hoi</p>",
        reply_to=["jan@voorbeeld.be"], cc=["info@inlimbo.brussels"],
    ))
    # CC aan zichzelf overslaan — de mail is al aan info@ geadresseerd
    assert "cc" not in captured
    assert captured["reply_to"] == ["jan@voorbeeld.be"]


def test_send_email_filters_reply_to_equal_to_recipient(monkeypatch):
    captured = _capture_send(monkeypatch)
    asyncio.run(notifications.send_email(
        "jan@voorbeeld.be", "Welkom", "<p>hoi</p>",
        reply_to=["jan@voorbeeld.be"], cc=None,
    ))
    assert "reply_to" not in captured


def test_send_email_without_optional_params_unchanged(monkeypatch):
    captured = _capture_send(monkeypatch)
    asyncio.run(notifications.send_email("to@x.be", "subj", "<p/>"))
    assert "reply_to" not in captured and "cc" not in captured

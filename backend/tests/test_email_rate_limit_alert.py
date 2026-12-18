"""Unit-tests voor de Resend-rate-limit-opvang: dagteller + ntfy-alert (max 1×/dag)."""
import asyncio

import pytest
from resend.exceptions import RateLimitError

import notifications


class _FakeStatsCollection:
    def __init__(self):
        self.docs = {}

    async def update_one(self, flt, update, upsert=False):
        doc = self.docs.setdefault(
            flt["_id"], {"_id": flt["_id"], "sent": 0, "rateLimited": 0, "alerted": False}
        )
        for k, v in update.get("$inc", {}).items():
            doc[k] = doc.get(k, 0) + v
        doc.update(update.get("$set", {}))

    async def find_one_and_update(self, flt, update, upsert=False, return_document=None):
        _id = flt["_id"]
        prev = self.docs.get(_id)
        if prev is None:
            if not upsert:
                return None
            prev = {"_id": _id, "sent": 0, "rateLimited": 0, "alerted": False}
            self.docs[_id] = prev
        snapshot = dict(prev)
        for k, v in update.get("$inc", {}).items():
            prev[k] = prev.get(k, 0) + v
        prev.update(update.get("$set", {}))
        return snapshot


class _FakeDB:
    def __init__(self):
        self.email_daily_stats = _FakeStatsCollection()


def _patch_send(monkeypatch, fn):
    monkeypatch.setattr(notifications.resend.Emails, "send", fn)
    monkeypatch.setattr(notifications.resend, "api_key", "test-key")


def _capture_ntfy(monkeypatch):
    calls = []

    async def fake_notify(**kwargs):
        calls.append(kwargs)

    monkeypatch.setattr(notifications, "notify_ntfy", fake_notify)
    return calls


def test_rate_limit_alert_sends_single_ntfy_per_day(monkeypatch):
    db = _FakeDB()
    calls = _capture_ntfy(monkeypatch)

    def raise_rate_limit(params):
        raise RateLimitError(
            message="Daily quota exceeded", error_type="daily_quota_exceeded", code="429"
        )

    _patch_send(monkeypatch, raise_rate_limit)

    for _ in range(3):
        asyncio.run(notifications.send_email("a@x.be", "test", "<p/>", db=db))

    assert len(calls) == 1, "er mag maar één ntfy-alert per dag komen"
    assert calls[0]["priority"] == "high"
    assert calls[0]["tags"] == ["warning"]
    assert "geweigerd: 1" in calls[0]["message"]
    assert db.email_daily_stats.docs[notifications._utc_today()]["rateLimited"] == 3


def test_successful_sends_are_counted(monkeypatch):
    db = _FakeDB()
    _capture_ntfy(monkeypatch)
    _patch_send(monkeypatch, lambda params: {"id": "test-id"})

    asyncio.run(notifications.send_email("a@x.be", "test", "<p/>", db=db))
    asyncio.run(notifications.send_email("b@x.be", "test", "<p/>", db=db))

    doc = db.email_daily_stats.docs[notifications._utc_today()]
    assert doc["sent"] == 2
    assert doc["rateLimited"] == 0


def test_alert_repeats_next_day(monkeypatch):
    db = _FakeDB()
    calls = _capture_ntfy(monkeypatch)

    def raise_rate_limit(params):
        raise RateLimitError(
            message="Daily quota exceeded", error_type="daily_quota_exceeded", code="429"
        )

    _patch_send(monkeypatch, raise_rate_limit)
    asyncio.run(notifications.send_email("a@x.be", "test", "<p/>", db=db))
    assert len(calls) == 1

    db.email_daily_stats.docs[notifications._utc_today()]["alerted"] = False
    asyncio.run(notifications.send_email("a@x.be", "test", "<p/>", db=db))
    assert len(calls) == 2, "na een nieuwe dag (vlag gereset) komt er opnieuw een alert"


def test_send_email_without_db_still_fails_soft(monkeypatch):
    calls = _capture_ntfy(monkeypatch)

    def raise_rate_limit(params):
        raise RateLimitError(
            message="Daily quota exceeded", error_type="daily_quota_exceeded", code="429"
        )

    _patch_send(monkeypatch, raise_rate_limit)
    asyncio.run(notifications.send_email("a@x.be", "test", "<p/>"))
    assert calls == []


def test_other_failures_do_not_alert(monkeypatch):
    db = _FakeDB()
    calls = _capture_ntfy(monkeypatch)

    def raise_generic(params):
        raise RuntimeError("connection reset")

    _patch_send(monkeypatch, raise_generic)
    asyncio.run(notifications.send_email("a@x.be", "test", "<p/>", db=db))
    assert calls == []
    assert db.email_daily_stats.docs.get(notifications._utc_today()) is None

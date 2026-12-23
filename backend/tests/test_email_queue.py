"""Unit-tests voor de e-mail-wachtrij: drempel 96, urgent-doorgang, flush."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from resend.exceptions import RateLimitError

import notifications
import tasks


class _FakeStatsCollection:
    def __init__(self):
        self.docs = {}

    async def find_one(self, flt, projection=None):
        return self.docs.get(flt["_id"])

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


class _FakeQueueCollection:
    def __init__(self):
        self.docs = []

    async def insert_one(self, doc):
        self.docs.append(dict(doc))

    async def delete_one(self, flt):
        self.docs = [d for d in self.docs if d.get("id") != flt.get("id")]

    async def delete_many(self, flt):
        cutoff = flt["enqueuedAt"]["$lt"]
        before = len(self.docs)
        self.docs = [d for d in self.docs if d["enqueuedAt"] >= cutoff]
        class _R:
            deleted_count = before - len(self.docs)
        return _R()

    async def count_documents(self, flt):
        return len(self.docs)

    def find(self, flt):
        self._filter = flt
        return self

    def sort(self, key, direction):
        self.docs.sort(key=lambda d: d[key], reverse=(direction == -1))
        return self

    def limit(self, n):
        self._limit = n
        return self

    async def to_list(self, _):
        return [d for d in self.docs if d["enqueuedAt"] >= self._filter["enqueuedAt"]["$gte"]][: self._limit]


class _FakeDB:
    def __init__(self):
        self.email_daily_stats = _FakeStatsCollection()
        self.email_queue = _FakeQueueCollection()


def _patch_send(monkeypatch, fn):
    monkeypatch.setattr(notifications.resend.Emails, "send", fn)
    monkeypatch.setattr(notifications.resend, "api_key", "test-key")


def test_non_urgent_mail_is_queued_at_threshold(monkeypatch):
    db = _FakeDB()
    db.email_daily_stats.docs[notifications._utc_today()] = {
        "_id": notifications._utc_today(), "sent": 96, "rateLimited": 0, "alerted": False,
    }
    calls = []
    _patch_send(monkeypatch, lambda params: calls.append(params) or {"id": "x"})

    sent = asyncio.run(notifications.send_email("a@x.be", "test", "<p/>", db=db))

    assert sent is False
    assert calls == [], "bij de drempel mag er niet meer direct verstuurd worden"
    assert len(db.email_queue.docs) == 1
    assert db.email_queue.docs[0]["to"] == "a@x.be"


def test_urgent_mail_bypasses_queue(monkeypatch):
    db = _FakeDB()
    db.email_daily_stats.docs[notifications._utc_today()] = {
        "_id": notifications._utc_today(), "sent": 99, "rateLimited": 0, "alerted": False,
    }
    calls = []
    _patch_send(monkeypatch, lambda params: calls.append(params) or {"id": "x"})

    sent = asyncio.run(notifications.send_email("a@x.be", "reset", "<p/>", db=db, urgent=True))

    assert sent is True
    assert len(calls) == 1, "dringende mails (wachtwoord-reset) gaan altijd direct"
    assert db.email_queue.docs == []


def test_rate_limit_enqueues_instead_of_losing_mail(monkeypatch):
    db = _FakeDB()
    ntfy_calls = []

    async def fake_notify(**kwargs):
        ntfy_calls.append(kwargs)

    monkeypatch.setattr(notifications, "notify_ntfy", fake_notify)

    def raise_rate_limit(params):
        raise RateLimitError(
            message="Daily quota exceeded", error_type="daily_quota_exceeded", code="429"
        )

    _patch_send(monkeypatch, raise_rate_limit)
    sent = asyncio.run(notifications.send_email("a@x.be", "test", "<p/>", db=db))

    assert sent is False
    assert len(db.email_queue.docs) == 1
    assert len(ntfy_calls) == 1


def test_flush_sends_queued_mails_after_reset(monkeypatch):
    db = _FakeDB()
    now = datetime.now(timezone.utc)
    db.email_queue.docs = [
        {"id": "1", "to": "a@x.be", "subject": "eerst", "html": "<p/>",
         "enqueuedAt": (now - timedelta(hours=2)).isoformat()},
        {"id": "2", "to": "b@x.be", "subject": "dan", "html": "<p/>",
         "enqueuedAt": (now - timedelta(hours=1)).isoformat()},
    ]
    calls = []
    _patch_send(monkeypatch, lambda params: calls.append(params) or {"id": "x"})

    result = asyncio.run(tasks.flush_email_queue(db))

    assert result["sent"] == 2 and result["left"] == 0
    assert [c["subject"] for c in calls] == ["eerst", "dan"], "oudste eerst"
    assert db.email_daily_stats.docs[notifications._utc_today()]["sent"] == 2


def test_flush_does_nothing_while_threshold_reached(monkeypatch):
    db = _FakeDB()
    db.email_daily_stats.docs[notifications._utc_today()] = {
        "_id": notifications._utc_today(), "sent": 96, "rateLimited": 0, "alerted": False,
    }
    db.email_queue.docs = [
        {"id": "1", "to": "a@x.be", "subject": "test", "html": "<p/>",
         "enqueuedAt": datetime.now(timezone.utc).isoformat()},
    ]
    calls = []
    _patch_send(monkeypatch, lambda params: calls.append(params) or {"id": "x"})

    result = asyncio.run(tasks.flush_email_queue(db))

    assert result["sent"] == 0 and calls == []
    assert len(db.email_queue.docs) == 1


def test_flush_expires_stale_mails(monkeypatch):
    db = _FakeDB()
    stale = (datetime.now(timezone.utc) - timedelta(hours=72)).isoformat()
    fresh = datetime.now(timezone.utc).isoformat()
    db.email_queue.docs = [
        {"id": "1", "to": "a@x.be", "subject": "oud", "html": "<p/>", "enqueuedAt": stale},
        {"id": "2", "to": "b@x.be", "subject": "vers", "html": "<p/>", "enqueuedAt": fresh},
    ]
    calls = []
    _patch_send(monkeypatch, lambda params: calls.append(params) or {"id": "x"})

    result = asyncio.run(tasks.flush_email_queue(db))

    assert result["expired"] == 1 and result["sent"] == 1
    assert [c["subject"] for c in calls] == ["vers"]

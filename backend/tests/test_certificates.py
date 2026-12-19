import asyncio

import certificates


class _FakeCertificates:
    def __init__(self):
        self.docs = {}

    async def insert_one(self, doc):
        self.docs[doc["id"]] = doc

    async def find_one(self, flt, projection=None):
        return self.docs.get(flt["id"])

    async def update_one(self, flt, update):
        self.docs[flt["id"]].update(update["$set"])


class _FakeDB:
    def __init__(self):
        self.certificates = _FakeCertificates()


def _item(checkin_id="ck1", weight=10):
    return {
        "id": checkin_id,
        "items": [{"material": "Hout", "weightKg": weight, "description": "test"}],
        "totalWeightKg": weight,
        "organisationId": "org1",
        "createdAt": "2025-05-01T10:00:00+00:00",
    }


def _data(checkins):
    return {
        "platform_given": [],
        "platform_received": [],
        "checkins": checkins,
        "checkouts": [],
        "source": [("checkins", doc) for doc in checkins],
    }


def test_additions_keep_certificate_valid(monkeypatch):
    async def run():
        db = _FakeDB()
        current = {"data": _data([_item()])}

        async def fake_load(db, subject_type, subject_id, year):
            return current["data"]

        monkeypatch.setattr(certificates, "load_report_data", fake_load)
        cert = await certificates.create_certificate(db, "org", "org1", "Test Org", 2025, current["data"])

        result = await certificates.verify_certificate(db, cert["id"])
        assert result["valid"] is True

        current["data"] = _data([_item(), _item("ck2", 5)])
        result = await certificates.verify_certificate(db, cert["id"])
        assert result["valid"] is True

    asyncio.run(run())


def test_corrections_invalidate_only_affected_certificate(monkeypatch):
    async def run():
        db = _FakeDB()
        current = {"data": _data([_item()])}

        async def fake_load(db, subject_type, subject_id, year):
            if year == 2024:
                return _data([_item()])
            return current["data"]

        monkeypatch.setattr(certificates, "load_report_data", fake_load)
        cert = await certificates.create_certificate(db, "org", "org1", "Test Org", 2025, current["data"])
        other = await certificates.create_certificate(db, "org", "org1", "Test Org", 2024, _data([_item()]))

        current["data"] = _data([_item(weight=12)])
        result = await certificates.verify_certificate(db, cert["id"])
        assert result["valid"] is False
        assert result["reason"] == "data_changed"

        result = await certificates.verify_certificate(db, cert["id"])
        assert result["reason"] == "data_changed"

        result = await certificates.verify_certificate(db, other["id"])
        assert result["valid"] is True

        current["data"] = _data([])
        result = await certificates.verify_certificate(db, other["id"])
        assert result["valid"] is True

    asyncio.run(run())

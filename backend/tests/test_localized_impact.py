import asyncio

from impact_data import load_organisation_impact


class Cursor:
    async def to_list(self, _limit):
        return []


class Collection:
    def find(self, *_args):
        return Cursor()


class Organisations:
    async def find_one(self, _query):
        return {"id": "org1", "status": "active"}


class DB:
    organisations = Organisations()
    platform_transfers = Collection()
    checkins = Collection()
    checkouts = Collection()


def test_organisation_impact_methodology_uses_requested_language():
    for lang, expected in (("nl", "/nl/impact-methodologie"), ("fr", "/fr/methodologie-impact")):
        _org, impact = asyncio.run(load_organisation_impact(DB(), "org1", lang=lang))
        assert impact["methodology"] == expected

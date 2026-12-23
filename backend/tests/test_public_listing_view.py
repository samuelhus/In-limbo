"""Unit-tests voor de foto-weergave in _public_listing_view: bezoekers zien
voortaan alle foto's van een aanbieding, de rest van de limited-view blijft
ongewijzigd (geen beschrijving, geen aanbieder-info)."""
import pytest

from routes.listings import _public_listing_view


LISTING = {
    "id": "l1",
    "slug": "houten-pallets",
    "title": "Houten pallets",
    "material": "hout",
    "status": "active",
    "quantity": 5,
    "description": "Vijf goede pallets",
    "userId": "u9",
    "organisationId": "o1",
    "searchKeywords": ["pallet", "hout"],
    "photos": ["https://res.cloudinary.com/a.jpg", "https://res.cloudinary.com/b.jpg", "https://res.cloudinary.com/c.jpg"],
}


def test_visitor_sees_all_photos():
    view = _public_listing_view(LISTING, None)
    assert view["photos"] == LISTING["photos"], "een bezoeker ziet alle foto's"
    assert view["limited"] is True


def test_visitor_limited_fields_unchanged():
    view = _public_listing_view(LISTING, None)
    assert "description" not in view, "de teaser-logica blijft: geen beschrijving voor bezoekers"
    assert "userId" not in view
    assert view["title"] == "Houten pallets"


def test_pending_user_sees_all_photos():
    view = _public_listing_view(LISTING, {"id": "u2", "status": "pending", "role": "user"})
    assert view["photos"] == LISTING["photos"]
    assert view["limited"] is True


def test_validated_user_gets_full_view():
    view = _public_listing_view(LISTING, {"id": "u2", "status": "validated", "role": "user"})
    assert view["photos"] == LISTING["photos"]
    assert view.get("limited") is None
    assert view["description"] == "Vijf goede pallets"
    assert "searchKeywords" not in view, "searchKeywords blijft server-only"


def test_donateur_sees_all_photos_without_offerer_identity():
    view = _public_listing_view(LISTING, {"id": "u3", "status": "validated", "role": "donateur"})
    assert view["photos"] == LISTING["photos"]
    assert "userId" not in view and "organisationId" not in view


def test_listing_without_photos_stays_safe():
    lst = dict(LISTING)
    lst["photos"] = []
    view = _public_listing_view(lst, None)
    assert view["photos"] == []

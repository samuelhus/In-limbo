from fastapi import APIRouter, Response

from deps import db
from sitemap import PUBLIC_LISTING_STATUSES, build_sitemap

router = APIRouter()


@router.get("/sitemap.xml")
async def sitemap():
    news_docs = await db.news.find(
        {},
        {"_id": 0, "id": 1, "postType": 1, "languages": 1, "publicationDate": 1, "createdAt": 1, "updatedAt": 1},
    ).to_list(10_000)
    listing_docs = await db.listings.find(
        {"status": {"$in": PUBLIC_LISTING_STATUSES}},
        {"_id": 0, "id": 1, "slug": 1, "status": 1, "createdAt": 1, "updatedAt": 1},
    ).to_list(10_000)
    return Response(
        content=build_sitemap(news_docs, listing_docs),
        media_type="application/xml",
        headers={"Cache-Control": "public, max-age=3600"},
    )

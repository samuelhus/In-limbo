import React, { useEffect, useMemo, useState } from 'react';
import Link from '@/components/LocalizedLink';
import { useTranslation } from 'react-i18next';
import { api } from '@/lib/api';

// Must match the actual org.category values (see Register.jsx / MijnOrganisatie.jsx CATS),
// not the display label — grouping below keys off the raw value.
const CATEGORY_ORDER = [
  'beeldende_kunsten', 'jeugdwerk', 'podiumkunsten', 'noodopvang',
  'sociaal_werk', 'sport', 'educatie', 'ander',
];

// Adds Cloudinary optimization params to Cloudinary URLs only.
const cld = (url, width) =>
  url.includes('res.cloudinary.com')
    ? url.replace('/upload/', `/upload/f_auto,q_auto,w_${width}/`)
    : url;

function shuffle(items) {
  const shuffled = [...items];
  for (let i = shuffled.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
  }
  return shuffled;
}

export default function Partners() {
  const { t } = useTranslation();
  const [orgs, setOrgs] = useState([]);

  useEffect(() => {
    api.get('/organisations', { params: { validated_only: true } })
      .then(({ data }) =>
        setOrgs(data.filter((o) => ['validated', 'active', 'inactive'].includes(o.status)))
      )
      .catch(() => {});
  }, []);

  const grouped = orgs.reduce((acc, o) => {
    const cats = o.categories?.length ? o.categories : [o.category || 'ander'];
    cats.forEach((c) => {
      (acc[c] = acc[c] || []).push(o);
    });
    return acc;
  }, {});

  const allPhotos = useMemo(() => {
    const queues = shuffle(orgs).map((org) =>
      shuffle(org.photos || []).map((photo) => ({
        url: photo,
        orgName: org.name,
        orgSlug: org.slug || org.id,
      }))
    );
    const maxPhotos = queues.reduce((max, queue) => Math.max(max, queue.length), 0);
    const photos = [];
    for (let index = 0; index < maxPhotos; index += 1) {
      queues.forEach((queue) => {
        if (queue[index]) photos.push(queue[index]);
      });
    }
    return photos;
  }, [orgs]);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-10 py-12" data-testid="partners-page">
      <p className="overline mb-2">{t('partners.overline')}</p>
      <h1 className="text-5xl font-bold tracking-tight mb-8">{t('partners.title')}</h1>

      {/* Photo strip — dynamic collage of organisation photos */}
      {allPhotos.length > 0 && (
        <div className="mb-12 overflow-hidden" data-testid="partner-photo-strip">
          <div className="flex gap-2 overflow-x-auto pb-2">
            {allPhotos.map((photo, i) => (
              <Link
                key={`${photo.orgSlug}-${i}`}
                to={`/organisaties/${photo.orgSlug}`}
                className="flex-shrink-0 aspect-square w-24 sm:w-32 overflow-hidden border border-border hover:border-foreground transition-colors"
                title={photo.orgName}
              >
                <img
                  src={cld(photo.url, 200)}
                  alt={photo.orgName}
                  className="w-full h-full object-cover"
                  loading="lazy"
                />
              </Link>
            ))}
          </div>
        </div>
      )}

      {CATEGORY_ORDER.map((cat) => {
        const catOrgs = grouped[cat];
        if (!catOrgs?.length) return null;
        return (
          <div key={cat} className="mb-12 border-t border-border pt-8" data-testid={`partner-category-${cat}`}>
            <p className="overline mb-4">{t(`org_categories.${cat}`)}</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
              {catOrgs.map((org) => (
                <Link
                  key={`${cat}-${org.id}`}
                  to={`/organisaties/${org.slug || org.id}`}
                  data-testid={`partner-link-${org.id}`}
                  className="border border-border px-4 py-3 text-sm hover:bg-muted transition-colors"
                >
                  {org.name}
                </Link>
              ))}
            </div>
          </div>
        );
      })}

      {orgs.length === 0 && (
        <p className="text-muted-foreground">{t('partners.empty')}</p>
      )}
    </div>
  );
}

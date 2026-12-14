import React, { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { api } from '@/lib/api';

// Site-brede aankondigingsbanner (tab 'Site' in het admin-paneel, zie
// routes/site.py). Bewust zonder sluitknop: een sluitingsmelding moet
// blijven staan zolang de admin hem aan laat.
export default function SiteBanner() {
  const { i18n } = useTranslation();
  const [banner, setBanner] = useState(null);

  useEffect(() => {
    let alive = true;
    api.get('/banner')
      .then(({ data }) => { if (alive) setBanner(data); })
      .catch(() => { if (alive) setBanner({ enabled: false }); });
    return () => { alive = false; };
  }, []);

  if (!banner || !banner.enabled) return null;

  const fr = (i18n.language || '').startsWith('fr');
  const title = (fr ? banner.title_fr : banner.title_nl) || (!fr ? banner.title_fr : banner.title_nl) || '';
  const body = (fr ? banner.body_fr : banner.body_nl) || (!fr ? banner.body_nl : banner.body_fr) || '';
  const ctaLabel = (fr ? banner.cta_label_fr : banner.cta_label_nl)
    || (fr ? banner.cta_label_nl : banner.cta_label_fr) || '';
  if (!title && !body) return null;

  const internal = banner.cta_url && banner.cta_url.startsWith('/') && !banner.cta_url.startsWith('//');

  return (
    <div className="bg-amber-400 text-foreground" data-testid="site-banner">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-10 py-3 flex flex-wrap items-center gap-x-4 gap-y-1">
        <span className="inline-block w-3 h-3 rounded-full bg-foreground animate-pulse shrink-0" data-testid="site-banner-dot" />
        {title && (
          <p className="font-semibold text-base sm:text-lg leading-snug" data-testid="site-banner-title">
            {title}
          </p>
        )}
        {body && (
          <p className="text-foreground/90 text-sm sm:text-base leading-snug flex-1 min-w-[200px]" data-testid="site-banner-body">
            {body}
          </p>
        )}
        {banner.cta_url && ctaLabel && (internal ? (
          <Link
            to={banner.cta_url}
            className="shrink-0 text-sm sm:text-base font-semibold underline underline-offset-4 hover:opacity-80"
            data-testid="site-banner-cta"
          >
            {ctaLabel}
          </Link>
        ) : (
          <a
            href={banner.cta_url}
            target={banner.cta_url.startsWith('https://') ? '_blank' : undefined}
            rel="noopener noreferrer"
            className="shrink-0 text-sm sm:text-base font-semibold underline underline-offset-4 hover:opacity-80"
            data-testid="site-banner-cta"
          >
            {ctaLabel}
          </a>
        ))}
      </div>
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { api } from '@/lib/api';

export default function BannerVerificatie() {
  const { token } = useParams();
  const { t } = useTranslation();
  const [result, setResult] = useState(null);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    setResult(null);
    setNotFound(false);
    api.get(`/banners/verify/${encodeURIComponent(token)}`)
      .then(({ data }) => setResult(data))
      .catch(() => setNotFound(true));
  }, [token]);

  if (notFound) {
    return <div className="max-w-3xl mx-auto px-4 py-24" data-testid="banner-verification-not-found">{t('banner_verification.not_found')}</div>;
  }
  if (!result) {
    return <div className="max-w-3xl mx-auto px-4 py-24 text-muted-foreground">{t('common.loading')}</div>;
  }

  const banner = result.banner;
  return (
    <div className="max-w-3xl mx-auto px-4 py-16" data-testid="banner-verification-page">
      <p className="overline mb-3">{t('banner_verification.title')}</p>
      <h1 className="text-4xl font-bold tracking-tight">{t('banner_verification.valid')}</h1>
      <div className="mt-8 border-t border-border pt-6 space-y-2 text-sm" data-testid="banner-verification-details">
        <p><span className="font-semibold">{t('banner_verification.organisation')}:</span> {banner.organisation}</p>
        <p><span className="font-semibold">{t('banner_verification.period')}:</span> {banner.year ?? t('banner_verification.total')}</p>
        <p><span className="font-semibold">{t('banner_verification.issued')}:</span> {(banner.issuedAt || '').slice(0, 10)}</p>
        <p><span className="font-semibold">{t('banner_verification.co2')}:</span> {Number(banner.totalCo2Kg || 0).toFixed(2)} kg CO₂-eq</p>
      </div>
    </div>
  );
}

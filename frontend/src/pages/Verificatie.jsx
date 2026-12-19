import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { api } from '@/lib/api';

export default function Verificatie() {
  const { certificateId } = useParams();
  const { t } = useTranslation();
  const [result, setResult] = useState(null);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    setResult(null);
    setNotFound(false);
    api.get(`/certificates/verify/${certificateId}`)
      .then(({ data }) => setResult(data))
      .catch(() => setNotFound(true));
  }, [certificateId]);

  if (notFound) {
    return <div className="max-w-3xl mx-auto px-4 py-24" data-testid="verification-not-found">{t('verification.not_found')}</div>;
  }
  if (!result) {
    return <div className="max-w-3xl mx-auto px-4 py-24 text-muted-foreground">{t('common.loading')}</div>;
  }

  const cert = result.certificate;
  const reasonKey = result.reason === 'data_changed'
    ? 'verification.data_changed'
    : result.reason === 'revoked'
      ? 'verification.revoked'
      : null;

  return (
    <div className="max-w-3xl mx-auto px-4 py-16" data-testid="verification-page">
      <p className="overline mb-3">{t('verification.title')}</p>
      <h1 className="text-4xl font-bold tracking-tight">
        {result.valid ? t('verification.valid') : t('verification.invalid')}
      </h1>
      {reasonKey && (
        <p className="mt-4 text-sm text-destructive" data-testid="verification-reason">{t(reasonKey)}</p>
      )}
      {cert && (
        <div className="mt-8 border-t border-border pt-6 space-y-2 text-sm" data-testid="verification-details">
          <p><span className="font-semibold">{t('verification.organisation')}:</span> {cert.subjectName}</p>
          <p><span className="font-semibold">{t('verification.year')}:</span> {cert.year}</p>
          <p><span className="font-semibold">{t('verification.issued')}:</span> {(cert.issuedAt || '').slice(0, 10)}</p>
          {cert.partial && <p>{t('verification.partial')}</p>}
          <p><span className="font-semibold">{t('verification.co2')}:</span> {Number(cert.totalCo2Kg || 0).toFixed(2)} kg CO₂-eq</p>
        </div>
      )}
    </div>
  );
}

import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { API_BASE } from '@/lib/api';

export default function ImpactBannerManager({ orgId }) {
  const { t, i18n } = useTranslation();
  const currentYear = String(new Date().getFullYear());
  const [period, setPeriod] = useState('total');
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState('');
  const lang = (i18n.language || 'nl').startsWith('fr') ? 'fr' : 'nl';
  const query = new URLSearchParams({ lang });
  if (period !== 'total') query.set('year', period);
  const queryString = query.toString();
  const apiBase = /^https?:\/\//.test(API_BASE) ? API_BASE : `${window.location.origin}${API_BASE}`;
  const baseUrl = `${apiBase}/banners/organisations/${encodeURIComponent(orgId)}`;
  const embedUrl = `${baseUrl}/impact?${queryString}`;
  const imageUrl = `${baseUrl}/impact.svg?${queryString}`;
  const downloadUrl = `${imageUrl}&download=true`;
  const embedCode = `<iframe src="${embedUrl}" width="600" height="180" style="border:0;max-width:100%;" title="In Limbo CO2-impact" loading="lazy"></iframe>`;

  const copyEmbedCode = async () => {
    try {
      await navigator.clipboard.writeText(embedCode);
      setCopied(true);
      setError('');
    } catch {
      setError(t('impact_banner.copy_failed'));
    }
  };

  return (
    <section className="mt-16 border-t border-border pt-6" data-testid="impact-banner-manager">
      <p className="overline mb-1">{t('impact_banner.title')}</p>
      <p className="text-sm text-muted-foreground mb-4">{t('impact_banner.subtitle')}</p>

      <label className="label-overline" htmlFor={`impact-banner-period-${orgId}`}>
        {t('impact_banner.period')}
      </label>
      <select
        id={`impact-banner-period-${orgId}`}
        className="input-flat mt-1 mb-4"
        value={period}
        onChange={(event) => {
          setPeriod(event.target.value);
          setCopied(false);
          setError('');
        }}
        data-testid="impact-banner-period"
      >
        <option value="total">{t('impact_banner.total')}</option>
        <option value={currentYear}>{t('impact_banner.current_year', { year: currentYear })}</option>
      </select>

      <p className="overline mb-2">{t('impact_banner.preview')}</p>
      <img
        src={imageUrl}
        alt={t('impact_banner.preview_alt')}
        className="w-full max-w-2xl border border-border mb-4"
        onError={() => setError(t('impact_banner.error'))}
        data-testid="impact-banner-preview"
      />

      <label className="label-overline" htmlFor={`impact-banner-code-${orgId}`}>
        {t('impact_banner.embed_code')}
      </label>
      <textarea
        id={`impact-banner-code-${orgId}`}
        className="input-flat w-full mt-1 mb-3 font-mono text-xs"
        rows={4}
        readOnly
        value={embedCode}
        onFocus={(event) => event.target.select()}
        data-testid="impact-banner-embed-code"
      />
      <div className="flex flex-wrap gap-3">
        <button type="button" onClick={copyEmbedCode} className="btn-secondary" data-testid="impact-banner-copy">
          {copied ? t('impact_banner.copied') : t('impact_banner.copy')}
        </button>
        <a href={downloadUrl} download className="btn-secondary inline-block" data-testid="impact-banner-download">
          {t('impact_banner.download')}
        </a>
      </div>
      {error && <p className="text-sm text-destructive mt-3" data-testid="impact-banner-error">{error}</p>}
    </section>
  );
}

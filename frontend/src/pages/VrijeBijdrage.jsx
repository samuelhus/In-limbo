import React from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { useTranslation } from 'react-i18next';
import bancontactLogo from '@/assets/bancontact-2021.svg';

const PAYMENT_URL = 'https://pay.bancontact.net/T/1/12B393E633DCC32C9F2F94FF';
const ACCOUNT_HOLDER = 'Toestand VZW';
const IBAN = 'BE76 7350 3121 5695';
const REFERENCE = 'IN LIMBO';

export default function VrijeBijdrage() {
  const { t } = useTranslation();
  const criteria = t('vrije_bijdrage.criteria', { returnObjects: true });

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-10" data-testid="vrije-bijdrage-page">
      <section className="py-16 border-b border-border">
        <p className="overline mb-4">{t('vrije_bijdrage.overline')}</p>
        <h1 className="text-5xl sm:text-6xl font-bold tracking-tight leading-[0.95] max-w-3xl">
          {t('vrije_bijdrage.title')}
        </h1>
        <p className="mt-6 text-lg text-foreground/80 max-w-2xl leading-relaxed">
          {t('vrije_bijdrage.intro')}
        </p>
      </section>

      <section className="py-16 border-b border-border">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-12">
          <div>
            <h2 className="text-3xl font-bold tracking-tight mb-6">{t('vrije_bijdrage.funding_title')}</h2>
            <p className="text-foreground/80 leading-relaxed">{t('vrije_bijdrage.funding_text')}</p>
          </div>
          <div>
            <h2 className="text-3xl font-bold tracking-tight mb-6">{t('vrije_bijdrage.contribution_title')}</h2>
            <p className="text-foreground/80 leading-relaxed">{t('vrije_bijdrage.contribution_text')}</p>
          </div>
        </div>
      </section>

      <section className="py-16 border-b border-border">
        <div className="max-w-3xl">
          <h2 className="text-3xl font-bold tracking-tight mb-4">{t('vrije_bijdrage.criteria_title')}</h2>
          <p className="text-foreground/80 leading-relaxed mb-8">{t('vrije_bijdrage.criteria_intro')}</p>
          <ol className="space-y-6">
            {criteria.map((criterion, index) => (
              <li key={criterion.title} className="flex gap-4" data-testid={`vrije-bijdrage-criterion-${index}`}>
                <span className="text-2xl font-bold text-muted-foreground/50 leading-none">
                  {String(index + 1).padStart(2, '0')}
                </span>
                <div>
                  <h3 className="font-semibold mb-1">{criterion.title}</h3>
                  <p className="text-sm text-foreground/70 leading-relaxed">{criterion.text}</p>
                </div>
              </li>
            ))}
          </ol>
          <p className="mt-8 border-l-2 border-foreground pl-4 text-foreground/80 leading-relaxed">
            {t('vrije_bijdrage.criteria_note')}
          </p>
        </div>
      </section>

      <section className="py-16">
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_auto] gap-10 items-center border border-border bg-muted/20 p-6 sm:p-10">
          <div>
            <h2 className="text-3xl font-bold tracking-tight mb-4">{t('vrije_bijdrage.payment_title')}</h2>
            <p className="text-foreground/80 leading-relaxed">{t('vrije_bijdrage.payment_text')}</p>
            <dl className="mt-8 space-y-4 text-sm">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-1">
                <dt className="overline">{t('vrije_bijdrage.account_holder_label')}</dt>
                <dd className="sm:col-span-2 font-medium">{ACCOUNT_HOLDER}</dd>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-1">
                <dt className="overline">{t('vrije_bijdrage.iban_label')}</dt>
                <dd className="sm:col-span-2 font-mono break-all">{IBAN}</dd>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-1">
                <dt className="overline">{t('vrije_bijdrage.reference_label')}</dt>
                <dd className="sm:col-span-2 font-mono">{REFERENCE}</dd>
              </div>
            </dl>
            <a
              href={PAYMENT_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-secondary mt-8 lg:hidden"
              aria-label={t('vrije_bijdrage.payment_cta')}
              data-testid="vrije-bijdrage-payment-link"
            >
              <span className="flex items-center bg-white px-2 py-1">
                <img src={bancontactLogo} alt="Bancontact" className="h-9 w-auto" />
              </span>
              <span>{t('vrije_bijdrage.payment_cta')}</span>
            </a>
          </div>
          <div className="bg-white p-4 border border-border justify-self-center" data-testid="vrije-bijdrage-qr">
            <QRCodeSVG
              value={PAYMENT_URL}
              size={240}
              level="M"
              role="img"
              aria-label={t('vrije_bijdrage.qr_label')}
            />
          </div>
        </div>
      </section>
    </div>
  );
}

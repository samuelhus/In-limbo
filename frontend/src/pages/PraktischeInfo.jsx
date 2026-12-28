import React, { useEffect, useState } from 'react';
import Link from '@/components/LocalizedLink';
import { useTranslation } from 'react-i18next';
import { api } from '@/lib/api';
import { sanitizeRichText, legacyContentToHtml } from '@/lib/richtext';
import { DEFAULT_CONTACT_INFO } from '@/lib/contactDefaults';

// Praktische informatie (adres, openingsuren, IBAN, KBO…): het beheerbare
// tekstblok uit het admin-tabblad "Site", dat vroeger in de linkerkolom van
// /contact stond. Taal van de bezoeker, met fallback naar de andere taal en
// daarna naar de standaardwaarden.
export default function PraktischeInfo() {
  const { t, i18n } = useTranslation();

  const [contactInfo, setContactInfo] = useState(null);

  useEffect(() => {
    let alive = true;
    api.get('/contact-info')
      .then(({ data }) => { if (alive) setContactInfo(data); })
      .catch(() => { if (alive) setContactInfo({ text_nl: '', text_fr: '' }); });
    return () => { alive = false; };
  }, []);

  const frLang = (i18n.language || '').startsWith('fr');
  const savedInfo = contactInfo || { text_nl: '', text_fr: '' };
  const detailsRaw = frLang
    ? (savedInfo.text_fr || savedInfo.text_nl || DEFAULT_CONTACT_INFO.text_fr)
    : (savedInfo.text_nl || savedInfo.text_fr || DEFAULT_CONTACT_INFO.text_nl);
  const detailsHtml = sanitizeRichText(legacyContentToHtml(detailsRaw));

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-10" data-testid="praktische-info-page">
      {/* HERO */}
      <section className="py-16 border-b border-border">
        <p className="overline mb-2">{t('praktische_info.overline')}</p>
        <h1 className="text-5xl sm:text-6xl font-bold tracking-tight leading-[0.95] max-w-3xl">
          {t('praktische_info.title')}
        </h1>
        <p className="mt-6 text-lg text-foreground/80 max-w-2xl leading-relaxed">
          {t('praktische_info.subtitle')}
        </p>
      </section>

      {/* DETAILS */}
      <section className="py-16 border-b border-border">
        <div className="max-w-2xl" data-testid="praktische-info-details">
          <div
            className="text-foreground/80 text-sm leading-relaxed [&_p]:my-2 [&_strong]:text-foreground [&_a]:underline underline-offset-2"
            data-testid="praktische-info-content"
            dangerouslySetInnerHTML={{ __html: detailsHtml }}
          />
        </div>
      </section>

      {/* NAAR CONTACT */}
      <section className="py-16">
        <div className="max-w-2xl">
          <p className="text-foreground/80 leading-relaxed mb-6">
            {t('praktische_info.contact_text')}
          </p>
          <Link to="/contact" className="btn-primary" data-testid="praktische-info-to-contact">
            {t('praktische_info.contact_link')}
          </Link>
        </div>
      </section>
    </div>
  );
}

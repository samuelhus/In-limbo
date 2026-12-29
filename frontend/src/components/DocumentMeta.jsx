import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  findLocalizedRoute,
  getLocalizedPath,
  getPathLanguage,
  normalizeLanguage,
} from '../lib/localizedRoutes';

export const PUBLIC_SITE_URL = (process.env.REACT_APP_SITE_URL || 'https://www.inlimbo.brussels').replace(/\/+$/, '');

const MetaContext = createContext({ overrides: {}, setOverrides: () => {} });
const OG_TAGS = [
  'og:title',
  'og:description',
  'og:type',
  'og:url',
  'og:site_name',
  'og:image',
  'og:image:alt',
  'og:locale',
  'og:locale:alternate',
];

export function DocumentMetaProvider({ children }) {
  const [overrides, setOverrides] = useState({});
  const value = useMemo(() => ({ overrides, setOverrides }), [overrides]);
  return <MetaContext.Provider value={value}>{children}</MetaContext.Provider>;
}

export function usePageMeta({
  title,
  description,
  image,
  type,
  availableLanguages,
  noindex,
} = {}) {
  const { pathname } = useLocation();
  const { setOverrides } = useContext(MetaContext);
  const languagesKey = availableLanguages === undefined ? null : (availableLanguages || []).join(',');

  useEffect(() => {
    const languages = languagesKey === null ? undefined : (languagesKey ? languagesKey.split(',') : []);
    setOverrides((current) => ({
      ...current,
      pathname,
      title,
      description,
      image,
      type,
      availableLanguages: languages,
      noindex,
    }));
    return () => {
      setOverrides((current) => (current.pathname === pathname ? {} : current));
    };
  }, [pathname, title, description, image, type, languagesKey, noindex, setOverrides]);
}

function metaText(value) {
  return String(value || '')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function metaDescription(value) {
  const text = metaText(value);
  return text.length > 160 ? `${text.slice(0, 159).trimEnd()}…` : text;
}

function setMeta(kind, key, content) {
  const selector = `meta[${kind}="${key}"]`;
  let tag = document.head.querySelector(selector);
  if (!tag) {
    tag = document.createElement('meta');
    tag.setAttribute(kind, key);
    document.head.appendChild(tag);
  }
  tag.setAttribute('content', content);
}

function removeMeta(kind, key) {
  document.head.querySelector(`meta[${kind}="${key}"]`)?.remove();
}

function removeAlternates() {
  document.head.querySelectorAll('link[data-localized-alternate]').forEach((tag) => tag.remove());
}

function addAlternate(hreflang, href) {
  const tag = document.createElement('link');
  tag.setAttribute('rel', 'alternate');
  tag.setAttribute('hreflang', hreflang);
  tag.setAttribute('href', href);
  tag.setAttribute('data-localized-alternate', 'true');
  document.head.appendChild(tag);
}

function clearPublicTags() {
  document.head.querySelector('link[rel="canonical"]')?.remove();
  removeAlternates();
  OG_TAGS.forEach((key) => removeMeta('property', key));
  document.head.querySelector('#localized-structured-data')?.remove();
}

export default function DocumentMeta() {
  const { t, i18n } = useTranslation();
  const { pathname } = useLocation();
  const { overrides } = useContext(MetaContext);
  const currentLanguage = normalizeLanguage(i18n.resolvedLanguage || i18n.language);
  const language = getPathLanguage(pathname) || currentLanguage;

  useEffect(() => {
    const match = findLocalizedRoute(pathname);
    const active = overrides.pathname === pathname ? overrides : {};
    const rawLanguages = active.availableLanguages === undefined ? ['nl', 'fr'] : active.availableLanguages;
    const availableLanguages = [...new Set(rawLanguages.map(normalizeLanguage))];
    const titleText = metaText(active.title);
    const title = titleText ? `${titleText} · in—limbo` : t('meta.title');
    const description = metaDescription(active.description || t('meta.description'));

    document.title = title;
    setMeta('name', 'description', description);
    document.documentElement.lang = language;

    const indexable = Boolean(
      match && !active.noindex && availableLanguages.length > 0 && availableLanguages.includes(language)
    );
    setMeta('name', 'robots', indexable ? 'index,follow' : 'noindex,nofollow');
    if (!indexable) {
      clearPublicTags();
      return;
    }

    const canonicalUrl = `${PUBLIC_SITE_URL}${getLocalizedPath(match.route.key, language, match.params)}`;
    let canonical = document.head.querySelector('link[rel="canonical"]');
    if (!canonical) {
      canonical = document.createElement('link');
      canonical.setAttribute('rel', 'canonical');
      document.head.appendChild(canonical);
    }
    canonical.setAttribute('href', canonicalUrl);

    removeAlternates();
    const alternateUrls = {};
    availableLanguages.forEach((lang) => {
      const url = `${PUBLIC_SITE_URL}${getLocalizedPath(match.route.key, lang, match.params)}`;
      alternateUrls[lang] = url;
      addAlternate(`${lang}-BE`, url);
    });
    const defaultUrl = alternateUrls.nl || alternateUrls[availableLanguages[0]];
    if (defaultUrl) addAlternate('x-default', defaultUrl);

    const alternateLanguage = availableLanguages.find((lang) => lang !== language);
    const image = active.image || `${PUBLIC_SITE_URL}/favicon.png`;
    setMeta('property', 'og:title', title);
    setMeta('property', 'og:description', description);
    setMeta('property', 'og:type', active.type || 'website');
    setMeta('property', 'og:url', canonicalUrl);
    setMeta('property', 'og:site_name', 'in—limbo');
    setMeta('property', 'og:image', image);
    setMeta('property', 'og:image:alt', title);
    setMeta('property', 'og:locale', `${language}_BE`);
    if (alternateLanguage) {
      setMeta('property', 'og:locale:alternate', `${alternateLanguage}_BE`);
    } else {
      removeMeta('property', 'og:locale:alternate');
    }

    const homeUrl = `${PUBLIC_SITE_URL}${getLocalizedPath('home', language)}`;
    const structuredData = {
      '@context': 'https://schema.org',
      '@graph': [
        {
          '@type': 'Organization',
          '@id': `${PUBLIC_SITE_URL}/nl#organization`,
          name: 'In Limbo',
          alternateName: 'in—limbo',
          url: homeUrl,
          logo: `${PUBLIC_SITE_URL}/favicon.png`,
          description: metaText(t('meta.description')),
          areaServed: { '@type': 'City', name: 'Brussels' },
          sameAs: [],
        },
        {
          '@type': 'WebSite',
          '@id': `${PUBLIC_SITE_URL}/nl#website`,
          name: 'In Limbo',
          url: homeUrl,
          inLanguage: language,
        },
        {
          '@type': 'WebPage',
          '@id': `${canonicalUrl}#webpage`,
          name: title,
          description,
          url: canonicalUrl,
          inLanguage: language,
          isPartOf: { '@id': `${PUBLIC_SITE_URL}/nl#website` },
        },
      ],
    };
    let script = document.head.querySelector('#localized-structured-data');
    if (!script) {
      script = document.createElement('script');
      script.setAttribute('id', 'localized-structured-data');
      script.setAttribute('type', 'application/ld+json');
      document.head.appendChild(script);
    }
    script.textContent = JSON.stringify(structuredData);
  }, [pathname, language, t, overrides]);

  return null;
}

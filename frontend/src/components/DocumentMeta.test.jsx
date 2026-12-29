import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter } from 'react-router-dom';
import i18n from 'i18next';
import { I18nextProvider, initReactI18next } from 'react-i18next';
import DocumentMeta, { DocumentMetaProvider, usePageMeta } from './DocumentMeta';

const testI18n = i18n.createInstance();
const mounted = [];

global.IS_REACT_ACT_ENVIRONMENT = true;

function PageMeta({ meta }) {
  usePageMeta(meta);
  return null;
}

async function renderAt(path, lang = 'nl', meta) {
  await testI18n.changeLanguage(lang);
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  mounted.push({ root, container });

  await act(async () => {
    root.render(
      <I18nextProvider i18n={testI18n}>
        <MemoryRouter initialEntries={[path]}>
          <DocumentMetaProvider>
            <DocumentMeta />
            {meta && <PageMeta meta={meta} />}
          </DocumentMetaProvider>
        </MemoryRouter>
      </I18nextProvider>
    );
  });
}

function metaContent(kind, key) {
  return document.head.querySelector(`meta[${kind}="${key}"]`)?.getAttribute('content');
}

function alternates() {
  return [...document.head.querySelectorAll('link[rel="alternate"]')].map((tag) => ({
    lang: tag.getAttribute('hreflang'),
    href: tag.getAttribute('href'),
  }));
}

beforeAll(async () => {
  await testI18n.use(initReactI18next).init({
    lng: 'nl',
    fallbackLng: 'nl',
    supportedLngs: ['nl', 'fr'],
    resources: {
      nl: { translation: { meta: { title: 'In Limbo NL', description: 'Beschrijving NL' } } },
      fr: { translation: { meta: { title: 'In Limbo FR', description: 'Description FR' } } },
    },
    interpolation: { escapeValue: false },
  });
});

beforeEach(() => {
  document.head.innerHTML = '';
});

afterEach(async () => {
  while (mounted.length) {
    const { root, container } = mounted.pop();
    await act(async () => root.unmount());
    container.remove();
  }
});

describe('DocumentMeta', () => {
  it('zet canonical, hreflang, Open Graph en JSON-LD voor een statische NL-route', async () => {
    await renderAt('/nl/catalogus?material=houd#resultaten');

    expect(document.head.querySelector('link[rel="canonical"]').href).toBe('https://www.inlimbo.brussels/nl/catalogus');
    expect(alternates()).toEqual([
      { lang: 'nl-BE', href: 'https://www.inlimbo.brussels/nl/catalogus' },
      { lang: 'fr-BE', href: 'https://www.inlimbo.brussels/fr/catalogue' },
      { lang: 'x-default', href: 'https://www.inlimbo.brussels/nl/catalogus' },
    ]);
    expect(metaContent('property', 'og:locale')).toBe('nl_BE');
    expect(metaContent('property', 'og:locale:alternate')).toBe('fr_BE');
    expect(metaContent('name', 'robots')).toBe('index,follow');

    const data = JSON.parse(document.head.querySelector('#localized-structured-data').textContent);
    expect(data['@graph'].find((item) => item['@type'] === 'WebPage').url).toBe('https://www.inlimbo.brussels/nl/catalogus');
    expect(data['@graph'].find((item) => item['@type'] === 'Organization').url).toBe('https://www.inlimbo.brussels/nl');
  });

  it('behoudt een dynamisch ID bij de canonieke en alternatieve URL', async () => {
    await renderAt('/fr/offre/abc123?material=houd', 'fr');

    expect(document.head.querySelector('link[rel="canonical"]').href).toBe('https://www.inlimbo.brussels/fr/offre/abc123');
    expect(alternates()).toContainEqual({ lang: 'nl-BE', href: 'https://www.inlimbo.brussels/nl/aanbieding/abc123' });
    expect(document.documentElement.lang).toBe('fr');
    expect(metaContent('property', 'og:locale')).toBe('fr_BE');
  });

  it('gebruikt meteen de gelokaliseerde canonical op een legacy URL', async () => {
    await renderAt('/catalogus', 'fr');

    expect(document.head.querySelector('link[rel="canonical"]').href).toBe('https://www.inlimbo.brussels/fr/catalogue');
  });

  it('verwijdert publieke metadata en zet noindex op functionele pagina’s', async () => {
    const stale = document.createElement('link');
    stale.setAttribute('rel', 'canonical');
    stale.setAttribute('href', 'https://www.inlimbo.brussels/nl/catalogus');
    document.head.appendChild(stale);

    await renderAt('/login');

    expect(document.head.querySelector('link[rel="canonical"]')).toBeNull();
    expect(alternates()).toEqual([]);
    expect(document.head.querySelector('#localized-structured-data')).toBeNull();
    expect(metaContent('property', 'og:url')).toBeUndefined();
    expect(metaContent('name', 'robots')).toBe('noindex,nofollow');
  });

  it('respecteert titel, afbeelding en beschikbare talen uit een detailpagina', async () => {
    await renderAt('/fr/actualites/post1', 'fr', {
      title: 'Bonjour',
      description: '<p>Une description</p>',
      image: 'https://images.example.test/post.jpg',
      type: 'article',
      availableLanguages: ['fr'],
    });

    expect(document.title).toBe('Bonjour · in—limbo');
    expect(metaContent('name', 'description')).toBe('Une description');
    expect(metaContent('property', 'og:image')).toBe('https://images.example.test/post.jpg');
    expect(metaContent('property', 'og:type')).toBe('article');
    expect(metaContent('property', 'og:locale:alternate')).toBeUndefined();
    expect(alternates()).toEqual([
      { lang: 'fr-BE', href: 'https://www.inlimbo.brussels/fr/actualites/post1' },
      { lang: 'x-default', href: 'https://www.inlimbo.brussels/fr/actualites/post1' },
    ]);
  });

  it('zet noindex wanneer de huidige taal niet beschikbaar is', async () => {
    await renderAt('/nl/nieuws/post1', 'nl', {
      title: 'Bonjour',
      availableLanguages: ['fr'],
    });

    expect(metaContent('name', 'robots')).toBe('noindex,nofollow');
    expect(document.head.querySelector('link[rel="canonical"]')).toBeNull();
    expect(alternates()).toEqual([]);
  });
});

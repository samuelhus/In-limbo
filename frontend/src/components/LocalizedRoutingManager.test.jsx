import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter, useLocation } from 'react-router-dom';
import i18n from 'i18next';
import { I18nextProvider, initReactI18next } from 'react-i18next';
import LanguageSwitcher from './LanguageSwitcher';
import LocalizedLink from './LocalizedLink';
import LocalizedRoutingManager from './LocalizedRoutingManager';
import useLocalizedNavigate from '../lib/useLocalizedNavigate';

const testI18n = i18n.createInstance();
const mounted = [];

global.IS_REACT_ACT_ENVIRONMENT = true;

function LocationDisplay() {
  const location = useLocation();
  return <output data-testid="location">{`${location.pathname}${location.search}${location.hash}`}</output>;
}

function NavigationButton() {
  const navigate = useLocalizedNavigate();
  return (
    <button type="button" data-testid="navigate-catalogus" onClick={() => navigate('/catalogus?material=houd#resultaten')}>
      Catalogus
    </button>
  );
}

async function renderAt(path, lang = 'nl') {
  await testI18n.changeLanguage(lang);
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  mounted.push({ root, container });

  await act(async () => {
    root.render(
      <I18nextProvider i18n={testI18n}>
        <MemoryRouter initialEntries={[path]}>
          <LocalizedLink to="/catalogus?material=houd#resultaten" data-testid="catalog-link">Catalogus</LocalizedLink>
          <LocalizedLink to="/login" data-testid="login-link">Login</LocalizedLink>
          <NavigationButton />
          <LanguageSwitcher />
          <LocalizedRoutingManager>
            <LocationDisplay />
          </LocalizedRoutingManager>
        </MemoryRouter>
      </I18nextProvider>
    );
  });

  return container;
}

function currentPath(container) {
  return container.querySelector('[data-testid="location"]')?.textContent;
}

async function clickLanguage(container, lang) {
  const button = container.querySelector(`[data-testid="lang-switch-${lang}"]`);
  await act(async () => {
    button.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  });
}

beforeAll(async () => {
  await testI18n.use(initReactI18next).init({
    lng: 'nl',
    fallbackLng: 'nl',
    supportedLngs: ['nl', 'fr'],
    resources: {
      nl: { translation: {} },
      fr: { translation: {} },
    },
    interpolation: { escapeValue: false },
  });
});

afterEach(async () => {
  while (mounted.length) {
    const { root, container } = mounted.pop();
    await act(async () => root.unmount());
    container.remove();
  }
});

describe('LocalizedRoutingManager', () => {
  it('redirect de root naar de taalprefix', async () => {
    const container = await renderAt('/', 'fr');

    expect(currentPath(container)).toBe('/fr');
    expect(testI18n.language).toBe('fr');
  });

  it('redirect een legacy URL met behoud van querystring en hash', async () => {
    const container = await renderAt('/catalogus?material=houd#resultaten', 'fr');

    expect(currentPath(container)).toBe('/fr/catalogue?material=houd#resultaten');
    expect(testI18n.language).toBe('fr');
  });

  it('redirect een legacy dynamische URL met behoud van het ID', async () => {
    const container = await renderAt('/aanbieding/abc123', 'fr');

    expect(currentPath(container)).toBe('/fr/offre/abc123');
    expect(testI18n.language).toBe('fr');
  });

  it('zet de i18next-taal volgens de URL-prefix', async () => {
    const container = await renderAt('/nl/catalogus', 'fr');

    expect(currentPath(container)).toBe('/nl/catalogus');
    expect(testI18n.language).toBe('nl');
  });

  it('wisselt via de taalknop naar het equivalente pad met querystring en hash', async () => {
    const container = await renderAt('/nl/catalogus?material=houd#resultaten', 'nl');

    await clickLanguage(container, 'fr');

    expect(currentPath(container)).toBe('/fr/catalogue?material=houd#resultaten');
    expect(testI18n.language).toBe('fr');
  });

  it('wisselt van taal op een dynamische URL zonder ID, querystring of hash te verliezen', async () => {
    const container = await renderAt('/nl/aanbieding/abc123?material=houd#details', 'nl');

    await clickLanguage(container, 'fr');

    expect(currentPath(container)).toBe('/fr/offre/abc123?material=houd#details');
    expect(testI18n.language).toBe('fr');
  });

  it('wisselt terug naar de Nederlandse slug', async () => {
    const container = await renderAt('/fr/a-propos', 'fr');

    await clickLanguage(container, 'nl');

    expect(currentPath(container)).toBe('/nl/over-ons');
    expect(testI18n.language).toBe('nl');
  });

  it('laat functionele paden bij een taalwissel ongewijzigd', async () => {
    const container = await renderAt('/login', 'nl');

    await clickLanguage(container, 'fr');

    expect(currentPath(container)).toBe('/login');
    expect(testI18n.language).toBe('fr');
  });

  it('leidt het functionele nieuwe-aanbiedingformulier niet om', async () => {
    const container = await renderAt('/aanbieding/nieuw', 'fr');

    expect(currentPath(container)).toBe('/aanbieding/nieuw');
    await clickLanguage(container, 'nl');
    expect(currentPath(container)).toBe('/aanbieding/nieuw');
    expect(testI18n.language).toBe('nl');
  });

  it('localiseert links en programmatische navigatie', async () => {
    const container = await renderAt('/nl', 'nl');
    const catalogLink = container.querySelector('[data-testid="catalog-link"]');
    const loginLink = container.querySelector('[data-testid="login-link"]');

    expect(catalogLink.getAttribute('href')).toBe('/nl/catalogus?material=houd#resultaten');
    expect(loginLink.getAttribute('href')).toBe('/login');

    await act(async () => {
      container.querySelector('[data-testid="navigate-catalogus"]').dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    expect(currentPath(container)).toBe('/nl/catalogus?material=houd#resultaten');

    await clickLanguage(container, 'fr');
    expect(currentPath(container)).toBe('/fr/catalogue?material=houd#resultaten');
    expect(catalogLink.getAttribute('href')).toBe('/fr/catalogue?material=houd#resultaten');
  });
});

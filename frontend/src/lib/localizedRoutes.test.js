import {
  fillRouteTemplate,
  getAlternatePath,
  getLocalizedPath,
  getLegacyRedirect,
  getPathLanguage,
  getRoutingAction,
  localizePath,
  matchRouteTemplate,
  normalizeLanguage,
} from './localizedRoutes';

describe('localizedRoutes', () => {
  it('herkent de taal uit een URL-prefix', () => {
    expect(getPathLanguage('/nl')).toBe('nl');
    expect(getPathLanguage('/nl/catalogus')).toBe('nl');
    expect(getPathLanguage('/fr')).toBe('fr');
    expect(getPathLanguage('/fr/catalogue')).toBe('fr');
    expect(getPathLanguage('/catalogus')).toBeNull();
  });

  it('normaliseert taalcodes en valt terug op Nederlands', () => {
    expect(normalizeLanguage('fr-BE')).toBe('fr');
    expect(normalizeLanguage('nl-BE')).toBe('nl');
    expect(normalizeLanguage('de')).toBe('nl');
    expect(normalizeLanguage(undefined)).toBe('nl');
  });

  it('genereert Nederlandse en Franse paden voor statische routes', () => {
    expect(getLocalizedPath('overOns', 'nl')).toBe('/nl/over-ons');
    expect(getLocalizedPath('overOns', 'fr')).toBe('/fr/a-propos');
    expect(getLocalizedPath('vrijeBijdrage', 'fr')).toBe('/fr/prix-libre');
    expect(getLocalizedPath('catalogus', 'de')).toBe('/nl/catalogus');
  });

  it('vindt het equivalente pad vanuit legacy en gelokaliseerde URL’s', () => {
    expect(getAlternatePath('/over-ons', 'fr')).toBe('/fr/a-propos');
    expect(getAlternatePath('/nl/over-ons', 'fr')).toBe('/fr/a-propos');
    expect(getAlternatePath('/fr/a-propos', 'nl')).toBe('/nl/over-ons');
    expect(getAlternatePath('/login', 'fr')).toBeNull();
  });

  it('redirect alleen legacy paden', () => {
    expect(getLegacyRedirect('/catalogus', 'fr')).toBe('/fr/catalogue');
    expect(getLegacyRedirect('/nl/catalogus', 'fr')).toBeNull();
    expect(getLegacyRedirect('/fr/catalogue', 'nl')).toBeNull();
  });

  it('bepaalt taal- en redirectacties voor de routingmanager', () => {
    expect(getRoutingAction('/fr/catalogue', 'nl')).toEqual({ type: 'language', lang: 'fr' });
    expect(getRoutingAction('/nl/catalogus', 'nl')).toBeNull();
    expect(getRoutingAction('/catalogus', 'fr')).toEqual({ type: 'redirect', to: '/fr/catalogue' });
    expect(getRoutingAction('/login', 'fr')).toBeNull();
  });

  it('ondersteunt dynamische routeparameters zonder ID’s te wijzigen', () => {
    expect(matchRouteTemplate('/nl/aanbieding/:id', '/nl/aanbieding/abc%20123')).toEqual({ id: 'abc 123' });
    expect(fillRouteTemplate('/fr/offre/:id', { id: 'abc 123' })).toBe('/fr/offre/abc%20123');
    expect(matchRouteTemplate('/nl/aanbieding/:id', '/nl/aanbieding')).toBeNull();
  });

  it('localiseert links en behoudt querystring en hash', () => {
    expect(localizePath('/catalogus?material=houd#resultaten', 'fr')).toBe('/fr/catalogue?material=houd#resultaten');
    expect(localizePath('/over-ons/', 'fr')).toBe('/fr/a-propos');
    expect(localizePath('/login', 'fr')).toBe('/login');
    expect(localizePath('https://example.com/catalogus', 'fr')).toBe('https://example.com/catalogus');
    expect(localizePath('#resultaten', 'fr')).toBe('#resultaten');
  });
});

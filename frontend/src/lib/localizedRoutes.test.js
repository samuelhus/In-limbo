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

  it('genereert Nederlandse en Franse paden voor dynamische publieke routes', () => {
    expect(getLocalizedPath('nieuwsDetail', 'fr', { id: 'nieuws-1' })).toBe('/fr/actualites/nieuws-1');
    expect(getLocalizedPath('inspiratieDetail', 'nl', { id: 'inspiratie-1' })).toBe('/nl/inspiratie/inspiratie-1');
    expect(getLocalizedPath('listingDetail', 'fr', { id: 'abc123' })).toBe('/fr/offre/abc123');
    expect(getLocalizedPath('organisationDetail', 'nl', { id: 'org-1' })).toBe('/nl/organisaties/org-1');
    expect(getLocalizedPath('game', 'fr')).toBe('/fr/jeu');
  });

  it('vindt het equivalente pad vanuit legacy en gelokaliseerde URL’s', () => {
    expect(getAlternatePath('/over-ons', 'fr')).toBe('/fr/a-propos');
    expect(getAlternatePath('/nl/over-ons', 'fr')).toBe('/fr/a-propos');
    expect(getAlternatePath('/fr/a-propos', 'nl')).toBe('/nl/over-ons');
    expect(getAlternatePath('/nl/aanbieding/abc123', 'fr')).toBe('/fr/offre/abc123');
    expect(getAlternatePath('/fr/organisations/org-1', 'nl')).toBe('/nl/organisaties/org-1');
    expect(getAlternatePath('/nl/nieuws/nieuws-1', 'fr')).toBe('/fr/actualites/nieuws-1');
    expect(getAlternatePath('/fr/inspiration/inspiratie-1', 'nl')).toBe('/nl/inspiratie/inspiratie-1');
    expect(getAlternatePath('/nl/spel', 'fr')).toBe('/fr/jeu');
    expect(getAlternatePath('/login', 'fr')).toBeNull();
  });

  it('redirect alleen legacy paden', () => {
    expect(getLegacyRedirect('/catalogus', 'fr')).toBe('/fr/catalogue');
    expect(getLegacyRedirect('/aanbieding/abc123', 'fr')).toBe('/fr/offre/abc123');
    expect(getLegacyRedirect('/organisaties/org-1', 'fr')).toBe('/fr/organisations/org-1');
    expect(getLegacyRedirect('/spel', 'fr')).toBe('/fr/jeu');
    expect(getLegacyRedirect('/nl/catalogus', 'fr')).toBeNull();
    expect(getLegacyRedirect('/fr/catalogue', 'nl')).toBeNull();
  });

  it('laat functionele aanbiedingpaden buiten de dynamische detailroute', () => {
    expect(getLegacyRedirect('/aanbieding/nieuw', 'fr')).toBeNull();
    expect(getAlternatePath('/aanbieding/nieuw', 'fr')).toBeNull();
    expect(getAlternatePath('/aanbieding/abc123/bewerken', 'fr')).toBeNull();
    expect(localizePath('/aanbieding/nieuw', 'fr')).toBe('/aanbieding/nieuw');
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

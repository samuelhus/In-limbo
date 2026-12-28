export const LOCALIZED_ROUTES = [
  { key: 'home', nl: '/nl', fr: '/fr', legacy: '/' },
  { key: 'overOns', nl: '/nl/over-ons', fr: '/fr/a-propos', legacy: '/over-ons' },
  { key: 'partners', nl: '/nl/partners', fr: '/fr/partenaires', legacy: '/partners' },
  { key: 'contact', nl: '/nl/contact', fr: '/fr/contact', legacy: '/contact' },
  { key: 'praktischeInfo', nl: '/nl/praktische-info', fr: '/fr/infos-pratiques', legacy: '/praktische-info' },
  { key: 'vrijeBijdrage', nl: '/nl/vrije-bijdrage', fr: '/fr/prix-libre', legacy: '/vrije-bijdrage' },
  { key: 'nieuws', nl: '/nl/nieuws', fr: '/fr/actualites', legacy: '/nieuws' },
  { key: 'nieuwsDetail', nl: '/nl/nieuws/:id', fr: '/fr/actualites/:id', legacy: '/nieuws/:id' },
  { key: 'inspiratie', nl: '/nl/inspiratie', fr: '/fr/inspiration', legacy: '/inspiratie' },
  { key: 'inspiratieDetail', nl: '/nl/inspiratie/:id', fr: '/fr/inspiration/:id', legacy: '/inspiratie/:id' },
  { key: 'impactMethodologie', nl: '/nl/impact-methodologie', fr: '/fr/methodologie-impact', legacy: '/impact-methodologie' },
  { key: 'catalogus', nl: '/nl/catalogus', fr: '/fr/catalogue', legacy: '/catalogus' },
  { key: 'listingDetail', nl: '/nl/aanbieding/:id', fr: '/fr/offre/:id', legacy: '/aanbieding/:id', legacyExclude: ['/aanbieding/nieuw'] },
  { key: 'organisationDetail', nl: '/nl/organisaties/:id', fr: '/fr/organisations/:id', legacy: '/organisaties/:id' },
  { key: 'game', nl: '/nl/spel', fr: '/fr/jeu', legacy: '/spel' },
  { key: 'voorwaarden', nl: '/nl/voorwaarden', fr: '/fr/conditions', legacy: '/voorwaarden' },
  { key: 'privacy', nl: '/nl/privacy', fr: '/fr/confidentialite', legacy: '/privacy' },
];

export function normalizeLanguage(lang) {
  return typeof lang === 'string' && lang.toLowerCase().startsWith('fr') ? 'fr' : 'nl';
}

function normalizePathname(pathname) {
  if (!pathname) return '/';
  return pathname.replace(/\/+$/, '') || '/';
}

function pathSegments(pathname) {
  return normalizePathname(pathname).split('/').filter(Boolean);
}

export function getPathLanguage(pathname) {
  const normalized = normalizePathname(pathname);
  if (normalized === '/fr' || normalized.startsWith('/fr/')) return 'fr';
  if (normalized === '/nl' || normalized.startsWith('/nl/')) return 'nl';
  return null;
}

export function matchRouteTemplate(template, pathname) {
  const templateSegments = pathSegments(template);
  const pathnameSegments = pathSegments(pathname);
  if (templateSegments.length !== pathnameSegments.length) return null;

  const params = {};
  for (let index = 0; index < templateSegments.length; index += 1) {
    const templateSegment = templateSegments[index];
    const pathnameSegment = pathnameSegments[index];
    if (templateSegment.startsWith(':')) {
      try {
        params[templateSegment.slice(1)] = decodeURIComponent(pathnameSegment);
      } catch {
        return null;
      }
    } else if (templateSegment !== pathnameSegment) {
      return null;
    }
  }
  return params;
}

export function fillRouteTemplate(template, params = {}) {
  const segments = pathSegments(template).map((segment) => {
    if (!segment.startsWith(':')) return segment;
    const key = segment.slice(1);
    const value = params[key];
    if (value === undefined || value === null || value === '') {
      throw new Error(`Ontbrekende parameter "${key}" voor route "${template}"`);
    }
    return encodeURIComponent(String(value));
  });
  return `/${segments.join('/')}`;
}

export function findLocalizedRoute(pathname) {
  const normalizedPathname = normalizePathname(pathname);
  for (const route of LOCALIZED_ROUTES) {
    for (const source of ['nl', 'fr', 'legacy']) {
      if (!route[source]) continue;
      if (source === 'legacy' && route.legacyExclude?.includes(normalizedPathname)) continue;
      const params = matchRouteTemplate(route[source], pathname);
      if (params) return { route, params, source };
    }
  }
  return null;
}

export function getLocalizedPath(routeKey, lang, params = {}) {
  const route = LOCALIZED_ROUTES.find((item) => item.key === routeKey);
  if (!route) throw new Error(`Onbekende gelokaliseerde route "${routeKey}"`);
  return fillRouteTemplate(route[normalizeLanguage(lang)], params);
}

export function getAlternatePath(pathname, targetLang) {
  const match = findLocalizedRoute(pathname);
  if (!match) return null;
  return fillRouteTemplate(match.route[normalizeLanguage(targetLang)], match.params);
}

export function getLegacyRedirect(pathname, lang) {
  const match = findLocalizedRoute(pathname);
  if (!match || match.source !== 'legacy') return null;
  return fillRouteTemplate(match.route[normalizeLanguage(lang)], match.params);
}

export function getRoutingAction(pathname, currentLang) {
  const pathLanguage = getPathLanguage(pathname);
  const language = normalizeLanguage(currentLang);
  if (pathLanguage) {
    return pathLanguage === language ? null : { type: 'language', lang: pathLanguage };
  }

  const redirect = getLegacyRedirect(pathname, language);
  return redirect ? { type: 'redirect', to: redirect } : null;
}

export function localizePath(to, lang) {
  if (typeof to !== 'string' || !to || to.startsWith('//') || /^[a-z][a-z0-9+.-]*:/i.test(to)) {
    return to;
  }

  const suffixIndex = to.search(/[?#]/);
  const pathname = suffixIndex === -1 ? to : to.slice(0, suffixIndex);
  const suffix = suffixIndex === -1 ? '' : to.slice(suffixIndex);
  if (!pathname) return to;

  const localizedPath = getAlternatePath(pathname, lang);
  return localizedPath ? `${localizedPath}${suffix}` : to;
}

const CONTRIBUTION_PATHS = {
  nl: '/vrije-bijdrage',
  fr: '/prix-libre',
};

export function getContributionPath(lang) {
  return CONTRIBUTION_PATHS[lang === 'fr' ? 'fr' : 'nl'];
}

export function getContributionRedirect(pathname, lang) {
  const targetPath = getContributionPath(lang);
  return pathname === targetPath ? null : targetPath;
}

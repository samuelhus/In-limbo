import React from 'react';
import { Link, NavLink } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { localizePath, normalizeLanguage } from '../lib/localizedRoutes';

function useLocalizedTarget(to) {
  const { i18n } = useTranslation();
  const lang = normalizeLanguage(i18n.resolvedLanguage || i18n.language);
  return localizePath(to, lang);
}

export default function LocalizedLink({ to, ...props }) {
  const target = useLocalizedTarget(to);
  return <Link to={target} {...props} />;
}

export function LocalizedNavLink({ to, ...props }) {
  const target = useLocalizedTarget(to);
  return <NavLink to={target} {...props} />;
}

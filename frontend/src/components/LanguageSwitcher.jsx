import React from 'react';
import { useTranslation } from 'react-i18next';
import { useLocation, useNavigate } from 'react-router-dom';
import { getAlternatePath } from '../lib/localizedRoutes';

export default function LanguageSwitcher({ className = '' }) {
  const { i18n } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();
  const current = (i18n.resolvedLanguage || i18n.language || 'nl').slice(0, 2);

  const setLang = (lng) => {
    if (lng === current) return;
    const alternatePath = getAlternatePath(location.pathname, lng);
    if (alternatePath) {
      navigate(`${alternatePath}${location.search}${location.hash}`);
      return;
    }
    i18n.changeLanguage(lng);
  };

  const btn = (lng, label) => (
    <button
      key={lng}
      onClick={() => setLang(lng)}
      data-testid={`lang-switch-${lng}`}
      aria-pressed={current === lng}
      className={`text-xs uppercase tracking-widest transition-colors ${
        current === lng ? 'text-foreground font-semibold' : 'text-muted-foreground hover:text-foreground'
      }`}
    >
      {label}
    </button>
  );

  return (
    <div
      className={`inline-flex items-center gap-1.5 ${className}`}
      data-testid="language-switcher"
    >
      {btn('nl', 'NL')}
      <span className="text-muted-foreground/50">·</span>
      {btn('fr', 'FR')}
    </div>
  );
}

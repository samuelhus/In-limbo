import { useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { localizePath, normalizeLanguage } from '@/lib/localizedRoutes';

export default function useLocalizedNavigate() {
  const navigate = useNavigate();
  const { i18n } = useTranslation();
  const lang = normalizeLanguage(i18n.resolvedLanguage || i18n.language);

  return useCallback((to, options) => {
    navigate(localizePath(to, lang), options);
  }, [navigate, lang]);
}

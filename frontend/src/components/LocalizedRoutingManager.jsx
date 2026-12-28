import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { getRoutingAction, normalizeLanguage } from '../lib/localizedRoutes';

export default function LocalizedRoutingManager({ children }) {
  const { i18n } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();
  const currentLang = normalizeLanguage(i18n.resolvedLanguage || i18n.language);
  const action = React.useMemo(
    () => getRoutingAction(location.pathname, currentLang),
    [location.pathname, currentLang]
  );

  React.useEffect(() => {
    if (!action) return;
    if (action.type === 'language') {
      i18n.changeLanguage(action.lang);
      return;
    }
    navigate(`${action.to}${location.search}${location.hash}`, { replace: true });
  }, [action, i18n, navigate, location.search, location.hash]);

  if (action) return null;
  return <>{children}</>;
}

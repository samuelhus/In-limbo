import React from 'react';
import { useLocation } from 'react-router-dom';
import useNavigate from '@/lib/useLocalizedNavigate';
import { useTranslation } from 'react-i18next';
import { useKiosk } from '@/contexts/KioskContext';

// Zwevende knoppen in kiosk-modus (PRD §5/§6.2) — enkel zichtbaar wanneer
// kiosk-modus actief is en de bezoeker niet al op /kiosk zelf staat:
// "← Terug" (één pagina terug, handig in fullscreen waar de browserpijl
// verdwenen is) en "← Terug naar start" (met bevestiging). position: fixed,
// dus los van de paginalayout (geen herschikking van bestaande content) —
// voldoet aan "geen impact op reguliere bezoekers".
export default function KioskReturnButton() {
  const { t } = useTranslation();
  const kiosk = useKiosk();
  const navigate = useNavigate();
  const { pathname } = useLocation();

  if (!kiosk?.kioskActive || pathname === '/kiosk') return null;

  const handleBack = () => {
    navigate(-1);
  };

  const handleClick = () => {
    if (!window.confirm(t('kiosk.return_confirm'))) return;
    kiosk.resetToStart();
  };

  return (
    <>
      <div className="fixed top-6 left-6 z-[90]" data-testid="kiosk-back-wrap">
        <button
          type="button"
          onClick={handleBack}
          className="btn-secondary shadow-lg"
          data-testid="kiosk-back-btn"
        >
          {t('kiosk.back_btn')}
        </button>
      </div>
      <div className="fixed bottom-6 right-6 z-[90]" data-testid="kiosk-return-wrap">
        <button
          type="button"
          onClick={handleClick}
          className="btn-primary shadow-lg"
          data-testid="kiosk-return-btn"
        >
          {t('kiosk.return_btn')}
        </button>
      </div>
    </>
  );
}

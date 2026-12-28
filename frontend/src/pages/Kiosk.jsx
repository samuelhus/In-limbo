import React, { useEffect, useState } from 'react';
import Link from '@/components/LocalizedLink';
import { useTranslation } from 'react-i18next';
import { useKiosk } from '@/contexts/KioskContext';
import { useAuth } from '@/contexts/AuthContext';
import { api, formatApiError } from '@/lib/api';
import PasswordInput from '@/components/PasswordInput';
import KioskMessageBanner from '@/components/kiosk/KioskMessageBanner';

const TILES = [
  { key: 'checkout', to: '/checkout' },
  { key: 'catalogus', to: '/catalogus' },
  { key: 'spel', to: '/spel' },
  { key: 'inspiratie', to: '/inspiratie' },
];

const AUTH_REFRESH_MS = 15 * 60 * 1000;

export default function Kiosk() {
  const { t } = useTranslation();
  const kiosk = useKiosk();
  const auth = useAuth();
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const activateKiosk = kiosk?.activateKiosk;

  useEffect(() => {
    activateKiosk?.();
  }, [activateKiosk]);

  const authChecking = auth.user === null;
  const kioskAuthenticated = auth.user?.role === 'kiosk';
  const refreshAuth = auth.refresh;

  useEffect(() => {
    if (!kioskAuthenticated) return undefined;
    refreshAuth();
    const interval = setInterval(refreshAuth, AUTH_REFRESH_MS);
    return () => clearInterval(interval);
  }, [kioskAuthenticated, refreshAuth]);

  const onSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      await api.post('/auth/kiosk-login', { password });
      setPassword('');
      const user = await auth.refresh();
      if (user?.role !== 'kiosk') {
        setError(t('kiosk.login_error'));
      }
    } catch (err) {
      setError(err.response?.status === 401 ? t('kiosk.login_error') : formatApiError(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-background" data-testid="kiosk-page">
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-16">
        {authChecking ? (
          <p className="text-center text-muted-foreground">{t('common.loading')}</p>
        ) : !kioskAuthenticated ? (
          <form onSubmit={onSubmit} className="mx-auto max-w-md space-y-5" data-testid="kiosk-login-form">
            <div>
              <p className="overline mb-4">{t('kiosk.login_overline')}</p>
              <h1 className="text-4xl font-bold tracking-tight mb-4">{t('kiosk.login_title')}</h1>
              <p className="text-muted-foreground">{t('kiosk.login_description')}</p>
            </div>
            <div>
              <label className="label-overline" htmlFor="kiosk-password">
                {t('kiosk.password_label')}
              </label>
              <PasswordInput
                id="kiosk-password"
                required
                autoFocus
                autoComplete="off"
                value={password}
                onChange={(event) => {
                  setPassword(event.target.value);
                  setError('');
                }}
                className="input-flat"
                data-testid="kiosk-password-input"
              />
            </div>
            {error && (
              <p
                role="alert"
                className="text-sm bg-destructive/10 border border-destructive/40 text-destructive px-3 py-2"
                data-testid="kiosk-login-error"
              >
                {error}
              </p>
            )}
            <button
              type="submit"
              disabled={loading || !password}
              className="btn-primary w-full"
              data-testid="kiosk-login-submit"
            >
              {loading ? t('common.saving') : t('kiosk.login_button')}
            </button>
          </form>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            {TILES.map((tile) => (
              <Link
                key={tile.key}
                to={tile.to}
                className="border border-border bg-surface px-6 py-10 text-center transition-all duration-200 hover:border-foreground hover:-translate-y-1"
                data-testid={`kiosk-tile-${tile.key}`}
              >
                <span className="text-2xl font-bold tracking-tight">{t(`kiosk.tiles.${tile.key}`)}</span>
              </Link>
            ))}
          </div>
        )}

        <KioskMessageBanner />
        {kioskAuthenticated && <KioskDisableAction />}
      </div>
    </div>
  );
}

function KioskDisableAction() {
  const { t } = useTranslation();
  const kiosk = useKiosk();

  const handleDisable = () => {
    if (!window.confirm(t('kiosk.disable_confirm'))) return;
    kiosk?.deactivateKiosk();
  };

  return (
    <div className="text-center mt-16">
      <button
        type="button"
        onClick={handleDisable}
        className="text-muted-foreground hover:text-foreground text-xs tracking-widest"
        aria-label={t('kiosk.disable_btn_label')}
        data-testid="kiosk-disable-btn"
      >
        •••
      </button>
    </div>
  );
}

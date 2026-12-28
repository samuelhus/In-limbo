import React, { useState, useEffect } from 'react';
import Link from '@/components/LocalizedLink';
import useNavigate from '@/lib/useLocalizedNavigate';
import { useTranslation } from 'react-i18next';
import { useAuth } from '@/contexts/AuthContext';
import { api, formatApiError } from '@/lib/api';
import InfoHint from '@/components/InfoHint';
import PasswordInput from '@/components/PasswordInput';

const ORG_CATEGORY_KEYS = [
  'beeldende_kunsten', 'jeugdwerk', 'podiumkunsten', 'noodopvang',
  'sociaal_werk', 'sport', 'educatie', 'ander',
];

function StepIndicator({ step, max }) {
  return (
    <div className="flex items-center gap-2 mb-10" data-testid="register-step-indicator">
      {Array.from({ length: max }).map((_, i) => (
        <div
          key={i}
          className={`h-px flex-1 transition-all ${
            i + 1 <= step ? 'bg-foreground h-0.5' : 'bg-border'
          }`}
        />
      ))}
      <span className="overline ml-3">{step} / {max}</span>
    </div>
  );
}

export default function Register() {
  const { registerNewOrg, registerExistingOrg } = useAuth();
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [step, setStep] = useState(1);
  const [path, setPath] = useState(null);
  const [terms, setTerms] = useState(false);
  const [newsletter, setNewsletter] = useState(true);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const [user, setUser] = useState({
    firstName: '', lastName: '', email: '', phone: '', password: '',
  });
  const [org, setOrg] = useState({
    orgName: '', orgDescription: '',
    orgCategories: ['beeldende_kunsten'],
    orgAddress: '', orgWebsite: '', orgVisibleOnPartnerPage: true,
  });
  const [orgQuery, setOrgQuery] = useState('');
  const [orgResults, setOrgResults] = useState([]);
  const [selectedOrgId, setSelectedOrgId] = useState(null);
  const [similarOrgs, setSimilarOrgs] = useState([]);

  useEffect(() => {
    if (path !== 'new') return;
    if (org.orgName.trim().length < 3) { setSimilarOrgs([]); return; }
    let cancel = false;
    const timer = setTimeout(async () => {
      try {
        const { data } = await api.get('/organisations/check-similar', { params: { name: org.orgName.trim() } });
        if (!cancel) setSimilarOrgs(data.matches || []);
      } catch {/* ignore, dit is enkel een hulpvaardige waarschuwing */}
    }, 400);
    return () => { cancel = true; clearTimeout(timer); };
  }, [org.orgName, path]);

  useEffect(() => {
    if (path !== 'existing') return;
    if (orgQuery.length < 2) { setOrgResults([]); return; }
    let cancel = false;
    const timer = setTimeout(async () => {
      try {
        const { data } = await api.get('/organisations/search', { params: { q: orgQuery } });
        if (!cancel) setOrgResults(data);
      } catch {/* ignore */}
    }, 250);
    return () => { cancel = true; clearTimeout(timer); };
  }, [orgQuery, path]);

  const next = () => setStep((s) => s + 1);
  const back = () => setStep((s) => Math.max(1, s - 1));

  // Stapwissel in de wizard: terug naar de bovenkant, zodat de stapindicator
  // en de titel van de nieuwe stap zichtbaar zijn (de pagina blijft anders
  // op de hoogte van de "Volgende"-knop staan).
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [step]);

  const submit = async () => {
    setError('');
    setSubmitting(true);
    let res;
    if (path === 'new') {
      res = await registerNewOrg({ ...user, ...org, acceptedTerms: true });
    } else {
      res = await registerExistingOrg({ ...user, organisationId: selectedOrgId, acceptedTerms: true });
    }
    setSubmitting(false);
    if (!res.ok) { setError(res.error); return; }
    if (newsletter && user.email) {
      try { await api.post('/newsletter/subscribe', { email: user.email }); } catch (_) {}
    }
    navigate('/wachtkamer');
  };

  const canNextStep1 = terms;
  const canNextStep2 = path !== null;
  const canUser = user.firstName && user.lastName && user.email && user.password.length >= 8;
  const canOrg = org.orgName && org.orgDescription && org.orgCategories.length > 0;
  const canSubmit = path === 'new'
    ? canOrg && canUser
    : !!selectedOrgId;

  return (
    <div className="max-w-2xl mx-auto px-4 py-16" data-testid="register-page">
      <p className="overline mb-4">{t('auth.register_title')}</p>
      <h1 className="text-4xl font-bold tracking-tight mb-10">
        {t('nav.join_member')} in—limbo.
      </h1>

      <StepIndicator step={step} max={4} />

      {/* STEP 1: Terms */}
      {step === 1 && (
        <section className="space-y-6" data-testid="register-step-1">
          <h2 className="text-2xl font-semibold">{t('register.terms_title')}</h2>
          <div className="border-t border-border pt-6 space-y-3 text-sm text-foreground/80 leading-relaxed">
            <p>{t('register.terms_intro')}</p>
            <ul className="list-disc pl-5 space-y-2">
              <li>{t('register.terms_1')}</li>
              <li>{t('register.terms_2')}</li>
              <li>{t('register.terms_3')}</li>
              <li>{t('register.terms_4')}</li>
            </ul>
          </div>
          <label className="flex items-start gap-3 cursor-pointer" data-testid="register-terms-label">
            <input
              type="checkbox"
              checked={terms}
              onChange={(e) => setTerms(e.target.checked)}
              data-testid="register-terms-checkbox"
              className="mt-1"
            />
            <span className="text-sm">{t('register.terms_accept')}</span>
          </label>
          <label className="flex items-start gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={newsletter}
              onChange={(e) => setNewsletter(e.target.checked)}
              className="mt-1"
            />
            <span className="text-sm">{t('auth.newsletter_checkbox')}</span>
          </label>
          <div className="flex justify-between">
            <Link to="/" className="btn-ghost" data-testid="register-cancel">← {t('common.cancel')}</Link>
            <button onClick={next} disabled={!canNextStep1} className="btn-primary" data-testid="register-step1-next">
              {t('common.volgende')}
            </button>
          </div>
        </section>
      )}

      {/* STEP 2: Choose path */}
      {step === 2 && (
        <section className="space-y-6" data-testid="register-step-2">
          <h2 className="text-2xl font-semibold">{t('register.path_title')}</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <button
              onClick={() => setPath('new')}
              data-testid="register-path-new"
              className={`text-left p-6 border transition-all hover:-translate-y-0.5 ${
                path === 'new' ? 'border-foreground bg-foreground text-background' : 'border-border bg-surface'
              }`}
            >
              <p className="overline mb-3">{t('register.option_a')}</p>
              <p className="text-lg font-medium">{t('register.new_org')}</p>
              <p className={`mt-2 text-sm ${path === 'new' ? 'text-background/80' : 'text-muted-foreground'}`}>
                {t('register.new_org_desc')}
              </p>
            </button>
            <button
              onClick={() => setPath('existing')}
              data-testid="register-path-existing"
              className={`text-left p-6 border transition-all hover:-translate-y-0.5 ${
                path === 'existing' ? 'border-foreground bg-foreground text-background' : 'border-border bg-surface'
              }`}
            >
              <p className="overline mb-3">{t('register.option_b')}</p>
              <p className="text-lg font-medium">{t('register.existing_org')}</p>
              <p className={`mt-2 text-sm ${path === 'existing' ? 'text-background/80' : 'text-muted-foreground'}`}>
                {t('register.existing_org_desc')}
              </p>
            </button>
          </div>
          <div className="flex justify-between">
            <button onClick={back} className="btn-ghost" data-testid="register-step2-back">← {t('common.terug')}</button>
            <button onClick={next} disabled={!canNextStep2} className="btn-primary" data-testid="register-step2-next">
              {t('common.volgende')}
            </button>
          </div>
        </section>
      )}

      {/* STEP 3 (bestaande org) of STEP 4 (nieuwe org): persoonlijke gegevens */}
      {step === (path === 'new' ? 4 : 3) && (
        <section className="space-y-6" data-testid="register-step-3">
          <h2 className="text-2xl font-semibold">{t('register.personal_title')}</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="label-overline" htmlFor="register-firstname">{t('register.firstname')}</label>
              <input id="register-firstname" className="input-flat" data-testid="register-firstname" value={user.firstName}
                onChange={(e) => setUser({...user, firstName: e.target.value})} />
            </div>
            <div>
              <label className="label-overline" htmlFor="register-lastname">{t('register.lastname')}</label>
              <input id="register-lastname" className="input-flat" data-testid="register-lastname" value={user.lastName}
                onChange={(e) => setUser({...user, lastName: e.target.value})} />
            </div>
          </div>
          <div>
            <label className="label-overline" htmlFor="register-email">
              {t('register.email')}
              <InfoHint text={t('register.contact_hint')} testId="register-email-hint" />
            </label>
            <input id="register-email" type="email" className="input-flat" data-testid="register-email" value={user.email}
              onChange={(e) => setUser({...user, email: e.target.value})} />
          </div>
          <div>
            <label className="label-overline" htmlFor="register-phone">
              {t('register.phone')} <span className="text-muted-foreground normal-case">({t('common.optioneel')})</span>
              <InfoHint text={t('register.contact_hint')} testId="register-phone-hint" />
            </label>
            <input id="register-phone" className="input-flat" data-testid="register-phone" value={user.phone}
              onChange={(e) => setUser({...user, phone: e.target.value})} />
          </div>
          <div>
            <label className="label-overline" htmlFor="register-password">{t('register.password')} <span className="text-muted-foreground normal-case">({t('register.password_hint')})</span></label>
            <PasswordInput id="register-password" className="input-flat" data-testid="register-password" value={user.password}
              onChange={(e) => setUser({...user, password: e.target.value})} />
          </div>
          {error && path === 'new' && (
            <p data-testid="register-error" className="text-sm text-destructive bg-destructive/10 border border-destructive/40 px-3 py-2">{error}</p>
          )}
          <div className="flex justify-between">
            <button onClick={back} className="btn-ghost" data-testid={path === 'new' ? 'register-step4-back' : 'register-step3-back'}>← {t('common.terug')}</button>
            {path === 'existing' ? (
              <button onClick={next} disabled={!canUser} className="btn-primary" data-testid="register-step3-next">
                {t('common.volgende')}
              </button>
            ) : (
              <button onClick={submit} disabled={!canSubmit || submitting} className="btn-primary" data-testid="register-submit">
                {submitting ? t('register.submitting') : t('register.submit')}
              </button>
            )}
          </div>
        </section>
      )}

      {/* STEP 3 (nieuwe organisatie): gegevens van de organisatie */}
      {step === 3 && path === 'new' && (
        <section className="space-y-6" data-testid="register-step-3-new">
          <h2 className="text-2xl font-semibold">{t('register.org_title')}</h2>
          <div>
            <label className="label-overline" htmlFor="register-org-name">{t('register.org_name')}</label>
            <input id="register-org-name" className="input-flat" data-testid="register-org-name" value={org.orgName}
              onChange={(e) => setOrg({...org, orgName: e.target.value})} />
            {similarOrgs.length > 0 && (
              <div data-testid="register-org-similar-warning"
                   className="mt-2 text-sm bg-amber-50 border border-amber-300 text-amber-900 px-3 py-2 rounded">
                <p className="font-medium">Opgelet: deze organisatie lijkt al te bestaan.</p>
                <ul className="mt-1 list-disc list-inside">
                  {similarOrgs.map((m) => <li key={m.id}>{m.name}</li>)}
                </ul>
                <p className="mt-1 text-xs text-amber-800">
                  Werkt je organisatie al met In Limbo? Ga dan terug en kies "bestaande organisatie" in plaats van een nieuw account aan te maken.
                </p>
              </div>
            )}
          </div>
          <div>
            <label className="label-overline" htmlFor="register-org-description">{t('register.org_description')}</label>
            <textarea id="register-org-description" rows={4} className="input-flat" data-testid="register-org-description" value={org.orgDescription}
              onChange={(e) => setOrg({...org, orgDescription: e.target.value})} />
          </div>
          <div>
            <label className="label-overline" htmlFor="register-org-categories">{t('register.org_category')}</label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" data-testid="register-org-categories">
              {ORG_CATEGORY_KEYS.map((key) => (
                <label key={key} className="flex items-center gap-2 cursor-pointer text-sm">
                  <input
                    type="checkbox"
                    className="mt-0"
                    checked={org.orgCategories.includes(key)}
                    onChange={(e) => {
                      setOrg((prev) => ({
                        ...prev,
                        orgCategories: e.target.checked
                          ? [...prev.orgCategories, key]
                          : prev.orgCategories.filter((c) => c !== key),
                      }));
                    }}
                  />
                  <span>{t(`org_categories.${key}`)}</span>
                </label>
              ))}
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="label-overline" htmlFor="register-org-address">{t('register.org_address')} <span className="text-muted-foreground normal-case">({t('common.optioneel')})</span></label>
              <input id="register-org-address" className="input-flat" data-testid="register-org-address" value={org.orgAddress}
                onChange={(e) => setOrg({...org, orgAddress: e.target.value})} />
            </div>
            <div>
              <label className="label-overline" htmlFor="register-org-website">{t('register.org_website')} <span className="text-muted-foreground normal-case">({t('common.optioneel')})</span></label>
              <input id="register-org-website" className="input-flat" data-testid="register-org-website" value={org.orgWebsite}
                onChange={(e) => setOrg({...org, orgWebsite: e.target.value})} />
            </div>
          </div>

          <label className="flex items-start gap-3 cursor-pointer pt-2" data-testid="register-org-visible-label">
            <input
              type="checkbox"
              checked={org.orgVisibleOnPartnerPage}
              onChange={(e) => setOrg({ ...org, orgVisibleOnPartnerPage: e.target.checked })}
              data-testid="register-org-visible-checkbox"
              className="mt-1"
            />
            <span className="text-sm">
              <span className="block">{t('register.org_visible_label')}</span>
              <span className="block text-xs text-muted-foreground mt-1">{t('register.org_visible_helper')}</span>
            </span>
          </label>
          <div className="flex justify-between">
            <button onClick={back} className="btn-ghost" data-testid="register-step3-back">← {t('common.terug')}</button>
            <button onClick={next} disabled={!canOrg} className="btn-primary" data-testid="register-step3-next">
              {t('common.volgende')}
            </button>
          </div>
        </section>
      )}

      {/* STEP 4: Existing org */}
      {step === 4 && path === 'existing' && (
        <section className="space-y-6" data-testid="register-step-4-existing">
          <h2 className="text-2xl font-semibold">{t('register.select_org_title')}</h2>
          <p className="text-sm text-muted-foreground">{t('register.select_org_hint')}</p>
          <input
            className="input-flat"
            data-testid="register-org-search"
            placeholder={t('register.search_org_placeholder')}
            value={orgQuery}
            onChange={(e) => { setOrgQuery(e.target.value); setSelectedOrgId(null); }}
          />
          {orgQuery.length >= 2 && (
            <ul className="border border-border divide-y divide-border max-h-64 overflow-y-auto bg-surface" data-testid="register-org-results">
              {orgResults.length === 0 && (
                <li className="px-4 py-3 text-sm text-muted-foreground">{t('common.geen_resultaten')}</li>
              )}
              {orgResults.map((o) => (
                <li key={o.id}>
                  <button
                    onClick={() => setSelectedOrgId(o.id)}
                    data-testid={`register-org-result-${o.id}`}
                    className={`w-full text-left px-4 py-3 hover:bg-muted transition-colors ${
                      selectedOrgId === o.id ? 'bg-foreground text-background hover:bg-foreground' : ''
                    }`}
                  >
                    <span className="font-medium">{o.name}</span>
                    <span className={`block text-xs ${selectedOrgId === o.id ? 'text-background/70' : 'text-muted-foreground'}`}>{o.category}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {error && (
            <p data-testid="register-error" className="text-sm text-destructive bg-destructive/10 border border-destructive/40 px-3 py-2">{error}</p>
          )}
          <div className="flex justify-between">
            <button onClick={back} className="btn-ghost" data-testid="register-step4-back">← {t('common.terug')}</button>
            <button onClick={submit} disabled={!canSubmit || submitting} className="btn-primary" data-testid="register-submit">
              {submitting ? t('register.submitting') : t('register.submit')}
            </button>
          </div>
        </section>
      )}

      <p className="mt-10 text-sm text-muted-foreground">
        {t('register.already_account')}{' '}
        <Link to="/login" className="industrial-link text-foreground" data-testid="register-to-login">{t('register.login_link')}</Link>
      </p>
    </div>
  );
}

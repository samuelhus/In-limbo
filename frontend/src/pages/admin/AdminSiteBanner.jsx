import React, { useEffect, useState } from 'react';
import { api, formatApiError } from '@/lib/api';

// Tab 'Site' in het admin-paneel: de site-brede aankondigingsbanner
// (backend: routes/site.py, collectie site_settings). Admin-pagina's zijn
// Nederlands, zoals de andere Admin*-pagina's.
const EMPTY = {
  enabled: false,
  title_nl: '',
  title_fr: '',
  body_nl: '',
  body_fr: '',
  cta_url: '',
  cta_label_nl: '',
  cta_label_fr: '',
};

export default function AdminSiteBanner() {
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.get('/admin/banner')
      .then(({ data }) => setForm({ ...EMPTY, ...data, cta_url: data.cta_url || '' }))
      .catch((e) => setError(formatApiError(e)));
  }, []);

  const set = (key) => (e) => {
    setSaved(false);
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    setSaved(false);
    try {
      const payload = { ...form, cta_url: form.cta_url.trim() || null };
      const { data } = await api.put('/admin/banner', payload);
      setForm({ ...EMPTY, ...data, cta_url: data.cta_url || '' });
      setSaved(true);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setSaving(false);
    }
  };

  if (error && !form) {
    return <p className="text-destructive" data-testid="site-banner-admin-error">{error}</p>;
  }
  if (!form) {
    return <p className="text-muted-foreground" data-testid="site-banner-admin-loading">Laden…</p>;
  }

  return (
    <div data-testid="admin-site-banner">
      <p className="text-sm text-muted-foreground mb-6">
        Aankondiging in een opvallende balk bovenaan élke pagina — bijvoorbeeld een
        vakantieperiode of onverwachte sluiting. Uit = geen banner zichtbaar.
      </p>

      <form onSubmit={save} className="max-w-2xl space-y-5">
        <label className="flex items-center gap-3 font-medium" data-testid="site-banner-enabled">
          <input type="checkbox" checked={form.enabled} onChange={set('enabled')} className="w-4 h-4" />
          Banner tonen
        </label>

        <div className="border border-border p-4 space-y-4">
          <p className="overline">Nederlands</p>
          <div>
            <label className="overline block mb-2" htmlFor="site-banner-title-nl">Titel</label>
            <input
              id="site-banner-title-nl"
              className="input-flat w-full"
              maxLength={120}
              value={form.title_nl}
              onChange={set('title_nl')}
              data-testid="site-banner-title-nl"
            />
          </div>
          <div>
            <label className="overline block mb-2" htmlFor="site-banner-body-nl">Tekst</label>
            <textarea
              id="site-banner-body-nl"
              className="input-flat w-full resize-y"
              rows={2}
              maxLength={400}
              value={form.body_nl}
              onChange={set('body_nl')}
              data-testid="site-banner-body-nl"
            />
          </div>
        </div>

        <div className="border border-border p-4 space-y-4">
          <p className="overline">Français</p>
          <div>
            <label className="overline block mb-2" htmlFor="site-banner-title-fr">Titre</label>
            <input
              id="site-banner-title-fr"
              className="input-flat w-full"
              maxLength={120}
              value={form.title_fr}
              onChange={set('title_fr')}
              data-testid="site-banner-title-fr"
            />
          </div>
          <div>
            <label className="overline block mb-2" htmlFor="site-banner-body-fr">Texte</label>
            <textarea
              id="site-banner-body-fr"
              className="input-flat w-full resize-y"
              rows={2}
              maxLength={400}
              value={form.body_fr}
              onChange={set('body_fr')}
              data-testid="site-banner-body-fr"
            />
          </div>
        </div>

        <div className="border border-border p-4 space-y-4">
          <p className="overline">Optionele linkknop</p>
          <div>
            <label className="overline block mb-2" htmlFor="site-banner-cta-url">Link (pad zoals /contact, https- of mailto-link)</label>
            <input
              id="site-banner-cta-url"
              className="input-flat w-full"
              maxLength={300}
              value={form.cta_url}
              onChange={set('cta_url')}
              placeholder="/contact"
              data-testid="site-banner-cta-url"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="overline block mb-2" htmlFor="site-banner-cta-label-nl">Label NL</label>
              <input
                id="site-banner-cta-label-nl"
                className="input-flat w-full"
                maxLength={60}
                value={form.cta_label_nl}
                onChange={set('cta_label_nl')}
                data-testid="site-banner-cta-label-nl"
              />
            </div>
            <div>
              <label className="overline block mb-2" htmlFor="site-banner-cta-label-fr">Label FR</label>
              <input
                id="site-banner-cta-label-fr"
                className="input-flat w-full"
                maxLength={60}
                value={form.cta_label_fr}
                onChange={set('cta_label_fr')}
                data-testid="site-banner-cta-label-fr"
              />
            </div>
          </div>
        </div>

        {error && <p className="text-sm text-destructive" data-testid="site-banner-error">{error}</p>}
        {saved && <p className="text-sm text-foreground" data-testid="site-banner-saved">Opgeslagen.</p>}

        <button
          type="submit"
          disabled={saving}
          className="btn-primary disabled:opacity-50"
          data-testid="site-banner-save"
        >
          {saving ? 'Opslaan…' : 'Opslaan'}
        </button>
      </form>
    </div>
  );
}

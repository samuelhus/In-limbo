import React, { useEffect, useState } from 'react';
import { api, formatApiError } from '@/lib/api';
import RichTextEditor from '@/components/RichTextEditor';
import { DEFAULT_CONTACT_INFO } from '@/lib/contactDefaults';
import { stripHtml } from '@/lib/richtext';

// Admin-sectie "Praktische informatie" (tabblad "Site"): één WYSIWYG-tekstblok
// per taal waarin de admin alle praktische informatie zet (adres, openingsuren,
// IBAN, KBO…) — geen los veld per gegeven, zoals afgesproken. Leeg blok → de
// pagina /praktische-info toont de standaardwaarden uit contactDefaults.
export default function AdminContactInfo() {
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.get('/admin/contact-info')
      .then(({ data }) => setForm({
        text_nl: data.text_nl || '',
        text_fr: data.text_fr || '',
      }))
      .catch((e) => setError(formatApiError(e)));
  }, []);

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    setSaved(false);
    try {
      const { data } = await api.put('/admin/contact-info', form);
      setForm({ text_nl: data.text_nl || '', text_fr: data.text_fr || '' });
      setSaved(true);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setSaving(false);
    }
  };

  if (error && form === null) {
    return <p className="text-destructive" data-testid="contact-info-admin-error">{error}</p>;
  }
  if (form === null) {
    return <p className="text-muted-foreground" data-testid="contact-info-admin-loading">Laden…</p>;
  }

  // Nog niet opgeslagen → beginsituatie = de huidige hardcoded gegevens.
  const nlContent = form.text_nl || DEFAULT_CONTACT_INFO.text_nl;
  const frContent = form.text_fr || DEFAULT_CONTACT_INFO.text_fr;

  return (
    <div data-testid="admin-contact-info">
      <p className="text-sm text-muted-foreground mb-6 max-w-2xl">
        Alle praktische informatie op de pagina &ldquo;Praktische info&rdquo; (menu Over ons; adres,
        openingsuren, IBAN, KBO-nummer…) komt uit dit tekstblok. Maak het leeg en sla op om terug
        naar de standaardwaarden te gaan. Lege taal valt terug op de andere.
      </p>

      <form onSubmit={save} className="max-w-3xl space-y-5">
        <div className="border border-border p-4">
          <p className="overline mb-3">Nederlands</p>
          <RichTextEditor
            value={nlContent}
            onChange={(html) => { setSaved(false); setForm((prev) => ({ ...prev, text_nl: html })); }}
            maxLength={5000}
            testId="contact-info-nl"
          />
        </div>

        <div className="border border-border p-4">
          <p className="overline mb-3">Français</p>
          <RichTextEditor
            value={frContent}
            onChange={(html) => { setSaved(false); setForm((prev) => ({ ...prev, text_fr: html })); }}
            maxLength={5000}
            testId="contact-info-fr"
          />
        </div>

        {error && <p className="text-sm text-destructive" data-testid="contact-info-error">{error}</p>}
        {saved && <p className="text-sm text-foreground" data-testid="contact-info-saved">Opgeslagen.</p>}

        <button
          type="submit"
          disabled={saving}
          className="btn-primary disabled:opacity-50"
          data-testid="contact-info-save"
        >
          {saving ? 'Opslaan…' : 'Opslaan'}
        </button>
      </form>
    </div>
  );
}

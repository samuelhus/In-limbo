import React, { useCallback, useEffect, useState } from 'react';
import { api, formatApiError } from '@/lib/api';
import RichTextEditor from '@/components/RichTextEditor';
import { legacyContentToHtml, sanitizeRichText } from '@/lib/richtext';

const emptyForm = { title: '', subject: '', body_html: '', cta_text: '' };

function withExamples(value, placeholders) {
  return (placeholders || []).reduce(
    (result, placeholder) => result.split(`{${placeholder.key}}`).join(placeholder.example),
    value || '',
  );
}

export default function AdminMails() {
  const [templates, setTemplates] = useState([]);
  const [selectedKey, setSelectedKey] = useState('');
  const [lang, setLang] = useState('nl');
  const [form, setForm] = useState(emptyForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/admin/email-templates');
      setTemplates(data);
      setError('');
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const template = templates.find((item) => item.key === selectedKey) || templates[0];
  const currentLang = template?.languages[lang] ? lang : Object.keys(template?.languages || {})[0];
  const languageData = template?.languages[currentLang];

  useEffect(() => {
    if (!languageData) return;
    const source = languageData.override || languageData.default;
    setForm({
      title: source.title || '',
      subject: source.subject || '',
      body_html: languageData.override
        ? languageData.override.body_html
        : legacyContentToHtml(languageData.default.body),
      cta_text: source.cta_text || '',
    });
  }, [selectedKey, currentLang, templates, languageData]);

  const update = (field, value) => setForm((current) => ({ ...current, [field]: value }));

  const insertPlaceholder = (key) => {
    setForm((current) => ({
      ...current,
      body_html: `${current.body_html || ''}<p>{${key}}}</p>`,
    }));
  };

  const save = async () => {
    setSaving(true);
    setError('');
    setMessage('');
    try {
      await api.put(`/admin/email-templates/${template.key}/${currentLang}`, form);
      setMessage('Mailtemplate opgeslagen.');
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setSaving(false);
    }
  };

  const reset = async () => {
    if (!window.confirm('Deze template terugzetten naar de standaardtekst?')) return;
    setSaving(true);
    setError('');
    setMessage('');
    try {
      await api.delete(`/admin/email-templates/${template.key}/${currentLang}`);
      setMessage('Standaardtekst hersteld.');
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <p data-testid="admin-mails-loading">Laden…</p>;
  if (!template) return <p data-testid="admin-mails-empty">Geen mailtemplates gevonden.</p>;

  const preview = sanitizeRichText(withExamples(form.body_html, languageData.placeholders));

  return (
    <div data-testid="admin-mails">
      <div className="mb-6">
        <label className="label-overline" htmlFor="mail-template-select">Mailtemplate</label>
        <select
          id="mail-template-select"
          className="input-flat"
          value={template.key}
          onChange={(e) => setSelectedKey(e.target.value)}
          data-testid="mail-template-select"
        >
          {templates.map((item) => (
            <option key={item.key} value={item.key}>{item.label}</option>
          ))}
        </select>
      </div>

      <div className="flex gap-2 mb-6" data-testid="mail-language-tabs">
        {Object.keys(template.languages).map((language) => (
          <button
            key={language}
            type="button"
            className={currentLang === language ? 'btn-primary' : 'btn-secondary'}
            onClick={() => setLang(language)}
            data-testid={`mail-language-${language}`}
          >
            {language.toUpperCase()}
          </button>
        ))}
      </div>

      <p className="text-sm text-muted-foreground mb-4" data-testid="mail-template-status">
        {languageData.override ? 'Aangepaste versie' : 'Standaardversie'} · {template.label}
      </p>

      <div className="space-y-4 mb-6">
        <div>
          <label className="label-overline" htmlFor="mail-title">Titel</label>
          <input id="mail-title" className="input-flat" value={form.title} onChange={(e) => update('title', e.target.value)} data-testid="mail-title" />
        </div>
        <div>
          <label className="label-overline" htmlFor="mail-subject">Onderwerp</label>
          <input id="mail-subject" className="input-flat" value={form.subject} onChange={(e) => update('subject', e.target.value)} data-testid="mail-subject" />
        </div>
        <div>
          <label className="label-overline">Body</label>
          <RichTextEditor
            mailMode
            value={form.body_html}
            onChange={(value) => update('body_html', value)}
            testId="mail-body"
          />
        </div>
        <div>
          <label className="label-overline" htmlFor="mail-cta">CTA-tekst</label>
          <input id="mail-cta" className="input-flat" value={form.cta_text} onChange={(e) => update('cta_text', e.target.value)} data-testid="mail-cta" />
        </div>
      </div>

      <div className="mb-6" data-testid="mail-placeholders">
        <h2 className="text-lg font-semibold mb-2">Beschikbare placeholders</h2>
        <div className="space-y-2">
          {languageData.placeholders.map((placeholder) => (
            <div key={placeholder.key} className="flex flex-wrap items-center gap-2 text-sm border-b border-border pb-2">
              <code>{`{${placeholder.key}}`}</code>
              <span>{placeholder.label}</span>
              <span className="text-muted-foreground">bv. {placeholder.example}</span>
              <button type="button" className="btn-secondary !py-1 text-xs" onClick={() => insertPlaceholder(placeholder.key)} data-testid={`insert-placeholder-${placeholder.key}`}>
                Invoegen
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="mb-6">
        <h2 className="text-lg font-semibold mb-2">Preview</h2>
        <div className="border border-border p-4" data-testid="mail-preview">
          <h3 className="font-semibold">{form.title}</h3>
          <p className="text-sm text-muted-foreground mb-4">{form.subject}</p>
          <div dangerouslySetInnerHTML={{ __html: preview }} />
        </div>
      </div>

      {error && <p className="text-sm text-destructive mb-3" data-testid="admin-mails-error">{error}</p>}
      {message && <p className="text-sm text-green-700 mb-3" data-testid="admin-mails-success">{message}</p>}

      <div className="flex gap-3">
        <button type="button" className="btn-primary" disabled={saving} onClick={save} data-testid="mail-save">
          {saving ? 'Opslaan…' : 'Opslaan'}
        </button>
        <button type="button" className="btn-secondary" disabled={saving || !languageData.override} onClick={reset} data-testid="mail-reset">
          Reset naar standaard
        </button>
      </div>
    </div>
  );
}

import React, { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { api, formatApiError } from '@/lib/api';

export default function AdminAdressen() {
  const { t } = useTranslation();
  const [addresses, setAddresses] = useState([]);
  const [q, setQ] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [editor, setEditor] = useState(null);
  const [busy, setBusy] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      setLoading(true);
      setError('');
      api.get('/admin/addresses', { params: q.trim() ? { q: q.trim() } : {} })
        .then(({ data }) => { if (active) setAddresses(data); })
        .catch((e) => { if (active) setError(formatApiError(e)); })
        .finally(() => { if (active) setLoading(false); });
    }, q ? 300 : 0);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [q, reloadKey]);

  const refresh = () => setReloadKey((value) => value + 1);

  const saveAddress = async (form) => {
    setBusy(true);
    try {
      if (editor.id) {
        await api.patch(`/admin/addresses/${editor.id}`, form);
      } else {
        await api.post('/admin/addresses', form);
      }
      setEditor(null);
      refresh();
    } catch (e) {
      alert(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const deleteAddress = async (address) => {
    if (!window.confirm(t('adminAddresses.confirmDelete', { name: address.name }))) return;
    setBusy(true);
    try {
      await api.delete(`/admin/addresses/${address.id}`);
      refresh();
    } catch (e) {
      alert(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div data-testid="admin-adressen-section">
      <p className="text-sm text-muted-foreground mb-6 max-w-2xl">
        {t('adminAddresses.description')}
      </p>
      <div className="flex flex-wrap gap-3 mb-6 items-end">
        <input
          className="input-flat w-full sm:w-80"
          placeholder={t('adminAddresses.searchPlaceholder')}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          data-testid="admin-adressen-search"
        />
        <button
          onClick={() => setEditor({ name: '', address: '', attention: '', abbreviation: '' })}
          className="btn-primary sm:ml-auto"
          data-testid="admin-adres-add"
        >
          {t('adminAddresses.add')}
        </button>
      </div>

      {error && <p className="text-destructive text-sm mb-4" data-testid="admin-adressen-error">{error}</p>}
      {loading ? (
        <p className="py-8 text-muted-foreground text-sm">{t('common.loading')}</p>
      ) : (
        <div className="divide-y divide-border border-y border-border">
          {addresses.length > 0 && (
            <div className="hidden lg:grid grid-cols-12 gap-4 py-3" data-testid="admin-adressen-header">
              <p className="lg:col-span-3 overline">{t('adminAddresses.nameLabel')}</p>
              <p className="lg:col-span-2 overline" data-testid="admin-adres-column-attention">
                {t('adminAddresses.attentionLabel')}
              </p>
              <p className="lg:col-span-2 overline" data-testid="admin-adres-column-abbreviation">
                {t('adminAddresses.abbreviationLabel')}
              </p>
              <p className="lg:col-span-3 overline">{t('adminAddresses.addressLabel')}</p>
              <p className="lg:col-span-2 overline text-right">{t('adminAddresses.actionsLabel')}</p>
            </div>
          )}
          {addresses.map((address) => (
            <div
              key={address.id}
              className="py-4 grid grid-cols-1 lg:grid-cols-12 gap-4 items-start"
              data-testid={`admin-adres-row-${address.id}`}
            >
              <div className="lg:col-span-3">
                <p className="font-medium">{address.name}</p>
              </div>
              <div className="lg:col-span-2">
                <p className="overline lg:hidden">{t('adminAddresses.attentionLabel')}</p>
                <p className="text-sm text-foreground/80" data-testid={`admin-adres-attention-${address.id}`}>
                  {address.attention || '—'}
                </p>
              </div>
              <div className="lg:col-span-2">
                <p className="overline lg:hidden">{t('adminAddresses.abbreviationLabel')}</p>
                <p className="text-sm text-foreground/80" data-testid={`admin-adres-abbreviation-${address.id}`}>
                  {address.abbreviation || '—'}
                </p>
              </div>
              <p className="lg:col-span-3 text-sm text-foreground/80 whitespace-pre-line">
                {address.address}
              </p>
              <div className="lg:col-span-2 flex flex-wrap gap-2 lg:justify-end">
                <button
                  onClick={() => setEditor(address)}
                  disabled={busy}
                  className="btn-secondary !py-1 px-3 text-xs"
                  data-testid={`admin-adres-edit-${address.id}`}
                >
                  {t('common.edit')}
                </button>
                <button
                  onClick={() => deleteAddress(address)}
                  disabled={busy}
                  className="text-destructive text-xs hover:underline disabled:opacity-50"
                  data-testid={`admin-adres-delete-${address.id}`}
                >
                  {t('common.delete')}
                </button>
              </div>
            </div>
          ))}
          {addresses.length === 0 && (
            <p className="py-8 text-muted-foreground text-sm" data-testid="admin-adressen-empty">
              {q.trim() ? t('adminAddresses.noResults') : t('adminAddresses.empty')}
            </p>
          )}
        </div>
      )}

      {editor && (
        <AdminAddressModal
          editor={editor}
          busy={busy}
          onSave={saveAddress}
          onClose={() => setEditor(null)}
        />
      )}
    </div>
  );
}

export function AdminAddressModal({ editor, busy, onSave, onClose }) {
  const { t } = useTranslation();
  const attentionRef = useRef(null);
  const abbreviationRef = useRef(null);
  const addressRef = useRef(null);
  const [form, setForm] = useState({
    name: editor.name || '',
    address: editor.address || '',
    attention: editor.attention || '',
    abbreviation: editor.abbreviation || '',
  });
  const valid = form.name.trim() && form.address.trim();

  const submit = () => {
    if (valid && !busy) onSave(form);
  };

  const handleEnter = (e, action) => {
    if (e.key !== 'Enter') return;
    if (e.target.tagName === 'TEXTAREA' && e.shiftKey) return;
    e.preventDefault();
    action();
  };

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" data-testid="admin-adres-modal">
      <form
        className="bg-background border border-border p-8 w-full max-w-md space-y-4 max-h-[90vh] overflow-y-auto"
        onSubmit={(e) => { e.preventDefault(); submit(); }}
      >
        <h2 className="text-xl font-bold">
          {editor.id ? t('adminAddresses.editTitle') : t('adminAddresses.addTitle')}
        </h2>
        <p className="text-xs text-muted-foreground">{t('adminAddresses.enterHint')}</p>
        <div>
          <label className="label-overline" htmlFor="admin-address-name">
            {t('adminAddresses.nameLabel')}
          </label>
          <input
            id="admin-address-name"
            className="input-flat w-full"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            onKeyDown={(e) => handleEnter(e, () => attentionRef.current?.focus())}
            maxLength={200}
            required
            autoFocus
            data-testid="admin-adres-name-input"
          />
        </div>
        <div>
          <label className="label-overline" htmlFor="admin-address-attention">
            {t('adminAddresses.attentionLabel')}
          </label>
          <input
            id="admin-address-attention"
            ref={attentionRef}
            className="input-flat w-full"
            value={form.attention}
            onChange={(e) => setForm({ ...form, attention: e.target.value })}
            onKeyDown={(e) => handleEnter(e, () => abbreviationRef.current?.focus())}
            maxLength={200}
            data-testid="admin-adres-attention-input"
          />
        </div>
        <div>
          <label className="label-overline" htmlFor="admin-address-abbreviation">
            {t('adminAddresses.abbreviationLabel')}
          </label>
          <input
            id="admin-address-abbreviation"
            ref={abbreviationRef}
            className="input-flat w-full"
            value={form.abbreviation}
            onChange={(e) => setForm({ ...form, abbreviation: e.target.value })}
            onKeyDown={(e) => handleEnter(e, () => addressRef.current?.focus())}
            maxLength={50}
            data-testid="admin-adres-abbreviation-input"
          />
        </div>
        <div>
          <label className="label-overline" htmlFor="admin-address-address">
            {t('adminAddresses.addressLabel')}
          </label>
          <textarea
            id="admin-address-address"
            ref={addressRef}
            className="input-flat w-full"
            rows={4}
            value={form.address}
            onChange={(e) => setForm({ ...form, address: e.target.value })}
            onKeyDown={(e) => handleEnter(e, submit)}
            placeholder={t('adminAddresses.addressPlaceholder')}
            maxLength={2000}
            required
            data-testid="admin-adres-address-input"
          />
        </div>
        <div className="flex gap-3 pt-4">
          <button
            type="submit"
            className="btn-primary"
            disabled={busy || !valid}
            data-testid="admin-adres-save"
          >
            {busy ? t('common.saving') : t('common.save')}
          </button>
          <button
            type="button"
            onClick={onClose}
            disabled={busy}
            className="btn-secondary"
          >
            {t('common.cancel')}
          </button>
        </div>
      </form>
    </div>
  );
}

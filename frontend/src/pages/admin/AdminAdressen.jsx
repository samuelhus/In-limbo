import React, { useEffect, useState } from 'react';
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
          onClick={() => setEditor({ name: '', address: '' })}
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
          {addresses.map((address) => (
            <div
              key={address.id}
              className="py-4 grid grid-cols-1 md:grid-cols-12 gap-4 items-start"
              data-testid={`admin-adres-row-${address.id}`}
            >
              <div className="md:col-span-4">
                <p className="font-medium">{address.name}</p>
              </div>
              <p className="md:col-span-5 text-sm text-foreground/80 whitespace-pre-line">
                {address.address}
              </p>
              <div className="md:col-span-3 flex gap-2 md:justify-end">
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

function AdminAddressModal({ editor, busy, onSave, onClose }) {
  const { t } = useTranslation();
  const [form, setForm] = useState({ name: editor.name || '', address: editor.address || '' });
  const valid = form.name.trim() && form.address.trim();

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" data-testid="admin-adres-modal">
      <form
        className="bg-background border border-border p-8 w-full max-w-md space-y-4"
        onSubmit={(e) => { e.preventDefault(); if (valid && !busy) onSave(form); }}
      >
        <h2 className="text-xl font-bold">
          {editor.id ? t('adminAddresses.editTitle') : t('adminAddresses.addTitle')}
        </h2>
        <div>
          <label className="label-overline" htmlFor="admin-address-name">
            {t('adminAddresses.nameLabel')}
          </label>
          <input
            id="admin-address-name"
            className="input-flat w-full"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            maxLength={200}
            required
            autoFocus
            data-testid="admin-adres-name-input"
          />
        </div>
        <div>
          <label className="label-overline" htmlFor="admin-address-address">
            {t('adminAddresses.addressLabel')}
          </label>
          <textarea
            id="admin-address-address"
            className="input-flat w-full"
            rows={4}
            value={form.address}
            onChange={(e) => setForm({ ...form, address: e.target.value })}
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

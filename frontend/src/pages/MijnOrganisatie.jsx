import React, { useEffect, useState } from 'react';
import Link from '@/components/LocalizedLink';
import { useTranslation } from 'react-i18next';
import { api, formatApiError } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import { uploadToCloudinary, cloudinaryThumb } from '@/lib/cloudinary';
import ImpactBannerManager from '@/components/ImpactBannerManager';

const CATS = [
  'beeldende_kunsten', 'jeugdwerk', 'podiumkunsten', 'noodopvang',
  'sociaal_werk', 'sport', 'educatie', 'ander',
];
const MAX_PHOTOS = 10;

export default function MijnOrganisatie() {
  const { t, i18n } = useTranslation();
  const { user } = useAuth();
  const orgId = user.organisationId;
  const [org, setOrg] = useState(null);
  const [form, setForm] = useState(null);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [reportYear, setReportYear] = useState('');
  const [reportYears, setReportYears] = useState([]);
  const [reportBusy, setReportBusy] = useState(false);

  useEffect(() => {
    if (!orgId) return;
    api.get(`/organisations/${orgId}`).then(({ data }) => {
      setOrg(data);
      setForm({
        name: data.name || '',
        description: data.description || '',
        descriptionFr: data.descriptionFr || '',
        category: data.category || CATS[0],
        categories: data.categories || (data.category ? [data.category] : [CATS[0]]),
        address: data.address || '',
        website: data.website || '',
        photos: data.photos || [],
        photoCaptions: data.photoCaptions || [],
        visibleOnPartnerPage: data.visibleOnPartnerPage !== false,
      });
    }).catch(() => setOrg(false));
  }, [orgId]);

  useEffect(() => {
    if (!orgId) return;
    api.get('/organisations/me/stats/available-years')
      .then(({ data }) => {
        const currentYear = String(new Date().getFullYear());
        const years = (data?.years && data.years.length > 0)
          ? data.years
          : [currentYear];
        if (!years.includes(currentYear)) years.unshift(currentYear);
        setReportYears(years);
        setReportYear(years[0]);
      })
      .catch(() => {
        const fallback = String(new Date().getFullYear());
        setReportYears([fallback]);
        setReportYear(fallback);
      });
  }, [orgId]);

  if (org === null || !form) return <div className="max-w-3xl mx-auto px-4 py-24 text-muted-foreground">{t('common.loading')}</div>;
  if (!org) return <div className="max-w-3xl mx-auto px-4 py-24">{t('organisation.no_organisation')}</div>;

  const onPhotoPick = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (form.photos.length >= MAX_PHOTOS) {
      setErr(t('organisation.max_photos_reached', { count: MAX_PHOTOS }));
      e.target.value = '';
      return;
    }
    setUploading(true); setErr('');
    try {
      const url = await uploadToCloudinary(file);
      setForm((f) => ({ ...f, photos: [...f.photos, url], photoCaptions: [...(f.photoCaptions || []), ''] }));
    } catch (er) {
      setErr(er.message || t('organisation.upload_failed'));
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const removePhoto = (idx) => {
    setForm((f) => ({
      ...f,
      photos: f.photos.filter((_, i) => i !== idx),
      photoCaptions: (f.photoCaptions || []).filter((_, i) => i !== idx),
    }));
  };

  const setCaption = (idx, value) => {
    setForm((f) => {
      const captions = [...(f.photoCaptions || [])];
      while (captions.length < f.photos.length) captions.push('');
      captions[idx] = value;
      return { ...f, photoCaptions: captions };
    });
  };

  const save = async (e) => {
    e.preventDefault();
    setSaving(true); setMsg(''); setErr('');
    try {
      await api.patch(`/organisations/${orgId}`, form);
      setMsg(t('organisation.update_success'));
    } catch (er) {
      setErr(formatApiError(er));
    } finally {
      setSaving(false);
    }
  };

  const downloadReport = async () => {
    setReportBusy(true);
    try {
      const response = await api.get('/organisations/me/stats/report', {
        params: { year: reportYear, lang: i18n.language?.startsWith('fr') ? 'fr' : 'nl' },
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `inlimbo-verslag-${reportYear}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    } catch (e) {
      alert(t('profile.report_download_failed'));
    } finally {
      setReportBusy(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto px-4 py-16" data-testid="mijn-organisatie-page">
      <p className="overline mb-3">{t('profile.organisation_section')}</p>
      <h1 className="text-4xl font-bold tracking-tight mb-2">{org.name}</h1>
      <Link to={`/organisaties/${org.slug || orgId}`} className="btn-primary inline-block" data-testid="mijn-org-public-link">
        {t('organisation.public_link')}
      </Link>

      <form onSubmit={save} className="mt-10 space-y-5">
        <div>
          <label className="label-overline" htmlFor="org-name-input">{t('organisation.name')}</label>
          <input id="org-name-input" className="input-flat" value={form.name} onChange={(e) => setForm({...form, name: e.target.value})} data-testid="org-name-input" />
        </div>
        <div>
          <label className="label-overline" htmlFor="org-description-input">{t('organisation.description_nl')}</label>
          <textarea id="org-description-input" rows={5} className="input-flat" value={form.description} onChange={(e) => setForm({...form, description: e.target.value})} data-testid="org-description-input" />
          <p className="text-xs text-muted-foreground mt-1">{t('organisation.description_fallback_hint')}</p>
        </div>
        <div>
          <label className="label-overline" htmlFor="org-description-fr-input">{t('organisation.description_fr')}</label>
          <textarea id="org-description-fr-input" rows={5} className="input-flat" value={form.descriptionFr} onChange={(e) => setForm({...form, descriptionFr: e.target.value})} data-testid="org-description-fr-input" />
        </div>
        <div>
          <label className="label-overline" htmlFor="org-categories-input">{t('organisation.category')}</label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" data-testid="org-categories-input">
            {CATS.map((key) => (
              <label key={key} className="flex items-center gap-2 cursor-pointer text-sm">
                <input
                  type="checkbox"
                  className="mt-0"
                  checked={form.categories.includes(key)}
                  onChange={(e) => {
                    setForm((f) => ({
                      ...f,
                      categories: e.target.checked
                        ? [...f.categories, key]
                        : f.categories.filter((c) => c !== key),
                    }));
                  }}
                />
                <span>{t(`org_categories.${key}`)}</span>
              </label>
            ))}
          </div>
        </div>
        <div>
          <label className="label-overline" htmlFor="org-address-input">{t('organisation.address')}</label>
          <input id="org-address-input" className="input-flat" value={form.address} onChange={(e) => setForm({...form, address: e.target.value})} data-testid="org-address-input" />
        </div>
        <div>
          <label className="label-overline" htmlFor="org-website-input">{t('organisation.website')}</label>
          <input id="org-website-input" className="input-flat" value={form.website} onChange={(e) => setForm({...form, website: e.target.value})} data-testid="org-website-input" />
        </div>

        <label className="flex items-start gap-3 cursor-pointer pt-1" data-testid="org-visible-label">
          <input
            type="checkbox"
            checked={form.visibleOnPartnerPage}
            onChange={(e) => setForm({ ...form, visibleOnPartnerPage: e.target.checked })}
            data-testid="org-visible-checkbox"
            className="mt-1"
          />
          <span className="text-sm">
            <span className="block">{t('register.org_visible_label')}</span>
            <span className="block text-xs text-muted-foreground mt-1">{t('register.org_visible_helper')}</span>
          </span>
        </label>

        <div>
          <label className="label-overline">
            {t('organisation.photos')} <span className="text-muted-foreground normal-case">({form.photos.length}/{MAX_PHOTOS})</span>
          </label>
          <div className="grid grid-cols-3 sm:grid-cols-5 gap-3">
            {form.photos.map((url, i) => (
              <div key={i} className="relative">
                <div className="aspect-square relative bg-muted overflow-hidden group">
                  <img src={cloudinaryThumb(url, 400, 400)} alt="" className="w-full h-full object-cover" />
                  <button type="button" onClick={() => removePhoto(i)} className="absolute top-1 right-1 bg-background/90 px-2 py-0.5 text-xs opacity-0 group-hover:opacity-100" data-testid={`org-photo-remove-${i}`}>
                    {t('organisation.remove_photo')}
                  </button>
                </div>
                <input
                  className="input-flat w-full mt-1 !text-xs"
                  placeholder={t('organisation.photo_caption')}
                  value={(form.photoCaptions || [])[i] || ''}
                  onChange={(e) => setCaption(i, e.target.value)}
                  data-testid={`org-photo-caption-${i}`}
                />
              </div>
            ))}
            {form.photos.length < MAX_PHOTOS && (
              <label className="aspect-square border-2 border-dashed border-border flex items-center justify-center text-xs text-muted-foreground cursor-pointer hover:border-foreground p-2 text-center">
                <input type="file" accept="image/*" className="hidden" onChange={onPhotoPick} data-testid="org-photo-input" />
                {uploading ? t('organisation.uploading') : t('organisation.add_photo')}
              </label>
            )}
          </div>
        </div>

        {msg && <p className="text-sm bg-green-50 border border-green-300 text-green-900 px-3 py-2" data-testid="org-save-success">{msg}</p>}
        {err && <p className="text-sm text-destructive bg-destructive/10 border border-destructive/40 px-3 py-2" data-testid="org-save-error">{err}</p>}

        <button type="submit" disabled={saving} className="btn-primary" data-testid="org-save-btn">
          {saving ? t('organisation.saving') : t('organisation.save_btn')}
        </button>
      </form>

      <div className="mt-16 border-t border-border pt-6" data-testid="organisation-report-section">
        <p className="overline mb-1">{t('profile.report_title')}</p>
        <p className="text-sm text-muted-foreground mb-4">
          {t('profile.report_subtitle')}
        </p>
        <div className="flex items-center gap-3 flex-wrap">
          <select
            value={reportYear}
            onChange={(e) => setReportYear(e.target.value)}
            className="input-flat"
            data-testid="organisation-report-year-select"
          >
            {reportYears.map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <button
            onClick={downloadReport}
            disabled={reportBusy || !reportYear}
            className="btn-secondary"
            data-testid="organisation-report-download-btn"
          >
            {reportBusy ? t('profile.report_downloading') : t('profile.report_download_btn')}
          </button>
        </div>
      </div>

      <ImpactBannerManager orgId={orgId} />
    </div>
  );
}

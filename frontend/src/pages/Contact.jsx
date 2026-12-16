import React, { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { api, formatApiError } from '@/lib/api';
import { uploadToCloudinary } from '@/lib/cloudinary';
import { sanitizeRichText, legacyContentToHtml } from '@/lib/richtext';
import { DEFAULT_CONTACT_INFO } from '@/lib/contactDefaults';

// Limieten voor contactfoto's (afgesproken: max. 5 × 10 MB) — de backend
// valideert het aantal en de URL-vorm, het bestandsgewicht controleren we hier.
const MAX_PHOTOS = 5;
const MAX_PHOTO_MB = 10;

export default function Contact() {
  const { t, i18n } = useTranslation();

  const [contactInfo, setContactInfo] = useState(null);

  useEffect(() => {
    let alive = true;
    api.get('/contact-info')
      .then(({ data }) => { if (alive) setContactInfo(data); })
      .catch(() => { if (alive) setContactInfo({ text_nl: '', text_fr: '' }); });
    return () => { alive = false; };
  }, []);

  const [form, setForm] = useState({ name: '', email: '', message: '', website: '' });
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');

  const [type, setType] = useState('vraag');
  const [photos, setPhotos] = useState([]);
  const [photoBusy, setPhotoBusy] = useState(false);
  const [photoError, setPhotoError] = useState('');
  const fileInputRef = useRef(null);

  const onPhotoSelect = async (e) => {
    const files = Array.from(e.target.files || []);
    e.target.value = '';
    if (!files.length) return;
    setPhotoError('');

    const room = MAX_PHOTOS - photos.length;
    if (room <= 0) {
      setPhotoError(t('contact.photos_too_many'));
      return;
    }
    if (files.length > room) setPhotoError(t('contact.photos_too_many'));

    setPhotoBusy(true);
    const uploaded = [];
    for (const file of files.slice(0, room)) {
      const okType = ['image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif'].includes((file.type || '').toLowerCase())
        || /\.(jpe?g|png|webp|heic|heif)$/i.test(file.name || '');
      if (!okType) {
        setPhotoError(t('contact.photos_wrong_type'));
        continue;
      }
      if (file.size > MAX_PHOTO_MB * 1024 * 1024) {
        setPhotoError(t('contact.photos_too_large'));
        continue;
      }
      try {
        // compressImage (in uploadToCloudinary) maakt van heic en te grote
        // bestanden een web-vriendelijke jpeg — zelfde pad als listingfoto's.
        const url = await uploadToCloudinary(file, '/contact/photo-signature');
        uploaded.push(url);
      } catch (err) {
        setPhotoError(t('contact.photos_upload_failed'));
      }
    }
    if (uploaded.length) setPhotos((prev) => [...prev, ...uploaded].slice(0, MAX_PHOTOS));
    setPhotoBusy(false);
  };

  const removePhoto = (url) => {
    setPhotos((prev) => prev.filter((p) => p !== url));
  };

  const [newsletterEmail, setNewsletterEmail] = useState('');
  const [newsletterWebsite, setNewsletterWebsite] = useState('');
  const [nlSubmitting, setNlSubmitting] = useState(false);
  const [nlDone, setNlDone] = useState(false);
  const [nlError, setNlError] = useState('');

  const onSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await api.post('/contact', { ...form, type, photos });
      setSent(true);
      setForm({ name: '', email: '', message: '', website: '' });
      setPhotos([]);
      setType('vraag');
    } catch (err) {
      setError(formatApiError(err) || t('contact.error'));
    } finally {
      setSubmitting(false);
    }
  };

  const onNewsletterSubmit = async (e) => {
    e.preventDefault();
    setNlError('');
    setNlSubmitting(true);
    try {
      await api.post('/newsletter/subscribe', { email: newsletterEmail, website: newsletterWebsite });
      setNlDone(true);
      setNewsletterEmail('');
      setNewsletterWebsite('');
    } catch (err) {
      setNlError(formatApiError(err) || t('contact.error'));
    } finally {
      setNlSubmitting(false);
    }
  };

  // Beheerbaar contactinfoblok: taal van de bezoeker, met fallback naar de
  // andere taal en daarna naar de standaardwaarden.
  const frLang = (i18n.language || '').startsWith('fr');
  const savedInfo = contactInfo || { text_nl: '', text_fr: '' };
  const detailsRaw = frLang
    ? (savedInfo.text_fr || savedInfo.text_nl || DEFAULT_CONTACT_INFO.text_fr)
    : (savedInfo.text_nl || savedInfo.text_fr || DEFAULT_CONTACT_INFO.text_nl);
  const detailsHtml = sanitizeRichText(legacyContentToHtml(detailsRaw));

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-10" data-testid="contact-page">
      {/* HERO */}
      <section className="py-16 border-b border-border">
        <p className="overline mb-2">{t('contact.overline')}</p>
        <h1 className="text-5xl sm:text-6xl font-bold tracking-tight leading-[0.95] max-w-3xl">
          {t('contact.title')}
        </h1>
        <p className="mt-6 text-lg text-foreground/80 max-w-2xl leading-relaxed">
          {t('contact.subtitle')}
        </p>
      </section>

      {/* DETAILS + CONTACT FORM */}
      <section className="py-16 border-b border-border">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-12">
          {/* Details — beheerbaar tekstblok (admin-tabblad "Site"); leeg of
              nog niet opgeslagen → standaardwaarden uit contactDefaults. */}
          <div data-testid="contact-details">
            <p className="overline mb-4">{t('contact.details_overline')}</p>
            <h2 className="text-3xl font-bold tracking-tight mb-6">{t('contact.details_title')}</h2>
            <div
              className="text-foreground/80 text-sm leading-relaxed [&_p]:my-2 [&_strong]:text-foreground [&_a]:underline underline-offset-2"
              data-testid="contact-details-content"
              dangerouslySetInnerHTML={{ __html: detailsHtml }}
            />
          </div>

          {/* Contact form */}
          <div data-testid="contact-form-wrap">
            <p className="overline mb-4">{t('contact.form_overline')}</p>
            <h2 className="text-3xl font-bold tracking-tight mb-6">{t('contact.form_title')}</h2>

            {sent ? (
              <div
                className="border border-border bg-muted/40 px-5 py-6 text-sm"
                data-testid="contact-success"
              >
                <p className="font-medium text-foreground mb-1">{t('contact.success_title')}</p>
                <p className="text-foreground/70">{t('contact.success_body')}</p>
              </div>
            ) : (
              <form onSubmit={onSubmit} className="space-y-4" data-testid="contact-form">
                {/* Honeypot: onzichtbaar voor mensen, spambots vullen dit vaak automatisch in. */}
                <div className="absolute left-[-9999px] top-[-9999px] h-0 w-0 overflow-hidden" aria-hidden="true">
                  <label htmlFor="contact-website">Website</label>
                  <input
                    id="contact-website"
                    name="website"
                    type="text"
                    tabIndex={-1}
                    autoComplete="off"
                    value={form.website}
                    onChange={(e) => setForm({ ...form, website: e.target.value })}
                  />
                </div>
                <div>
                  <label className="overline block mb-2" htmlFor="contact-name">
                    {t('contact.field_name')}
                  </label>
                  <input
                    id="contact-name"
                    data-testid="contact-name-input"
                    type="text"
                    required
                    maxLength={100}
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    className="input-flat w-full"
                  />
                </div>
                <div>
                  <label className="overline block mb-2" htmlFor="contact-email">
                    {t('contact.field_email')}
                  </label>
                  <input
                    id="contact-email"
                    data-testid="contact-email-input"
                    type="email"
                    required
                    value={form.email}
                    onChange={(e) => setForm({ ...form, email: e.target.value })}
                    className="input-flat w-full"
                  />
                </div>
                <div>
                  <label className="overline block mb-2" htmlFor="contact-type">
                    {t('contact.field_type')}
                  </label>
                  <select
                    id="contact-type"
                    data-testid="contact-type-select"
                    value={type}
                    onChange={(e) => setType(e.target.value)}
                    className="input-flat w-full"
                  >
                    <option value="vraag">{t('contact.type_vraag')}</option>
                    <option value="aanbieden">{t('contact.type_aanbieden')}</option>
                    <option value="andere">{t('contact.type_andere')}</option>
                  </select>
                </div>
                <div>
                  <label className="overline block mb-2" htmlFor="contact-message">
                    {t('contact.field_message')}
                  </label>
                  <textarea
                    id="contact-message"
                    data-testid="contact-message-input"
                    required
                    maxLength={1000}
                    rows={6}
                    value={form.message}
                    onChange={(e) => setForm({ ...form, message: e.target.value })}
                    className="input-flat w-full resize-y"
                  />
                  <p className="text-xs text-muted-foreground mt-1">
                    {form.message.length}/1000
                  </p>
                </div>

                {/* Foto's: frontend uploadt naar Cloudinary (map in-limbo/contact)
                    vóór het versturen; de backend krijgt enkel de URL's. */}
                <div>
                  <label className="overline block mb-2" htmlFor="contact-photos">
                    {t('contact.photos_label')}
                  </label>
                  {type === 'aanbieden' && (
                    <p
                      className="text-sm text-foreground/80 border border-border bg-muted/40 px-3 py-2 mb-3"
                      data-testid="contact-photo-required-hint"
                    >
                      {t('contact.photo_required_hint')}
                    </p>
                  )}
                  <input
                    id="contact-photos"
                    ref={fileInputRef}
                    data-testid="contact-photos-input"
                    type="file"
                    accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
                    multiple
                    disabled={photoBusy || photos.length >= MAX_PHOTOS}
                    onChange={onPhotoSelect}
                    className="input-flat w-full"
                  />
                  <p className="text-xs text-muted-foreground mt-1">
                    {t('contact.photos_hint')}
                  </p>
                  {photoBusy && (
                    <p className="text-xs text-muted-foreground mt-1" data-testid="contact-photos-busy">
                      {t('contact.photos_uploading')}
                    </p>
                  )}
                  {photoError && (
                    <p className="text-sm text-destructive mt-2" data-testid="contact-photos-error">
                      {photoError}
                    </p>
                  )}
                  {photos.length > 0 && (
                    <div className="grid grid-cols-5 gap-2 mt-3" data-testid="contact-photo-previews">
                      {photos.map((url) => (
                        <div key={url} className="relative aspect-square bg-muted overflow-hidden group">
                          <img src={url} alt="" className="w-full h-full object-cover" />
                          <button
                            type="button"
                            onClick={() => removePhoto(url)}
                            aria-label={t('contact.photos_remove')}
                            data-testid={`contact-photo-remove-${photos.indexOf(url)}`}
                            className="absolute top-1 right-1 w-6 h-6 flex items-center justify-center bg-foreground/80 text-surface text-sm leading-none opacity-90 hover:opacity-100"
                          >
                            ×
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {error && (
                  <p className="text-sm text-destructive" data-testid="contact-error">
                    {error}
                  </p>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  data-testid="contact-submit-btn"
                  className="btn-primary disabled:opacity-50"
                >
                  {submitting ? t('contact.submitting') : t('contact.submit_btn')}
                </button>
              </form>
            )}
          </div>
        </div>
      </section>

      {/* NEWSLETTER */}
      <section className="py-16">
        <div className="max-w-2xl">
          <p className="overline mb-4">{t('contact.newsletter_overline')}</p>
          <h2 className="text-3xl font-bold tracking-tight mb-4">{t('contact.newsletter_title')}</h2>
          <p className="text-foreground/80 leading-relaxed mb-6">
            {t('contact.newsletter_subtitle')}
          </p>

          {nlDone ? (
            <div
              className="border border-border bg-muted/40 px-5 py-6 text-sm"
              data-testid="newsletter-success"
            >
              <p className="font-medium text-foreground mb-1">{t('contact.newsletter_success_title')}</p>
              <p className="text-foreground/70">{t('contact.newsletter_success_body')}</p>
            </div>
          ) : (
            <form
              onSubmit={onNewsletterSubmit}
              className="flex flex-col sm:flex-row gap-3"
              data-testid="newsletter-form"
            >
              {/* Honeypot: verborgen voor mensen, bots vullen alles in */}
              <input
                type="text"
                name="website"
                tabIndex={-1}
                autoComplete="off"
                aria-hidden="true"
                value={newsletterWebsite}
                onChange={(e) => setNewsletterWebsite(e.target.value)}
                className="hidden"
              />
              <input
                type="email"
                required
                value={newsletterEmail}
                onChange={(e) => setNewsletterEmail(e.target.value)}
                placeholder={t('contact.newsletter_email_placeholder')}
                data-testid="newsletter-email-input"
                className="input-flat flex-1"
              />
              <button
                type="submit"
                disabled={nlSubmitting}
                data-testid="newsletter-submit-btn"
                className="btn-primary disabled:opacity-50"
              >
                {nlSubmitting ? t('contact.submitting') : t('contact.newsletter_submit_btn')}
              </button>
            </form>
          )}

          {nlError && (
            <p className="mt-3 text-sm text-destructive" data-testid="newsletter-error">
              {nlError}
            </p>
          )}
        </div>
      </section>
    </div>
  );
}

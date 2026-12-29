import React, { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import Link from '@/components/LocalizedLink';
import { useTranslation } from 'react-i18next';
import { api, formatApiError } from '@/lib/api';
import { CATEGORY_COLORS, formatDateNL, displayDateFor } from './Nieuws';
import Lightbox from '@/components/Lightbox';
import { usePageMeta } from '@/components/DocumentMeta';
import { sanitizeRichText, legacyContentToHtml, hydrateRichTextEmbeds } from '@/lib/richtext';

export default function NieuwsDetail() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language?.startsWith('fr') ? 'fr' : 'nl';
  const { id } = useParams();
  const [post, setPost] = useState(null);
  const [error, setError] = useState('');
  const [lightboxIndex, setLightboxIndex] = useState(null);
  const contentRef = useRef(null);

  useEffect(() => {
    api.get(`/news/${id}`)
      .then(({ data }) => {
        if (data.postType === 'nieuws' && !data.languages?.includes(lang)) {
          setError(t('news.not_available_in_language'));
          return;
        }
        setPost(data);
      })
      .catch((e) => setError(formatApiError(e)));
  }, [id, lang, t]);

  const content = post
    ? (lang === 'fr' ? (post.contentFr || post.contentNl) : (post.contentNl || post.contentFr))
    : '';
  const title = post ? (lang === 'fr' ? (post.titleFr || post.titleNl) : (post.titleNl || post.titleFr)) : '';
  const availableLanguages = post ? (post.postType === 'nieuws' ? (post.languages || []) : ['nl', 'fr']) : [];
  usePageMeta({
    title,
    description: content,
    image: post?.photos?.[0] || post?.photo,
    type: 'article',
    availableLanguages,
    noindex: Boolean(error),
  });

  useEffect(() => {
    hydrateRichTextEmbeds(contentRef.current);
  }, [content]);

  if (error) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-24" data-testid="nieuws-detail-error">
        <p className="text-destructive">{error}</p>
        <Link to="/nieuws" className="industrial-link mt-4 inline-block">{t('news.back_to_news')}</Link>
      </div>
    );
  }

  if (!post) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-24 text-muted-foreground">{t('common.loading')}</div>
    );
  }

  const color = CATEGORY_COLORS[post.category] || CATEGORY_COLORS.nieuws;
  const label = t(`news.category_${post.category}`);
  const gallery = post.photos && post.photos.length > 0 ? post.photos : (post.photo ? [post.photo] : []);
  const { date, isEventDate } = displayDateFor(post);

  return (
    <article className="max-w-3xl mx-auto px-4 sm:px-6 py-12" data-testid="nieuws-detail-page">
      <Link
        to="/nieuws"
        className="industrial-link text-sm mb-8 inline-block"
        data-testid="nieuws-detail-back"
      >
        {t('news.back_to_news')}
      </Link>

      {gallery.length > 0 && (
        <div className="mb-10">
          <button
            type="button"
            onClick={() => setLightboxIndex(0)}
            className="block w-full aspect-[16/9] overflow-hidden cursor-zoom-in"
            data-testid="nieuws-detail-cover-button"
          >
            <img
              src={gallery[0]}
              alt={title}
              className="w-full h-full object-cover hover:scale-[1.02] transition-transform duration-300"
            />
          </button>
          {gallery.length > 1 && (
            <div className="grid grid-cols-4 sm:grid-cols-6 gap-2 mt-2">
              {gallery.slice(1).map((url, i) => (
                <button
                  type="button"
                  key={i}
                  onClick={() => setLightboxIndex(i + 1)}
                  className="aspect-square overflow-hidden cursor-zoom-in"
                  data-testid={`nieuws-detail-thumb-${i + 1}`}
                >
                  <img
                    src={url}
                    alt={`${t('news.gallery_photo_alt')} ${i + 2}`}
                    className="w-full h-full object-cover hover:scale-[1.05] transition-transform duration-300"
                  />
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {lightboxIndex !== null && (
        <Lightbox
          photos={gallery}
          index={lightboxIndex}
          onClose={() => setLightboxIndex(null)}
          onNavigate={setLightboxIndex}
        />
      )}

      <p className="flex items-center gap-3 text-xs uppercase tracking-widest mb-4">
        <span style={{ color }} data-testid="nieuws-detail-category">
          {label}
        </span>
        <span className="w-1 h-1 rounded-full bg-muted-foreground" />
        <span className="text-muted-foreground" data-testid="nieuws-detail-date">
          {isEventDate && <span className="font-medium text-foreground/70">{t('news.event_date_label')}: </span>}
          {formatDateNL(date)}
        </span>
      </p>

      <h1 className="text-4xl sm:text-5xl font-bold tracking-tight leading-[1.05] mb-10">
        {title}
      </h1>

      {post.partner && (
        <p className="text-sm text-muted-foreground -mt-6 mb-10" data-testid="nieuws-detail-partner">
          <Link to={`/organisaties/${post.partner.slug}`} className="industrial-link hover:underline">
            {post.partner.name}
          </Link>
        </p>
      )}

      <div
        ref={contentRef}
        className="richtext-content max-w-none text-foreground/85 leading-relaxed text-lg"
        data-testid="nieuws-detail-content"
        dangerouslySetInnerHTML={{ __html: sanitizeRichText(legacyContentToHtml(content)) }}
      />
    </article>
  );
}

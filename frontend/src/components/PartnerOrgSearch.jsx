import React, { useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';

export default function PartnerOrgSearch({ value, onChange }) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [open, setOpen] = useState(false);
  const boxRef = useRef(null);

  useEffect(() => {
    if (value) return undefined;
    if (query.trim().length < 2) { setResults([]); return undefined; }
    let cancel = false;
    const timer = setTimeout(async () => {
      try {
        const { data } = await api.get('/organisations/search', { params: { q: query.trim() } });
        if (!cancel) { setResults(data); setOpen(true); }
      } catch (_) { /* ignore */ }
    }, 250);
    return () => { cancel = true; clearTimeout(timer); };
  }, [query, value]);

  useEffect(() => {
    const onDocClick = (e) => {
      if (boxRef.current && !boxRef.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  if (value) {
    return (
      <div className="flex items-center gap-2" data-testid="partner-org-selected">
        <span className="border border-border px-3 py-1 text-sm inline-flex items-center gap-2">
          {value.name}
          <button
            type="button"
            onClick={() => { onChange(null); setQuery(''); setResults([]); }}
            className="text-muted-foreground hover:text-foreground"
            data-testid="partner-org-clear"
          >
            ×
          </button>
        </span>
      </div>
    );
  }

  return (
    <div ref={boxRef} className="relative">
      <input
        type="text"
        className="input-flat"
        placeholder="Zoek organisatie (vanaf 2 letters)..."
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onFocus={() => { if (results.length) setOpen(true); }}
        data-testid="partner-org-search"
      />
      {open && results.length > 0 && (
        <ul className="absolute z-20 left-0 right-0 bg-background border border-border max-h-60 overflow-y-auto" data-testid="partner-org-results">
          {results.map((o) => (
            <li key={o.id}>
              <button
                type="button"
                className="w-full text-left px-3 py-2 text-sm hover:bg-muted"
                onMouseDown={() => { onChange({ id: o.id, name: o.name }); setOpen(false); setQuery(''); setResults([]); }}
              >
                {o.name}
              </button>
            </li>
          ))}
        </ul>
      )}
      {open && query.trim().length >= 2 && results.length === 0 && (
        <p className="text-xs text-muted-foreground mt-1">Geen organisatie gevonden.</p>
      )}
    </div>
  );
}

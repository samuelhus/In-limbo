import React, { useEffect, useState } from 'react';
import { api } from '@/lib/api';

// Functievlaggen (tab 'Site' in het admin-paneel): schakelaars voor
// functionaliteit die eerst live getest wordt (dark mode). De publieke vlag
// (GET /features) bepaalt of bezoekers de toggle in de Header zien; de
// bezoekersthema-keuze zelf zit in contexts/ThemeContext.jsx.
export default function AdminFeatures() {
  const [darkModeEnabled, setDarkModeEnabled] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.get('/admin/features')
      .then(({ data }) => setDarkModeEnabled(!!data.dark_mode_enabled))
      .catch(() => {})
      .finally(() => setLoaded(true));
  }, []);

  const save = async (next) => {
    setSaving(true);
    setSaved(false);
    try {
      const { data } = await api.put('/admin/features', { dark_mode_enabled: next });
      setDarkModeEnabled(!!data.dark_mode_enabled);
      setSaved(true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-3" data-testid="admin-features">
      <label className="flex items-center gap-3 font-medium" data-testid="admin-features-darkmode">
        <input
          type="checkbox"
          checked={darkModeEnabled}
          disabled={!loaded || saving}
          onChange={(e) => save(e.target.checked)}
          data-testid="admin-features-darkmode-checkbox"
        />
        Dark mode zichtbaar voor bezoekers (test)
      </label>
      <p className="text-sm text-muted-foreground max-w-xl">
        Aan: bezoekers zien een zon/maan-knop in de header en kunnen zelf licht of donker kiezen.
        Uit: iedereen ziet de site in de lichte modus en de knop verdwijnt meteen.
      </p>
      {saved && (
        <p className="text-sm text-muted-foreground" data-testid="admin-features-saved">
          Opgeslagen.
        </p>
      )}
    </div>
  );
}

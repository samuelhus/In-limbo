import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';

// Dark mode (functievlag dark_mode_enabled uit GET /api/features, tab 'Site'
// in het admin-paneel). De toggle in de Header verschijnt enkel wanneer de
// admin de functie aanzet; zolang die uit staat, wordt licht afgedwongen —
// ook midden in een sessie, zodat het uitschakelen meteen overal doorwerkt.
// De keuze van de bezoeker (licht/donker) gaat naar localStorage en wint van
// de systeemvoorkeur: Samuel test de modus bewust handmatig.
const ThemeContext = createContext(null);

const STORAGE_KEY = 'il_theme';

export function ThemeProvider({ children }) {
  const [darkModeEnabled, setDarkModeEnabled] = useState(false);
  const [theme, setThemeState] = useState(() => {
    try {
      return localStorage.getItem(STORAGE_KEY) === 'dark' ? 'dark' : 'light';
    } catch {
      return 'light';
    }
  });

  useEffect(() => {
    let alive = true;
    api.get('/features')
      .then(({ data }) => { if (alive) setDarkModeEnabled(!!data.dark_mode_enabled); })
      .catch(() => { if (alive) setDarkModeEnabled(false); });
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkModeEnabled && theme === 'dark');
  }, [darkModeEnabled, theme]);

  const setTheme = useCallback((next) => {
    setThemeState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // localStorage kan geblokkeerd zijn (bv. privémodus) — de keuze werkt
      // dan gewoon niet persistent tussen laadbeurten, geen harde fout nodig.
    }
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeState((current) => {
      const next = current === 'dark' ? 'light' : 'dark';
      try {
        localStorage.setItem(STORAGE_KEY, next);
      } catch {
        // zie hierboven
      }
      return next;
    });
  }, []);

  return (
    <ThemeContext.Provider value={{ darkModeEnabled, theme, setTheme, toggleTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export const useTheme = () => useContext(ThemeContext);

import React from 'react';
import { useTheme } from '@/contexts/ThemeContext';
import logoWhite from '@/assets/logo-white.png';

const LOGO_URL = 'https://res.cloudinary.com/dbjizykvb/image/upload/v1782338137/logoil_uoqeoo.png';

export default function Logo({ className = '', size = 'md' }) {
  const heights = { sm: 'h-6', md: 'h-8', lg: 'h-12', xl: 'h-20' };
  // Donkere modus (functievlag dark_mode_enabled, zie ThemeContext): het
  // zwart-op-transparant logo is onzichtbaar op de donkere header/footer,
  // dus daar verschijnt de witte variant (zelfde vorm, alpha behouden).
  const { darkModeEnabled, theme } = useTheme();
  const src = darkModeEnabled && theme === 'dark' ? logoWhite : LOGO_URL;
  return (
    <img
      src={src}
      alt="in—limbo"
      className={`${heights[size] || heights.md} w-auto select-none ${className}`}
      draggable={false}
      data-testid="logo"
    />
  );
}

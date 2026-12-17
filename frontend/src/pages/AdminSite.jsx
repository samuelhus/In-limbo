import React from 'react';
import AdminSiteBanner from './admin/AdminSiteBanner';
import AdminContactInfo from './admin/AdminContactInfo';
import AdminFeatures from './admin/AdminFeatures';

// Tabblad "Site" in het admin-paneel: site-brede aankondigingsbanner +
// beheerbaar tekstblok met praktische informatie. Admin-pagina's zijn
// Nederlands, zoals de andere Admin*-pagina's.
export default function AdminSite() {
  return (
    <div className="space-y-12">
      <section data-testid="admin-site-banner-section">
        <h2 className="text-xl font-bold tracking-tight mb-4">Aankondigingsbanner</h2>
        <AdminSiteBanner />
      </section>
      <section data-testid="admin-site-contact-section" className="border-t border-border pt-10">
        <h2 className="text-xl font-bold tracking-tight mb-4">Praktische informatie</h2>
        <AdminContactInfo />
      </section>
      <section data-testid="admin-site-features-section" className="border-t border-border pt-10">
        <h2 className="text-xl font-bold tracking-tight mb-4">Functies (test)</h2>
        <AdminFeatures />
      </section>
    </div>
  );
}

# Organisatie-dossier: werkwijze voor Vibe Code-sessies

Veel organisaties vullen hun organisatiepagina (`MijnOrganisatie.jsx`, beheerd
via het admin-paneel in `AdminOrganisaties.jsx`) slecht of nauwelijks in. Omdat
de website-URL van een organisatie bijna altijd wel correct staat, kan in een
Vibe Code-sessie **handmatig** een dossier gegenereerd worden op basis van die
website: de agent leest de site en vult een dossier in volgens het format
hieronder, dat 1-op-1 overeenkomt met de velden van het admin-bewerkformulier.

Dit is bewust **geen automatisering in de app** (geen scraper-endpoint): de
agent doet het werk per organisatie in de sessie, en Samuel blijft altijd de
laatste stap — hij controleert het dossier, plakt het in het admin-formulier en
sluit zelf af.

## Werkwijze in een sessie

1. **Input van Samuel**: organisatienaam + website-URL (of enkel de naam — de
   agent zoekt de site via web search en bevestigt de URL eerst).
2. **Agent leest de website** (homepage en, indien nodig voor adres/beschrijving,
   de contact- of over-ons-pagina) en vult het dossier in.
3. **Agent levert het dossier** in het format hieronder, in het Nederlands.
4. **Samuel controleert** de inhoud, uploadt de voorgestelde foto's zelf via de
   foto-knop in het admin-formulier en plakt de tekstvelden over.
5. **Opslaan in het admin-paneel** gebeurt altijd door Samuel — de agent heeft
   geen toegang tot de productie-backend en stuurt niets rechtstreeks door.

## Dossier-format

```markdown
# Dossier: <organisatienaam>

- **Website:** <genormaliseerde URL, bv. https://example.org>

## Beschrijving
<Heldere NL-beschrijving (1–4 zinnen), in de toon van de bestaande
organisatiepagina's. Geen marketingpraat; wat doet de organisatie, voor wie,
waar in Brussel. Indien de site een FR-versie heeft: dezelfde tekst nogmaals
in het Frans, als commentaarregel eronder.>

## Adres
<Straat + nummer, postcode gemeente — zoals op de site (contactpagina).>

## Categorieën
<Geselecteerd uit de geldige sleutels, zie lijst hieronder — meerdere toegestaan.>

## Foto-kandidaten
1. <URL> — <wat het voorstelt, bv. og:image / logo / hero-foto>
2. <URL> — <...>

<Geen afbeeldingen gevonden? Zeg dat expliciet i.p.v. de sectie leeg te laten.>

## Onzekerheden
<Wat de agent niet kon verifiëren of moeilijk kon interpreteren — bv. meerdere
vestigingen, verouderde info op de site.>
```

## Regels voor de agent

- **Categorieën**: enkel waarden uit deze lijst (zelfde als `ORG_CATEGORIES`
  in `frontend/src/pages/admin/AdminOrganisaties.jsx` en `OrgCategory` in
  `backend/models.py`):
  `beeldende_kunsten`, `jeugdwerk`, `podiumkunsten`, `noodopvang`,
  `sociaal_werk`, `sport`, `educatie`, `ander`.
- **Beschrijving**: schrijf op basis van de inhoud van de site, kopieer geen
  meta-descriptions klakkeloos over als die rommelig of onvolledig zijn.
  Vermeld de naam van de organisatie niet onnodig vaak.
- **Foto's**: enkel directe afbeeldings-URL's voorstellen die publiek bereikbaar
  zijn. De agent kan ze **niet** zelf naar Cloudinary uploaden — Samuel doet de
  upload en selectie in het admin-formulier.
- **Niet verzinnen**: velden die niet verifieerbaar zijn op de site blijven
  leeg en komen onder "Onzekerheden".
- **Taal**: dossier en beschrijving in het Nederlands (primaire taal van het
  platform); Franse beschrijving alleen als die op de site beschikbaar is.

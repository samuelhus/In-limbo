// Standaardinhoud van het contactinfoblok op /contact — gebruikt als fallback
// wanneer de admin (nog) niets opgeslagen heeft in het admin-tabblad "Site".
// Dezelfde HTML dient als beginsituatie van de WYSIWYG-editors, zodat de
// admin de huidige gegevens kan aanpassen i.p.v. opnieuw te typen.
export const DEFAULT_CONTACT_INFO = {
  text_nl: [
    '<p><strong>Adres</strong></p>',
    '<p>Fernand Demetskaai 46<br>Anderlecht, Brussel</p>',
    '<p><strong>Openingsuren</strong></p>',
    '<p>Elke donderdag van 10 tot 16u</p>',
    '<p><strong>IBAN</strong></p>',
    '<p>BE76 7350 3121 5695<br>(mededeling: IN LIMBO)</p>',
    '<p><strong>KBO-nummer</strong></p>',
    '<p>846.221.169</p>',
    '<p>Donaties voor de werking zijn altijd welkom.</p>',
  ].join(''),
  text_fr: [
    '<p><strong>Adresse</strong></p>',
    '<p>Fernand Demetskaai 46<br>Anderlecht, Bruxelles</p>',
    '<p><strong>Heures d\'ouverture</strong></p>',
    '<p>Tous les jeudis de 10h à 16h</p>',
    '<p><strong>IBAN</strong></p>',
    '<p>BE76 7350 3121 5695<br>(communication : IN LIMBO)</p>',
    '<p><strong>Numéro BCE</strong></p>',
    '<p>846.221.169</p>',
    '<p>Les dons pour le fonctionnement sont toujours les bienvenus.</p>',
  ].join(''),
};

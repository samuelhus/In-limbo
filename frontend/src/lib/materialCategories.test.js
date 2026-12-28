import { MATERIAL_CATEGORIES, getSortedMaterialCategories } from './materialCategories';

describe('getSortedMaterialCategories', () => {
  it.each([
    ['nl', 'nl-BE'],
    ['fr', 'fr-BE'],
  ])('sorteert de hoofdcategorieën alfabetisch voor %s', (lang, locale) => {
    const sorted = getSortedMaterialCategories(lang);

    expect(sorted).toHaveLength(MATERIAL_CATEGORIES.length);
    for (let index = 1; index < sorted.length; index += 1) {
      const comparison = sorted[index - 1][lang].localeCompare(
        sorted[index][lang],
        locale,
        { sensitivity: 'base' }
      );
      expect(comparison).toBeLessThanOrEqual(0);
    }
  });

  it('gebruikt een verschillende volgorde voor het Nederlands en Frans', () => {
    const dutchOrder = getSortedMaterialCategories('nl').map((category) => category.key);
    const frenchOrder = getSortedMaterialCategories('fr').map((category) => category.key);

    expect(dutchOrder).not.toEqual(frenchOrder);
  });

  it('wijzigt de canonieke categorievolgorde niet', () => {
    const originalOrder = MATERIAL_CATEGORIES.map((category) => category.key);

    getSortedMaterialCategories('fr');

    expect(MATERIAL_CATEGORIES.map((category) => category.key)).toEqual(originalOrder);
  });

  it('valt terug op Nederlands bij een onbekende taal', () => {
    expect(getSortedMaterialCategories('de').map((category) => category.key)).toEqual(
      getSortedMaterialCategories('nl').map((category) => category.key)
    );
  });
});

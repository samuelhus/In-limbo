import { getContributionPath, getContributionRedirect } from './contributionPaths';

describe('contributionPaths', () => {
  it('gebruikt de Nederlandse slug voor het Nederlands', () => {
    expect(getContributionPath('nl')).toBe('/vrije-bijdrage');
    expect(getContributionRedirect('/vrije-bijdrage', 'nl')).toBeNull();
  });

  it('gebruikt de Franse slug voor het Frans', () => {
    expect(getContributionPath('fr')).toBe('/prix-libre');
    expect(getContributionRedirect('/prix-libre', 'fr')).toBeNull();
  });

  it('stuurt een Franse bezoeker van de Nederlandse slug naar prix-libre', () => {
    expect(getContributionRedirect('/vrije-bijdrage', 'fr')).toBe('/prix-libre');
  });

  it('stuurt een Nederlandse bezoeker van prix-libre naar vrije-bijdrage', () => {
    expect(getContributionRedirect('/prix-libre', 'nl')).toBe('/vrije-bijdrage');
  });

  it('valt terug op de Nederlandse slug bij een onbekende taal', () => {
    expect(getContributionRedirect('/prix-libre', 'de')).toBe('/vrije-bijdrage');
  });
});

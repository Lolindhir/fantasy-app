import { SeasonArchiveComponent } from './season-archive';
import type { PlayoffBracketView } from '../../utils/playoff-bracket-view.util';

describe('SeasonArchiveComponent bracketOf', () => {
  it('returns the bracket of exactly that season and null otherwise', () => {
    const component = new SeasonArchiveComponent();
    const view = { state: 'final' } as PlayoffBracketView;
    component.brackets = new Map([['2025', view]]);
    expect(component.bracketOf('2025')).toBe(view);
    expect(component.bracketOf('2024')).toBeNull();
    component.brackets = null;
    expect(component.bracketOf('2025')).toBeNull();
  });
});

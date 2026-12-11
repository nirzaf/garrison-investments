import { describe, expect, it } from 'vitest';

import { mergeProjectOptions, visibleProjectOptions } from './projectOptionSearch';

const options = [
  { id: '1', code: 'GI-101', name: 'Lusail Tower' },
  { id: '2', code: 'GI-202', name: 'West Bay Villas' },
  { id: '3', code: 'MEP-7', name: 'Airport Annex' }
];

describe('project option search', () => {
  it('matches code or name without caring about case', () => {
    expect(visibleProjectOptions(options, 'lusail', '').map((row) => row.id)).toEqual(['1']);
    expect(visibleProjectOptions(options, 'gi-2', '').map((row) => row.id)).toEqual(['2']);
    expect(visibleProjectOptions(options, '  ', '')).toBe(options);
  });

  it('keeps the chosen project in the list while searching', () => {
    expect(visibleProjectOptions(options, 'airport', '1').map((row) => row.id)).toEqual(['1', '3']);
  });

  it('adds projects found on the server without duplicating known ones', () => {
    const merged = mergeProjectOptions(options, [
      options[1], { id: '4', code: 'GI-404', name: 'Pearl Marina' }
    ]);
    expect(merged.map((row) => row.id)).toEqual(['1', '2', '3', '4']);
    expect(mergeProjectOptions(options, [options[0]])).toBe(options);
  });
});

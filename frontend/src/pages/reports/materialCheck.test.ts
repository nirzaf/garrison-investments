import { describe, expect, it } from 'vitest';

import { checkableMaterialLines, materialProblemText, materialWarningsByRow } from './materialCheck';

describe('material check helpers', () => {
  it('only sends complete rows and remembers which form row each came from', () => {
    const { lines, rowIndexes } = checkableMaterialLines([
      { material_name: '', unit: 'bag', quantity: '2' },
      { material_name: ' CEM-42 ', unit: ' bag ', quantity: '3' },
      { material_name: 'Sand', unit: 'm3', quantity: '0' },
      { material_name: 'Rebar', unit: 'kg', quantity: 12.5 }
    ]);
    expect(lines).toEqual([
      { material_name: 'CEM-42', unit: 'bag', quantity: '3' },
      { material_name: 'Rebar', unit: 'kg', quantity: '12.5' }
    ]);
    expect(rowIndexes).toEqual([1, 3]);
  });

  it('maps server problems back to the right rows, first problem wins', () => {
    const warnings = materialWarningsByRow(
      [
        { field: 'material_consumption[0]', message: 'item_not_found' },
        { field: 'material_consumption[1]', message: 'unit_mismatch' },
        { field: 'material_consumption[1]', message: 'insufficient_project_stock' },
        { field: 'project_id', message: 'item_not_found' }
      ],
      [1, 3]
    );
    expect(warnings).toEqual({
      1: materialProblemText('item_not_found'),
      3: materialProblemText('unit_mismatch')
    });
  });

  it('falls back to a general warning for an unknown problem', () => {
    expect(materialProblemText('something_new')).toMatch(/approval/i);
  });
});

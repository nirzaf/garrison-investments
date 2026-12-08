import { describe, expect, it } from 'vitest';

import { importSummaryFailureCode, importSummaryIssues } from './imports';

describe('import batch summaries', () => {
  it('keeps safe row and field guidance and drops unrecognized details', () => {
    const summary = {
      errors: [
        { row: 4, field: 'supplier_name', message: 'Referenced record not found.' },
        { row: 2, field: 'quantity', message: 'Must be a number.' },
        { row: 3, field: 'notes', message: 'Private value: confidential marker.' },
        { row: 50002, field: 'role', message: 'Your role cannot assign this role.' },
        { row: 1, field: 'temporary_password', message: 'Password must include a symbol.' },
        { row: 4, field: 'email<script>', message: 'Value is required.' }
      ],
      error_code: 'IMPORT_EXECUTION_FAILED',
      detail: 'confidential marker'
    };

    expect(importSummaryIssues(summary)).toEqual([
      { row: 4, field: 'supplier_name', message: 'Referenced record not found.' },
      { row: 2, field: 'quantity', message: 'Must be a number.' },
      { row: 1, field: 'temporary_password', message: 'Password must include a symbol.' }
    ]);
    expect(JSON.stringify(importSummaryIssues(summary))).not.toContain('confidential marker');
    expect(importSummaryFailureCode(summary)).toBe('IMPORT_EXECUTION_FAILED');
    expect(importSummaryFailureCode({ error_code: 'failed with private detail' })).toBeUndefined();
  });

  it('bounds retained row errors to the server import ceiling', () => {
    const summary = {
      errors: Array.from({ length: 1005 }, (_, index) => ({
        row: index + 1,
        field: 'email',
        message: 'Value is required.'
      }))
    };
    expect(importSummaryIssues(summary)).toHaveLength(1000);
  });
});

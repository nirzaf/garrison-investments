import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';

import { normalizeApiError } from '../../api/errors';
import { ApiErrorNotice } from './ApiErrorNotice';

describe('ApiErrorNotice', () => {
  it('shows a safe request reference for unknown failures without reflecting server details', () => {
    const error = normalizeApiError({
      isAxiosError: true,
      response: {
        status: 500,
        headers: { 'x-request-id': 'd2d71f80-8e01-4ab2-ae5f-78c80c4218ab' },
        data: { error_code: 'UNKNOWN', detail: 'private report contents' }
      }
    }, 'Unable to load the record.');

    const html = renderToStaticMarkup(<ApiErrorNotice error={error} />);
    expect(html).toContain('Support reference: d2d71f80-8e01-4ab2-ae5f-78c80c4218ab.');
    expect(html).not.toContain('private report contents');
  });
});

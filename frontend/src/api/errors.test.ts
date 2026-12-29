import { CanceledError } from 'axios';
import { describe, expect, it, vi } from 'vitest';

import { formatApiError, formatStoredApiError, normalizeApiError } from './errors';

describe('formatApiError', () => {
  const fallback = 'Unable to save.';
  const apiError = (detail: unknown) => ({ isAxiosError: true, response: { data: { detail } } });

  it('keeps the safe API cause and adds a recovery step', () => {
    expect(formatApiError(apiError('Payment exceeds the outstanding balance.'), fallback))
      .toContain('Payment exceeds the outstanding balance.');
    expect(formatApiError(apiError('Payment exceeds the outstanding balance.'), fallback))
      .toContain('Review the affected record or field and correct the issue before trying again.');
  });

  it('shows validation field names and messages without including submitted values', () => {
    const detail = [{ loc: ['body', 'entries', 0, 'count'], msg: 'Must be positive', input: -2 }];
    expect(formatApiError(apiError(detail), fallback)).toContain('entries.0.count: Must be positive');
    expect(formatApiError(apiError(detail), fallback)).toContain('Correct the highlighted fields and submit again.');
  });

  it('identifies worker workbook cells without displaying raw server details', () => {
    const error = { isAxiosError: true, response: { status: 422, data: {
      error_code: 'WORKER_IMPORT_INVALID_ROW',
      errors: [{ field: 'row[3].category_code', message: 'private value' }]
    } } };
    const message = formatApiError(error, fallback);
    expect(message).toBe(
      'Row 3, category_code: Use an active code from Worker categories. Correct the workbook and validate it again.'
    );
    expect(message).not.toContain('private value');
  });

  it('falls back when the response has no usable validation message', () => {
    expect(formatApiError(apiError([{ ctx: {} }]), fallback)).toBe(fallback);
    expect(formatApiError(new Error('network'), fallback)).toBe(fallback);
  });

  it('uses structured validation issues in the API error envelope', () => {
    const error = {
      isAxiosError: true,
      response: { data: {
        detail: 'One or more request fields are invalid.',
        error_code: 'VALIDATION_ERROR',
        errors: [{ loc: ['body', 'quantity'], msg: 'Must be positive' }]
      } }
    };
    expect(formatApiError(error, fallback)).toBe(
      'quantity: Must be positive Correct the fields and submit again.'
    );
  });

  it('explains a material mismatch without describing it as a stale approval', () => {
    const error = {
      isAxiosError: true,
      response: {
        status: 409,
        data: {
          detail: 'Daily report material consumption could not be fulfilled.',
          error_code: 'DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED',
          errors: [
            { field: 'material_consumption[0]', message: 'insufficient_project_stock' },
            { field: 'material_consumption[2]', message: 'unit_mismatch' },
          ],
        },
      },
    };
    const message = formatApiError(error, fallback);
    expect(message).toContain('Report approval was not recorded.');
    expect(message).toContain('Material line 1: exceeds the available project stock.');
    expect(message).toContain('Material line 3: uses a different unit than the inventory catalogue.');
    expect(message).toContain('Ask the inventory team to check active stock for this project.');
    expect(message).toContain('ask the report author to correct the material lines and resubmit.');
    expect(message).not.toContain('approval changed');
  });

  it('reserves stale approval guidance for the submitted revision conflict code', () => {
    const stale = {
      isAxiosError: true,
      response: { status: 409, data: {
        error_code: 'SUBMISSION_REVISION_CONFLICT',
        detail: 'private details'
      } }
    };
    expect(formatApiError(stale, fallback)).toContain('submission changed since you opened it');
    const unknown = {
      isAxiosError: true,
      response: { status: 409, data: { error_code: 'UNKNOWN_CONFLICT', detail: 'private details' } }
    };
    expect(formatApiError(unknown, fallback)).toContain('conflict without a recognized cause');
    expect(formatApiError(unknown, fallback)).not.toContain('approval changed');
    expect(formatApiError(unknown, fallback)).not.toContain('private details');
  });

  it('maps an unsupported supervisor date to safe server boundary guidance', () => {
    const error = {
      isAxiosError: true,
      response: { status: 409, data: {
        error_code: 'PREVIOUS_DATE_UPDATE_UNSUPPORTED',
        detail: 'The site update date is earlier than the permitted reporting period.',
        errors: [{
          field: 'update_date',
          message: 'The site update date is earlier than the permitted reporting period. The server business date is 2026-12-09; the earliest permitted date is 2026-12-08 in Asia/Qatar. No draft date or evidence was changed. If this is a legitimate late completion, contact Operations. Do not change the date unless it accurately reflects the work.'
        }]
      } }
    };
    expect(normalizeApiError(error, fallback).fieldIssues).toEqual([{
      field: 'update_date',
      message: 'Server business date: 2026-12-09. Earliest permitted reporting date: 2026-12-08 (Asia/Qatar). No draft date or evidence was changed. Contact Operations about legitimate late completion; do not change the date unless it accurately reflects the work.'
    }]);
    expect(formatApiError(error, fallback)).toContain('Contact Operations');
  });

  it('does not reflect untrusted supervisor date guidance', () => {
    const error = {
      isAxiosError: true,
      response: { status: 409, data: {
        error_code: 'PREVIOUS_DATE_UPDATE_UNSUPPORTED',
        detail: 'private date details',
        errors: [{ field: 'update_date', message: 'SENTINEL_PRIVATE_VALUE' }]
      } }
    };
    expect(normalizeApiError(error, fallback).fieldIssues).toEqual([{
      field: 'update_date',
      message: 'The reporting date is outside the permitted period. Check the server date guidance before saving.'
    }]);
    const message = formatApiError(error, fallback);
    expect(message).toContain('The reporting date is outside the permitted period.');
    expect(message).toContain('Contact Operations about legitimate late completion');
    expect(message).not.toContain('SENTINEL_PRIVATE_VALUE');
    expect(message).not.toContain('private date details');
  });

  it('explains a duplicate supervisor update without treating it as a revision conflict', () => {
    const duplicate = {
      isAxiosError: true,
      response: { status: 409, data: {
        error_code: 'SUPERVISOR_UPDATE_EXISTS',
        detail: 'private project and owner data'
      } }
    };
    const message = formatApiError(duplicate, fallback);
    expect(message).toContain('A second site update was not created.');
    expect(message).toContain('An update already exists for this project and reporting date.');
    expect(message).toContain('current entries and selected evidence are kept');
    expect(message).not.toContain('revision');
    expect(message).not.toContain('private project and owner data');
  });

  it('gives permission failures a safe recovery step and references unknown errors safely', () => {
    const permission = {
      isAxiosError: true,
      response: { status: 403, data: { error_code: 'PERMISSION_DENIED', detail: 'private' } }
    };
    expect(formatApiError(permission, fallback)).toContain('contact the person responsible for the workflow');
    const unknown = {
      isAxiosError: true,
      response: {
        status: 500,
        headers: { 'x-request-id': 'd2d71f80-8e01-4ab2-ae5f-78c80c4218ab' },
        data: { error_code: 'UNKNOWN', detail: 'sensitive report content' }
      }
    };
    expect(formatApiError(unknown, fallback)).toContain(
      'Support reference: d2d71f80-8e01-4ab2-ae5f-78c80c4218ab.'
    );
    expect(formatApiError(unknown, fallback)).not.toContain('sensitive report content');
    expect(formatStoredApiError({ status: 422, code: 'VALIDATION_ERROR' }, fallback))
      .toContain('Correct the fields and submit again.');
  });

  it('maps field and message entries without reflecting untrusted details', () => {
    const error = {
      isAxiosError: true,
      response: { status: 422, data: {
        detail: 'private internal detail',
        error_code: 'BOQ_DUPLICATE_ITEM_CODE',
        errors: [{ field: 'boq_items.2.item_code', message: 'private value' }, null]
      } }
    };
    expect(normalizeApiError(error, fallback)).toMatchObject({
      code: 'BOQ_DUPLICATE_ITEM_CODE',
      fieldIssues: [{ field: 'boq_items.2.item_code', message: 'BOQ item codes must be unique.' }],
      retryable: false
    });
    expect(formatApiError(error, fallback)).not.toContain('private');
  });

  it('keeps unknown failures and out-of-scope records concealed', () => {
    expect(normalizeApiError({
      isAxiosError: true, response: { data: { error_code: 'UNRECOGNIZED', detail: 'private' } }
    }, fallback).message).toBe(fallback);
    expect(normalizeApiError({
      isAxiosError: true, response: { status: 404, data: { detail: 'foreign record' } }
    }, fallback).message).toBe('This page or record is unavailable.');
  });

  it('uses safe workflow codes before a 404 status and keeps protected record lookups concealed', () => {
    const error = (code: string) => ({
      isAxiosError: true,
      response: { status: 404, data: { error_code: code, detail: 'private detail' } }
    });
    expect(formatApiError(error('IMPORT_UNKNOWN'), fallback)).toContain(
      'Choose a template shown in the import page.'
    );
    expect(formatApiError(error('EMPLOYEE_PROFILE_NOT_LINKED'), fallback)).toContain(
      'Submit an HR access request or ask HR to confirm the account link.'
    );
    expect(normalizeApiError(error('PROJECT_NOT_FOUND'), fallback).message)
      .toBe('This page or record is unavailable.');
    expect(formatApiError(error('PROJECT_NOT_FOUND'), fallback)).not.toContain('private detail');
  });

  it('explains upload storage failure and inactive project assignment without a blind retry', () => {
    const error = (code: string, status: number) => ({
      isAxiosError: true,
      response: { status, data: { error_code: code, detail: 'private detail' } }
    });
    expect(formatApiError(error('FILE_STORAGE_UNAVAILABLE', 503), fallback)).toContain(
      'verify its state before retrying.'
    );
    expect(formatApiError(error('USER_INACTIVE', 409), fallback)).toContain(
      'Ask an authorized administrator to review the account before continuing.'
    );
  });

  it('preserves vetted validation guidance without reflecting arbitrary server detail', () => {
    const issue = (status: number, code: string, detail: string) => formatApiError({
      isAxiosError: true, response: { status, data: { error_code: code, detail } }
    }, fallback);
    expect(issue(422, 'APP_ERROR', 'The birth date cannot be in the future.'))
      .toContain('The birth date cannot be in the future.');
    expect(issue(422, 'APP_ERROR', 'The birth date cannot be in the future.'))
      .toContain('Review the affected record or field and correct the issue before trying again.');
    expect(issue(409, 'PAYROLL_EXAMPLE_MISMATCH', 'Worked example 2 differs from the payroll calculation.'))
      .toContain('Worked example 2 differs from the payroll calculation.');
    expect(issue(422, 'APP_ERROR', 'Internal profile value at /store/private-record'))
      .toContain('Check the highlighted fields.');
    expect(issue(422, 'APP_ERROR', 'Internal profile value at /store/private-record'))
      .toContain('Correct the fields and submit again.');
    expect(issue(429, 'UNRECOGNIZED', 'Private rate limit metadata')).toContain('Too many requests.');
    expect(issue(503, 'UNRECOGNIZED', 'Private storage error'))
      .toContain('The portal could not complete the request.');
  });

  it.each([401, 403, 404, 409, 422, 408, 429, 500])('sets HTTP %s recoverability without exposing details', (status) => {
    const result = normalizeApiError({ isAxiosError: true, response: {
      status, data: { detail: 'private server content', error_code: 'OTHER' }
    } }, fallback);
    expect(result.status).toBe(status);
    expect(result.retryable).toBe([408, 429, 500].includes(status));
    expect(result.resolution).not.toBe('');
    expect(JSON.stringify(result)).not.toContain('private server content');
  });

  it('suppresses aborts and unifies 404 guidance even with known codes or field issues', () => {
    for (const error of [new CanceledError('private'), new DOMException('private', 'AbortError')]) {
      expect(normalizeApiError(error, fallback)).toMatchObject({ cancelled: true, message: '', retryable: false });
    }
    const missing = (data: unknown) => normalizeApiError({ isAxiosError: true, response: { status: 404, data } }, fallback);
    const { code, ...display } = missing({ error_code: 'PROJECT_NOT_FOUND', errors: [{ field: 'member', message: 'private' }] });
    expect(code).toBe('PROJECT_NOT_FOUND');
    expect({ ...display, code: null }).toEqual(missing({}));
  });

  it('parses a bounded deadline and defers retries for a longer valid wait', () => {
    const now = Date.UTC(2026, 10, 30);
    const clock = vi.spyOn(Date, 'now').mockReturnValue(now);
    const limited = (header: string) => normalizeApiError({ isAxiosError: true, response: {
      status: 429, headers: { 'retry-after': header }
    } }, fallback);
    try {
      expect(limited('17').retryAfter).toBe(now + 17000);
      expect(limited(new Date(now + 19000).toUTCString()).retryAfter).toBe(now + 19000);
      expect(limited('90000')).toMatchObject({ retryable: true, retryAfterTooLong: true });
      expect(limited('private').retryAfter).toBeUndefined();
    } finally {
      clock.mockRestore();
    }
  });

  it('rejects unsafe paths and keeps at most 50 issues', () => {
    const normalizeFields = (errors: unknown[]) => normalizeApiError({ isAxiosError: true, response: {
      status: 422, data: { errors }
    } }, fallback).fieldIssues;
    expect(normalizeFields([
      { loc: ['body', { toString: () => { throw new Error('must not coerce'); } }], msg: 'x' },
      { loc: ['body', 'valid', '__proto__'], msg: 'x' },
      { field: 'items.2abc', message: 'x' },
      { field: 'items[0]/private', message: 'x' }
    ])).toEqual([]);
    expect(normalizeFields(Array.from({ length: 60 }, (_, index) => ({
      loc: ['body', 'items', index], msg: 'x', type: 'missing'
    })))).toHaveLength(50);
  });
});

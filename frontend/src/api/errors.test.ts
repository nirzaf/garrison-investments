import { CanceledError } from 'axios';
import { describe, expect, it, vi } from 'vitest';

import { formatApiError, normalizeApiError } from './errors';

describe('formatApiError', () => {
  const fallback = 'Unable to save.';
  const apiError = (detail: unknown) => ({ isAxiosError: true, response: { data: { detail } } });

  it('shows the API message without changing the wording', () => {
    expect(formatApiError(apiError('Payment exceeds the outstanding balance.'), fallback)).toBe(
      'Payment exceeds the outstanding balance.'
    );
  });

  it('shows validation field names and messages without including submitted values', () => {
    const detail = [{ loc: ['body', 'entries', 0, 'count'], msg: 'Must be positive', input: -2 }];
    expect(formatApiError(apiError(detail), fallback)).toBe('entries.0.count: Must be positive');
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
    expect(formatApiError(error, fallback)).toBe('quantity: Must be positive');
  });

  it('shows safe report material line errors after stock approval is blocked', () => {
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
    expect(formatApiError(error, fallback)).toBe(
      'Material line 1: available project stock is insufficient. Material line 3: unit does not match the inventory item.'
    );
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

  it('preserves vetted validation guidance without reflecting arbitrary server detail', () => {
    const issue = (status: number, code: string, detail: string) => formatApiError({
      isAxiosError: true, response: { status, data: { error_code: code, detail } }
    }, fallback);
    expect(issue(422, 'APP_ERROR', 'The birth date cannot be in the future.'))
      .toBe('The birth date cannot be in the future.');
    expect(issue(409, 'PAYROLL_EXAMPLE_MISMATCH', 'Worked example 2 differs from the payroll calculation.'))
      .toBe('Worked example 2 differs from the payroll calculation.');
    expect(issue(422, 'APP_ERROR', 'Internal profile value at /store/private-record'))
      .toBe('Check the highlighted fields.');
    expect(issue(429, 'UNRECOGNIZED', 'Private rate limit metadata')).toBe('Too many requests.');
    expect(issue(503, 'UNRECOGNIZED', 'Private storage error')).toBe('The portal could not complete the request.');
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

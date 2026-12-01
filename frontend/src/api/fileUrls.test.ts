import { AxiosError, CanceledError, type AxiosRequestConfig } from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { fetchDocumentPdf, fetchKnownProtectedContent, fetchProtectedDocument } from './fileUrls';
import { normalizeApiError } from './errors';

const get = vi.hoisted(() => vi.fn());
const scope = vi.hoisted(() => ({ namespace: 'test', ownerUserId: 'user', generation: 1 }));
vi.mock('./client', () => ({
  apiClient: { get }, EXPORT_TIMEOUT_MS: 180_000, sessionRequestConfig: () => ({})
}));
vi.mock('./browserSession', () => ({ getBrowserSession: () => ({ scope }) }));

const documentId = '74310f71-3738-4a50-af0d-cce26fc886bf';
const versionId = '561fb82c-8d62-4e2e-85fa-e910a3e406e1';
const path = `/documents/${documentId}/download/content?version_id=${versionId}`;
const locator = { url: `/api/v1${path}`, expires_in_seconds: 0, requires_auth: true };

function mockTransfer() {
  let config: AxiosRequestConfig;
  let close: () => void;
  get.mockImplementationOnce((_path: string, request: AxiosRequestConfig) => {
    config = request;
    return new Promise((resolve, reject) => {
      const cancel = () => reject(new CanceledError());
      request.signal?.addEventListener?.('abort', cancel);
      close = () => {
        request.signal?.removeEventListener?.('abort', cancel);
        resolve({ data: new Blob(['data']), headers: {} });
      };
    });
  });
  return {
    complete: () => close(),
    progress: (loaded: number) => config.onDownloadProgress?.({ loaded, bytes: loaded, lengthComputable: false })
  };
}

afterEach(() => vi.useRealTimers());

describe('protected content locators', () => {
  it.each([
    'https://files.example.test' + locator.url,
    '//files.example.test' + locator.url,
    locator.url.replace(versionId, documentId),
    locator.url + '&another=true'
  ])('rejects an unexpected path before attaching authentication', async (url) => {
    const previous = get.mock.calls.length;
    await expect(fetchProtectedDocument({ ...locator, url }, documentId, versionId))
      .rejects.toThrow('Invalid file reference');
    expect(get).toHaveBeenCalledTimes(previous);
  });

  it('rejects legacy or malformed locators', () => {
    expect(() => fetchKnownProtectedContent({ ...locator, requires_auth: false }, path, 10))
      .toThrow('Invalid file reference');
  });

  it('fetches bytes through the authenticated client without following redirects', async () => {
    const blob = new Blob(['synthetic content']);
    get.mockResolvedValueOnce({
      data: blob,
      headers: { 'content-disposition': "attachment; filename*=UTF-8''test%20evidence.pdf" }
    });
    await expect(fetchProtectedDocument(locator, documentId, versionId)).resolves.toEqual({
      blob, filename: 'test evidence.pdf'
    });
    expect(get).toHaveBeenLastCalledWith(path, expect.objectContaining({
      adapter: 'fetch', responseType: 'blob', fetchOptions: { redirect: 'error' },
      timeout: 0, 'axios-retry': { retries: 0 }
    }));
  });

  it('shows safe guidance when an available locator becomes archived before the content request', async () => {
    const payload = { error_code: 'DOCUMENT_VERSION_ARCHIVED', detail: 'private-provider-marker' };
    const failure = Object.assign(new AxiosError(), {
      response: { status: 409, data: new Blob([JSON.stringify(payload)], { type: 'application/json' }) }
    });
    get.mockRejectedValueOnce(failure);

    await expect(fetchProtectedDocument(locator, documentId, versionId)).rejects.toBe(failure);
    expect(normalizeApiError(failure, 'Download failed')).toMatchObject({
      message: 'Archived — contact an administrator.', retryable: false, status: 409
    });
    expect(normalizeApiError(failure, 'Download failed').message).not.toContain('private-provider-marker');
  });

  it('allows a progressing transfer past the default client timeout and releases both timers', async () => {
    vi.useFakeTimers();
    const transfer = mockTransfer();
    const onProgress = vi.fn();
    const result = fetchProtectedDocument(locator, documentId, versionId, undefined, onProgress);
    await vi.advanceTimersByTimeAsync(20_000);
    transfer.progress(1);
    await vi.advanceTimersByTimeAsync(20_000);
    transfer.complete();
    await expect(result).resolves.toMatchObject({ filename: 'evidence' });
    expect(onProgress).toHaveBeenCalledWith({ received: 1, total: undefined });
    expect(vi.getTimerCount()).toBe(0);
  });

  it('stops a stalled transfer even when duplicate progress events arrive', async () => {
    vi.useFakeTimers();
    const transfer = mockTransfer();
    const result = expect(fetchProtectedDocument(locator, documentId, versionId))
      .rejects.toThrow('No file bytes arrived for 30 seconds');
    transfer.progress(1);
    await vi.advanceTimersByTimeAsync(20_000);
    transfer.progress(1);
    await vi.advanceTimersByTimeAsync(10_000);
    await result;
    expect(vi.getTimerCount()).toBe(0);
  });

  it('enforces the absolute deadline even while bytes arrive', async () => {
    vi.useFakeTimers();
    const transfer = mockTransfer();
    const result = expect(fetchProtectedDocument(locator, documentId, versionId))
      .rejects.toThrow('The download reached its time limit');
    for (let step = 1; step < 30; step += 1) {
      await vi.advanceTimersByTimeAsync(20_000);
      transfer.progress(step);
    }
    await vi.advanceTimersByTimeAsync(20_000);
    await result;
    expect(vi.getTimerCount()).toBe(0);
  });

  it('preserves explicit cancellation and the file size limit', async () => {
    vi.useFakeTimers();
    mockTransfer();
    const controller = new AbortController();
    const canceled = expect(fetchProtectedDocument(locator, documentId, versionId, controller.signal))
      .rejects.toBeInstanceOf(CanceledError);
    controller.abort();
    await canceled;

    const transfer = mockTransfer();
    const tooLarge = expect(fetchProtectedDocument(locator, documentId, versionId))
      .rejects.toThrow('The file exceeds the allowed size');
    transfer.progress(60 * 1024 * 1024 + 1);
    await tooLarge;
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe('generated document content', () => {
  const options = { disposition: 'attachment' as const, signal: new AbortController().signal };
  const resource = `/quotations/${documentId}/record-summary.pdf`;

  it.each([
    `https://other.example.test${resource}`,
    `${resource}?return=https://other.example.test`,
    '/quotations/not-a-uuid/record-summary.pdf'
  ])('rejects an unrecognized document path before making a request', async (path) => {
    const previous = get.mock.calls.length;
    await expect(fetchDocumentPdf(path, options)).rejects.toThrow('Invalid document reference');
    expect(get).toHaveBeenCalledTimes(previous);
  });

  it('checks the authenticated response type, byte signature and checksum', async () => {
    const blob = new Blob(['%PDF-1.4\nsynthetic'], { type: 'application/pdf' });
    const headers = { 'content-type': 'application/pdf', 'content-length': String(blob.size) };
    get.mockResolvedValueOnce({ data: blob, headers: { ...headers, 'x-document-sha256': '0'.repeat(64) } });
    await expect(fetchDocumentPdf(resource, options)).rejects.toThrow('checksum did not match');
    get.mockResolvedValueOnce({ data: blob, headers: { ...headers, 'content-type': 'text/html' } });
    await expect(fetchDocumentPdf(resource, options)).rejects.toThrow('could not be read');
    const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()));
    get.mockResolvedValueOnce({
      data: blob, headers: {
        ...headers, 'x-document-sha256': Array.from(hash, (byte) =>
          byte.toString(16).padStart(2, '0')).join('')
      }
    });
    await expect(fetchDocumentPdf(resource, options)).resolves.toMatchObject({ blob });
    expect(get).toHaveBeenLastCalledWith(`${resource}?disposition=attachment`,
      expect.objectContaining({ fetchOptions: { redirect: 'error' }, 'axios-retry': { retries: 0 } }));
  });
});

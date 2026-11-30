import { describe, expect, it, vi } from 'vitest';

import { fetchKnownProtectedContent, fetchProtectedDocument } from './fileUrls';

const get = vi.hoisted(() => vi.fn());
const scope = vi.hoisted(() => ({ namespace: 'test', ownerUserId: 'user', generation: 1 }));
vi.mock('./client', () => ({ apiClient: { get }, sessionRequestConfig: () => ({}) }));
vi.mock('./browserSession', () => ({ getBrowserSession: () => ({ scope }) }));

const documentId = '74310f71-3738-4a50-af0d-cce26fc886bf';
const versionId = '561fb82c-8d62-4e2e-85fa-e910a3e406e1';
const path = `/documents/${documentId}/download/content?version_id=${versionId}`;
const locator = { url: `/api/v1${path}`, expires_in_seconds: 0, requires_auth: true };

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
      adapter: 'fetch', responseType: 'blob', fetchOptions: { redirect: 'error' }
    }));
  });
});

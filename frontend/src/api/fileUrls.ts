import { CanceledError } from 'axios';

import { getBrowserSession } from './browserSession';
import { apiClient, sessionRequestConfig } from './client';
import { sameScope } from './offlineDb';

export async function fetchProtectedPhoto(
  photoId: string,
  variant: 'download' | 'thumbnail',
  signal: AbortSignal
): Promise<{ blob: Blob; filename: string }> {
  verifyFileRecordId(photoId);
  return fetchAuthenticatedContent(`/photos/${photoId}/${variant}/content`, 10 * 1024 * 1024, signal);
}

const uuid = '[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}';
const documentLocator = new RegExp(
  `^/api/v1/documents/(${uuid})/download/content[?]version_id=(${uuid})$`, 'i'
);

export async function fetchProtectedDocument(
  link: { url: string; requires_auth?: boolean; expires_in_seconds?: number },
  documentId: string,
  versionId?: string,
  signal?: AbortSignal
) {
  const selected = documentLocator.exec(link.url);
  if (!selected || selected[1] !== documentId || (versionId && selected[2] !== versionId) ||
      link.requires_auth !== true || link.expires_in_seconds !== 0) {
    throw new Error('Invalid file reference.');
  }
  return fetchAuthenticatedContent(link.url.slice('/api/v1'.length), 60 * 1024 * 1024, signal);
}

export function fetchKnownProtectedContent(
  link: { url: string; requires_auth?: boolean; expires_in_seconds?: number },
  expectedPath: string,
  sizeLimit: number,
  signal?: AbortSignal
) {
  if (link.url !== `/api/v1${expectedPath}` ||
      link.requires_auth !== true || link.expires_in_seconds !== 0) {
    throw new Error('Invalid file reference.');
  }
  return fetchAuthenticatedContent(expectedPath, sizeLimit, signal);
}

export function verifyFileRecordId(id: string) {
  if (!new RegExp(`^${uuid}$`, 'i').test(id)) throw new Error('Invalid file reference.');
}

async function fetchAuthenticatedContent(path: string, sizeLimit: number, signal?: AbortSignal) {
  const session = getBrowserSession();
  if (!session) throw new CanceledError('The portal session changed.');
  const limit = new AbortController();
  const response = await apiClient.get<Blob>(path, {
    ...sessionRequestConfig(session.scope),
    signal: signal ? AbortSignal.any([signal, limit.signal]) : limit.signal,
    adapter: 'fetch',
    fetchOptions: { redirect: 'error' },
    responseType: 'blob',
    onDownloadProgress: ({ total, loaded }) => {
      if ((total ?? 0) > sizeLimit || loaded > sizeLimit) limit.abort();
    }
  });
  if (signal?.aborted || !sameScope(getBrowserSession()?.scope, session.scope)) {
    throw new CanceledError('The portal session changed.');
  }
  if (response.data.size === 0 || response.data.size > sizeLimit) {
    throw new Error('The file could not be read.');
  }
  const disposition = response.headers['content-disposition'];
  const encoded = typeof disposition === 'string'
    ? /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1] : undefined;
  return { blob: response.data, filename: encoded ? decodeURIComponent(encoded) : 'evidence' };
}

export function downloadProtectedBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = [...filename].map((character) => (
    character < ' ' || character === String.fromCharCode(127) ||
    character === '/' || character === '\\' ? '_' : character
  )).join('');
  link.click();
  // Allow the browser to consume the download before releasing the temporary URL.
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

import { CanceledError, isAxiosError } from 'axios';

import { getBrowserSession } from './browserSession';
import { apiClient, EXPORT_TIMEOUT_MS, sessionRequestConfig } from './client';
import { sameScope } from './offlineDb';

export type ContentProgress = { received: number; total?: number };
export class ProtectedContentError extends Error {}
const STALL_TIMEOUT_MS = 30_000;
const CONTENT_TIMEOUT_MS = 600_000;
const MIB = 1024 * 1024;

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
  signal?: AbortSignal,
  onProgress?: (progress: ContentProgress) => void
) {
  const selected = documentLocator.exec(link.url);
  if (!selected || selected[1] !== documentId || (versionId && selected[2] !== versionId) ||
      link.requires_auth !== true || link.expires_in_seconds !== 0) {
    throw new Error('Invalid file reference.');
  }
  return fetchAuthenticatedContent(
    link.url.slice('/api/v1'.length), 60 * 1024 * 1024, signal, onProgress
  );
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

type PdfTransfer = {
  generated: boolean;
  filename: string;
  body?: object;
};

async function fetchAuthenticatedContent(
  path: string, sizeLimit: number, signal?: AbortSignal,
  onProgress?: (progress: ContentProgress) => void, pdf?: PdfTransfer
) {
  const session = getBrowserSession();
  if (!session) throw new CanceledError('The portal session changed.');
  const transfer = new AbortController();
  let lastBytes = 0;
  let failure: string | undefined;
  function stop(reason: string) {
    if (transfer.signal.aborted) return;
    failure = reason;
    transfer.abort();
  }
  const stalled = () => stop('No file bytes arrived for 30 seconds. Start a new download when your connection is ready.');
  // A synchronous render may use the server's full queue and render budget before its first byte.
  let idle = setTimeout(stalled, pdf?.generated ? EXPORT_TIMEOUT_MS : STALL_TIMEOUT_MS);
  const deadline = setTimeout(
    () => stop('The download reached its time limit.'),
    pdf?.generated ? EXPORT_TIMEOUT_MS : CONTENT_TIMEOUT_MS
  );
  try {
    const config = {
      ...sessionRequestConfig(session.scope),
      signal: signal ? AbortSignal.any([signal, transfer.signal]) : transfer.signal,
      timeout: 0,
      'axios-retry': { retries: 0 },
      adapter: 'fetch',
      fetchOptions: { redirect: 'error' },
      responseType: 'blob' as const,
      onDownloadProgress: ({ total, loaded }: { total?: number; loaded: number }) => {
        if ((total ?? 0) > sizeLimit || loaded > sizeLimit) {
          stop('The file exceeds the allowed size.');
          return;
        }
        if (signal?.aborted || transfer.signal.aborted ||
            !sameScope(getBrowserSession()?.scope, session.scope) || loaded <= lastBytes) return;
        lastBytes = loaded;
        clearTimeout(idle);
        idle = setTimeout(stalled, STALL_TIMEOUT_MS);
        onProgress?.({ received: loaded, total });
      }
    };
    const response = pdf?.body
      ? await apiClient.post<Blob>(path, pdf.body, config)
      : await apiClient.get<Blob>(path, config);
    if (signal?.aborted || !sameScope(getBrowserSession()?.scope, session.scope)) {
      throw new CanceledError('The portal session changed.');
    }
    if (transfer.signal.aborted) throw new CanceledError();
    if (response.data.size === 0 || response.data.size > sizeLimit) {
      throw new Error('The file could not be read.');
    }
    const blob = response.data;
    const sourceDigest = response.headers['x-document-digest'];
    if (pdf) {
      const type = response.headers['content-type'];
      const length = response.headers['content-length'];
      if (
        typeof type !== 'string' || type.split(';')[0].trim().toLowerCase() !== 'application/pdf' ||
        (typeof length === 'string' && /^\d+$/.test(length) && Number(length) !== blob.size) ||
        await blob.slice(0, 5).text() !== '%PDF-'
      ) throw new ProtectedContentError('The PDF returned by the server could not be read.');

      const checksum = response.headers['x-document-sha256'];
      if (checksum !== undefined) {
        const computed = new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()));
        const hex = Array.from(computed, (byte) => byte.toString(16).padStart(2, '0')).join('');
        if (hex !== checksum) throw new ProtectedContentError('The PDF checksum did not match.');
      }
      if (
        signal?.aborted || transfer.signal.aborted ||
        !sameScope(getBrowserSession()?.scope, session.scope)
      ) throw new CanceledError('The portal session changed.');
    }
    const disposition = response.headers['content-disposition'];
    const encoded = typeof disposition === 'string'
      ? /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1] : undefined;
    return {
      blob,
      filename: encoded ? decodeURIComponent(encoded) : pdf?.filename ?? 'evidence',
      ...(pdf && typeof sourceDigest === 'string' && /^[0-9a-f]{64}$/.test(sourceDigest)
        ? { sourceDigest } : {})
    };
  } catch (error) {
    if (signal?.aborted || !sameScope(getBrowserSession()?.scope, session.scope)) throw new CanceledError();
    if (failure) throw new ProtectedContentError(failure);
    if (isAxiosError(error) && error.response?.data instanceof Blob) {
      const body = error.response.data;
      let envelope: unknown;
      if (body.size <= 16_384 && body.type.startsWith('application/json')) {
        try {
          envelope = JSON.parse(await body.text()) as unknown;
        } catch {
          // Keep the status and let the normalizer use its generic error.
        }
      }
      if (signal?.aborted || !sameScope(getBrowserSession()?.scope, session.scope)) throw new CanceledError();
      error.response.data = envelope;
    }
    throw error;
  } finally {
    clearTimeout(idle);
    clearTimeout(deadline);
  }
}

const readPdfPath = new RegExp(
  `^/(?:export/(?:management-summary|project-progress\\.pdf)|` +
  `projects/${uuid}/(?:boq|status)\\.pdf|reports/${uuid}/(?:pdf|evidence\\.pdf)|` +
  `supervisor-updates/${uuid}/pdf|inventory/(?:stock\\.pdf|(?:requests|movements|registrations)/${uuid}/pdf)|` +
  `finance/invoices/${uuid}(?:/payments/${uuid})?/record\\.pdf|` +
  `hr/(?:me/(?:payslips|letters)/${uuid}/pdf|employees/${uuid}/letters/${uuid}/pdf|` +
  `payroll/runs/${uuid}/summary\\.pdf|site-attendance/report\\.pdf|reports/summary\\.pdf)|` +
  `quotations/${uuid}/(?:record-summary\\.pdf|attachments/${uuid}/content))$`, 'i'
);
const previewPdfPath = new RegExp(
  `^/(?:quotations/${uuid}|hr/offers/${uuid})/pdf/preview$`, 'i'
);

export type PdfDisposition = 'inline' | 'attachment';
export type PdfFile = { blob: Blob; filename: string; sourceDigest?: string };

export async function fetchDocumentPdf(
  path: string,
  {
    disposition, signal, onProgress, filename = 'document.pdf', params, body
  }: {
    disposition: PdfDisposition;
    signal: AbortSignal;
    onProgress?: (progress: ContentProgress) => void;
    filename?: string;
    params?: Record<string, string | number | boolean | readonly string[] | undefined>;
    body?: object;
  }
): Promise<PdfFile> {
  if (!(body ? previewPdfPath : readPdfPath).test(path)) {
    throw new ProtectedContentError('Invalid document reference.');
  }
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(params ?? {})) {
    if (typeof value === 'undefined') continue;
    if (Array.isArray(value)) {
      value.forEach((entry) => query.append(name, entry));
    } else {
      query.set(name, String(value));
    }
  }
  query.set('disposition', disposition);
  const retained = path.endsWith('/content') || /^\/reports\/[^/]+\/pdf$/.test(path);
  return fetchAuthenticatedContent(
    `${path}?${query}`, (path.endsWith('/content') ? 60 : 20) * MIB, signal, onProgress,
    { generated: !retained, filename, body }
  );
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

import { useEffect, useRef, useState } from 'react';

import { getBrowserSession, onBrowserSessionCleared } from '../../api/browserSession';
import { isAccessDenied, normalizeApiError, type NormalizedApiError } from '../../api/errors';
import { downloadProtectedBlob, fetchDocumentPdf } from '../../api/fileUrls';
import type { ContentProgress, PdfDisposition, PdfFile } from '../../api/fileUrls';
import { sameScope, type OfflineScope } from '../../api/offlineDb';
import { ApiErrorNotice } from './ApiErrorNotice';
import { Button } from './Button';
import { Dialog } from './Dialog';

type Props = {
  label: string;
  authorized: boolean;
  sourceIdentity: string;
  ownerScope?: OfflineScope;
  load: (disposition: PdfDisposition, signal: AbortSignal, progress: (p: ContentProgress) => void) => Promise<PdfFile>;
  preview?: boolean;
  download?: boolean;
  onClose?: () => void;
  onCancel?: () => void;
  onDenied?: () => void;
};

export function PdfDocumentActions(props: Props) {
  const scope = getBrowserSession()?.scope;
  if (!scope || !props.authorized || (props.ownerScope && !sameScope(scope, props.ownerScope))) {
    return null;
  }
  return (
    <DocumentControls
      {...props}
      key={JSON.stringify([scope.namespace, scope.ownerUserId, scope.generation, props.sourceIdentity])}
      ownerScope={scope}
    />
  );
}

type RecordProps = Omit<Props, 'load'> &
  Pick<Parameters<typeof fetchDocumentPdf>[1], 'params' | 'body' | 'filename'> & { path: string };

export function PdfRecordActions({ path, params, body, filename, ...props }: RecordProps) {
  return <PdfDocumentActions {...props} load={(disposition, signal, onProgress) =>
    fetchDocumentPdf(path, { disposition, signal, onProgress, params, body, filename })} />;
}

function DocumentControls({
  label, load, ownerScope, preview = true, download = true, onClose, onCancel, onDenied
}: Props & { ownerScope: OfflineScope }) {
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<ContentProgress>();
  const [file, setFile] = useState<(PdfFile & { url: string }) | null>(null);
  const [error, setError] = useState<NormalizedApiError>();
  const request = useRef<AbortController | null>(null);
  const objectUrl = useRef<string | null>(null);
  const previewTrigger = useRef<HTMLButtonElement | null>(null);

  useEffect(() => () => {
    request.current?.abort();
    if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
  }, []);

  useEffect(() => {
    if (!busy && !file) return;
    function clear() {
      request.current?.abort();
      request.current = null;
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = null;
      setFile(null);
      setBusy(false);
      setProgress(undefined);
      setError(undefined);
    }
    const unsubscribe = onBrowserSessionCleared(clear);
    window.addEventListener('offline', clear);
    return () => {
      unsubscribe();
      window.removeEventListener('offline', clear);
    };
  }, [busy, file]);

  async function start(disposition: PdfDisposition) {
    if (request.current || !sameScope(getBrowserSession()?.scope, ownerScope)) return;
    setError(undefined);
    if (!navigator.onLine) {
      setError({
        code: 'PDF_OFFLINE', message: 'Connect to prepare this PDF.',
        reason: 'The document needs a current authorized connection.',
        resolution: 'Reconnect and select the document action again.',
        fieldIssues: [], retryable: false
      });
      return;
    }
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setProgress(undefined);
    try {
      const result = await load(disposition, controller.signal, setProgress);
      if (controller.signal.aborted || !sameScope(getBrowserSession()?.scope, ownerScope)) return;
      if (disposition === 'attachment') {
        downloadProtectedBlob(result.blob, result.filename);
      } else {
        if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
        const url = URL.createObjectURL(result.blob);
        objectUrl.current = url;
        setFile({ ...result, url });
      }
    } catch (failure) {
      if (controller.signal.aborted) return;
      if (isAccessDenied(failure)) onDenied?.();
      setError(normalizeApiError(failure, 'Could not prepare the PDF.'));
    } finally {
      if (request.current === controller) {
        request.current = null;
        setBusy(false);
      }
    }
  }

  function cancel() {
    request.current?.abort();
    request.current = null;
    setBusy(false);
    onCancel?.();
  }

  function close() {
    if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
    objectUrl.current = null;
    setFile(null);
    onClose?.();
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        {preview && (
          <Button disabled={busy} aria-label={`Preview ${label}`} onClick={(event) => {
            previewTrigger.current = event.currentTarget;
            void start('inline');
          }}>
            Preview {label}
          </Button>
        )}
        {download && (
          <Button disabled={busy} aria-label={`Download ${label}`} onClick={() => void start('attachment')}>
            Download {label}
          </Button>
        )}
        {busy && <Button variant="ghost" onClick={cancel}>Cancel</Button>}
        {busy && (
          <progress aria-label="PDF transfer" value={progress?.total ? progress.received : undefined} max={progress?.total} />
        )}
      </div>
      {error && <ApiErrorNotice error={error} />}
      {file && (
        <Dialog open onClose={close} returnFocus={previewTrigger} title={`Preview ${label}`}>
          <p className="break-words text-sm">{file.filename}</p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <a className="button-secondary" href={file.url} target="_blank" rel="noopener noreferrer">
              Open prepared PDF
            </a>
            <Button onClick={() => downloadProtectedBlob(file.blob, file.filename)}>Save PDF</Button>
          </div>
        </Dialog>
      )}
    </div>
  );
}

import { useEffect, useState } from 'react';

import { onBrowserSessionCleared } from '../../api/browserSession';
import { formatApiError } from '../../api/errors';
import { fetchProtectedPhoto } from '../../api/fileUrls';
import { Dialog } from '../shared/Dialog';

export function PhotoPreview({ id, onClose }: { id: string; onClose: () => void }) {
  const [source, setSource] = useState<string>();
  const [error, setError] = useState<string>();

  useEffect(() => {
    let controller: AbortController;
    let objectUrl: string | undefined;
    let sessionEnded = false;
    function clear() {
      controller?.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      objectUrl = undefined;
    }
    function refresh() {
      if (sessionEnded) return;
      clear();
      controller = new AbortController();
      const { signal } = controller;
      setSource(undefined);
      setError(undefined);
      void fetchProtectedPhoto(id, 'thumbnail', signal).then(({ blob }) => {
        if (signal.aborted) return;
        objectUrl = URL.createObjectURL(blob);
        setSource(objectUrl);
      }).catch((failure) => {
        if (!signal.aborted) setError(formatApiError(failure, 'Unable to open this preview.'));
      });
    }
    const unsubscribe = onBrowserSessionCleared(() => {
      sessionEnded = true;
      clear();
      setSource(undefined);
      setError('This preview is unavailable. Sign in again to continue.');
    });
    refresh();
    window.addEventListener('focus', refresh);
    window.addEventListener('online', refresh);
    return () => {
      unsubscribe();
      window.removeEventListener('focus', refresh);
      window.removeEventListener('online', refresh);
      clear();
    };
  }, [id]);

  return <Dialog open onClose={onClose} title="Photo preview">
    {source ? <img src={source} alt="Evidence photo" className="max-h-[65vh] max-w-full" />
      : error ? <p role="alert">{error}</p> : <p role="status">Loading preview…</p>}
    <button type="button" className="form-button" onClick={onClose}>Close preview</button>
  </Dialog>;
}

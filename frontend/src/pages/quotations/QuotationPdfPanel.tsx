import { useQuery } from '@tanstack/react-query';
import { useEffect, useEffectEvent, useId, useRef, useState } from 'react';

import { onBrowserSessionCleared } from '../../api/browserSession';
import { isAccessDenied, normalizeApiError, type NormalizedApiError } from '../../api/errors';
import { fetchDocumentPdf, ProtectedContentError } from '../../api/fileUrls';
import {
  generateQuotationPdf,
  listQuotationAttachments,
  type Quotation,
  type QuotationPdfComposition,
  type QuotationPdfGenerateRequest
} from '../../api/quotations';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import { Button } from '../../components/shared/Button';
import { PdfDocumentActions } from '../../components/shared/PdfDocumentActions';
import { recordHelp } from '../../guidance/content/records';

type Line = QuotationPdfComposition['lines'][number] & { key: number };
type SaveStatus = 'idle' | 'saving' | 'checking' | 'unconfirmed';
const emptyLine = { description: '', unit: '', quantity: '', unit_rate: '', discount_amount: '' };
const numericFields = { quantity: 'Quantity', unit_rate: 'Unit rate', discount_amount: 'Discount' } as const;
const fieldLabels = { 'composition.lines': 'Quotation items', 'composition.valid_until': 'Valid until' };

export function QuotationPdfComposer({
  record, onClose, onSaved, onRefresh
}: {
  record?: Quotation;
  onClose: () => void;
  onSaved: (version: number) => void;
  onRefresh: () => void;
}) {
  const title = useId();
  const heading = useRef<HTMLHeadingElement>(null);
  const nextLine = useRef(1);
  const [lines, setLines] = useState<Line[]>([{ ...emptyLine, key: 0 }]);
  const [details, setDetails] = useState({
    client_address: '', client_reference: '', valid_until: '', terms: '', notes: '', tax_amount: ''
  });
  const [editVersion, setEditVersion] = useState(0);
  const [preview, setPreview] = useState<{ digest: string; revision: number; editVersion: number }>();
  const [confirmed, setConfirmed] = useState(false);
  const [saveStatus, setSaveStatus] = useState<SaveStatus>('idle');
  const [error, setError] = useState<NormalizedApiError>();
  const active = useRef<AbortController | null>(null);
  const attempt = useRef<{ key: string; body: QuotationPdfGenerateRequest } | null>(null);
  const recordId = record?.can_edit ? record.id : undefined;
  const checking = saveStatus === 'checking';
  const busy = checking || saveStatus === 'saving';
  const uncertain = checking || saveStatus === 'unconfirmed';

  useEffect(() => {
    if (recordId) heading.current?.focus({ preventScroll: true });
  }, [recordId]);

  useEffect(() => {
    function onOffline() {
      if (!attempt.current) return;
      active.current?.abort();
      active.current = null;
      setSaveStatus('checking');
    }
    const stop = onBrowserSessionCleared(() => {
      attempt.current = null;
      active.current?.abort();
    });
    window.addEventListener('offline', onOffline);
    return () => {
      stop();
      window.removeEventListener('offline', onOffline);
      active.current?.abort();
    };
  }, []);

  const announceRecoveredSave = useEffectEvent(onSaved);
  const closeOnAccessLoss = useEffectEvent(() => {
    onClose();
    onRefresh();
  });

  useEffect(() => {
    const submission = attempt.current;
    if (!checking || !recordId || !submission || !navigator.onLine) return;
    const { expected_revision, preview_digest } = submission.body;
    const controller = new AbortController();
    active.current = controller;

    async function checkSavedVersions(quotationId: string) {
      try {
        const history = await listQuotationAttachments(quotationId, 0, controller.signal);
        if (controller.signal.aborted) return;
        const saved = history.items.find((version) =>
          version.source_kind === 'generated' &&
          version.generated_from_revision === expected_revision &&
          version.generation_digest === preview_digest
        );
        if (saved) {
          attempt.current = null;
          announceRecoveredSave(saved.version);
          return;
        }
      } catch (failure) {
        if (controller.signal.aborted) return;
        if (isAccessDenied(failure)) {
          closeOnAccessLoss();
          return;
        }
        setError(normalizeApiError(failure, 'Could not check whether the quotation PDF was saved.'));
      }
      setSaveStatus('unconfirmed');
    }

    void checkSavedVersions(recordId);
    return () => {
      controller.abort();
      if (active.current === controller) active.current = null;
    };
  }, [checking, recordId]);

  const composition: QuotationPdfComposition = {
    ...details,
    client_address: details.client_address || null,
    client_reference: details.client_reference || null,
    valid_until: details.valid_until || null,
    notes: details.notes || null,
    lines: lines.map(({ description, unit, quantity, unit_rate, discount_amount }) =>
      ({ description, unit, quantity, unit_rate, discount_amount }))
  };
  const complete = lines.every((line) => Object.keys(emptyLine).every(
    (field) => line[field as keyof typeof emptyLine].trim()
  )) && Boolean(details.tax_amount.trim());
  const ready = preview && preview.revision === record?.record_revision && preview.editVersion === editVersion;

  function edited() {
    setEditVersion((value) => value + 1);
    setConfirmed(false);
    setError(undefined);
  }

  async function save() {
    if (active.current || !navigator.onLine || !record?.can_edit) return;
    if (!attempt.current) {
      if (!ready || !confirmed) return;
      attempt.current = {
        key: crypto.randomUUID(),
        body: {
          composition, expected_revision: record.record_revision, preview_digest: preview.digest
        }
      };
    }
    const submission = attempt.current;
    const controller = new AbortController();
    active.current = controller;
    setSaveStatus('saving');
    setError(undefined);
    try {
      const result = await generateQuotationPdf(record.id, submission.body, submission.key, controller.signal);
      if (!controller.signal.aborted) {
        attempt.current = null;
        onSaved(result.generated_attachment.version);
      }
    } catch (failure) {
      if (controller.signal.aborted) return;
      if (isAccessDenied(failure)) {
        onClose();
        onRefresh();
        return;
      }
      const problem = normalizeApiError(failure, 'Could not confirm that the quotation PDF was saved.');
      setError(problem);
      if (problem.status === undefined || problem.status >= 500 || problem.status === 408) {
        setSaveStatus('checking');
      } else {
        attempt.current = null;
        setSaveStatus('idle');
        setPreview(undefined);
        setConfirmed(false);
        if (problem.status === 409) onRefresh();
      }
    } finally {
      if (active.current === controller) active.current = null;
    }
  }

  // Keep the draft and save attempt in memory while the register rechecks access.
  if (!record?.can_edit) return null;

  return (
    <section aria-labelledby={title} className="space-y-4 rounded-lg border border-theme-border bg-theme-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h2 id={title} ref={heading} tabIndex={-1} className="break-words font-semibold">
            Compose PDF for {record.quotation_number}
          </h2>
          <HelpTooltip topic={recordHelp.quotationPdfPreview} />
        </div>
        <Button onClick={onClose} disabled={busy || uncertain}>Close composer</Button>
      </div>
      <p className="text-sm">Saved amount {record.currency} {record.amount} · {record.quotation_date}</p>
      <fieldset disabled={busy || uncertain} className="min-w-0 space-y-3">
        <legend className="font-semibold">Client details and items</legend>
        <div className="grid gap-3 sm:grid-cols-2">
          {([
            ['client_address', 'Client address', 500], ['client_reference', 'Client reference', 120],
            ['valid_until', 'Valid until', 10], ['tax_amount', 'Tax amount', 15]
          ] as const).map(([field, label, length]) => (
            <label key={field} className="min-w-0 text-sm">
              {label}
              <input
                className="form-field mt-1 w-full"
                type={field === 'valid_until' ? 'date' : 'text'}
                min={field === 'valid_until' ? record.quotation_date : undefined}
                inputMode={field === 'tax_amount' ? 'decimal' : undefined}
                maxLength={length}
                value={details[field]}
                onChange={(event) => {
                  setDetails({ ...details, [field]: event.target.value });
                  edited();
                }}
              />
            </label>
          ))}
        </div>
        {lines.map((line, index) => (
          <fieldset key={line.key} className="min-w-0 rounded-lg border border-theme-border p-3">
            <legend className="px-2 text-sm font-medium">Item {index + 1}</legend>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {([
                ['description', 'Description', 500], ['unit', 'Unit', 30],
                ...Object.entries(numericFields).map(([field, name]) => [field, name, 15] as const)
              ] as readonly (readonly [keyof typeof emptyLine, string, number])[]).map(([field, label, length]) => (
                <label key={field} className="min-w-0 text-sm">
                  {label}
                  <input
                    className="form-field mt-1 w-full"
                    inputMode={field in numericFields ? 'decimal' : undefined}
                    maxLength={length}
                    value={line[field]}
                    onChange={(event) => {
                      setLines(lines.map((value) => value.key === line.key
                        ? { ...value, [field]: event.target.value } : value));
                      edited();
                    }}
                  />
                </label>
              ))}
            </div>
            {lines.length > 1 && (
              <Button className="mt-3" onClick={() => {
                setLines(lines.filter((value) => value.key !== line.key));
                edited();
              }}>Remove item {index + 1}</Button>
            )}
          </fieldset>
        ))}
        <Button disabled={lines.length === 100} onClick={() => {
          setLines([...lines, { ...emptyLine, key: nextLine.current++ }]);
          edited();
        }}>Add item</Button>
        {(['terms', 'notes'] as const).map((field) => (
          <label key={field} className="block text-sm">
            {field === 'terms' ? 'Terms' : 'Notes'}
            <textarea className="form-field mt-1 w-full" value={details[field]}
              maxLength={field === 'terms' ? 4000 : 1000} onChange={(event) => {
                setDetails({ ...details, [field]: event.target.value });
                edited();
              }}
            />
          </label>
        ))}
      </fieldset>
      {error && <ApiErrorNotice error={error} fieldLabels={fieldLabels} />}
      <PdfDocumentActions
        label="itemized quotation PDF" download={false}
        authorized={record.can_edit && complete && !uncertain && !busy}
        sourceIdentity={`${record.id}:${record.record_revision}:${editVersion}`}
        onDenied={() => { onClose(); onRefresh(); }}
        load={async (disposition, signal, onProgress) => {
          const file = await fetchDocumentPdf(`/quotations/${record.id}/pdf/preview`, {
            disposition, signal, onProgress,
            body: { composition, expected_revision: record.record_revision }
          });
          if (!file.sourceDigest) throw new ProtectedContentError('The preview could not be verified.');
          setPreview({ digest: file.sourceDigest, revision: record.record_revision, editVersion });
          setConfirmed(false);
          return file;
        }}
      />
      {ready && !uncertain && (
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input type="checkbox" checked={confirmed} disabled={busy}
            onChange={(event) => setConfirmed(event.target.checked)} />
          I reviewed the preview and want to save a new PDF version.
        </label>
      )}
      {checking && <p role="status">Checking whether the quotation PDF was saved…</p>}
      {saveStatus === 'unconfirmed' && (
        <p role="status">The save outcome is unconfirmed. Retry the same request to check it.</p>
      )}
      <Button variant="primary" loading={busy} disabled={!uncertain && !(ready && confirmed)}
        onClick={() => void save()}>
        {uncertain ? 'Retry the same save' : 'Generate and save PDF'}
      </Button>
    </section>
  );
}

export function QuotationPdfHistory({
  record, ownerId, onClose
}: { record: Quotation; ownerId: string; onClose: () => void }) {
  const [offset, setOffset] = useState(0);
  const files = useQuery({
    queryKey: ['quotation-pdf-history', ownerId, record.id, record.record_revision, offset],
    queryFn: ({ signal }) => listQuotationAttachments(record.id, offset, signal)
  });
  const authorized = !files.isError;
  return (
    <section className="space-y-3 rounded-lg border border-theme-border bg-theme-card p-4"
      aria-label="Quotation PDF history">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="font-semibold">PDF history for {record.quotation_number}</h2>
          <HelpTooltip topic={recordHelp.quotationPdfHistory} authorized={authorized} />
        </div>
        <Button onClick={onClose}>Close history</Button>
      </div>
      <PdfDocumentActions label="record summary PDF" authorized={authorized}
        sourceIdentity={`${record.id}:${record.record_revision}:summary`}
        load={(disposition, signal, onProgress) => fetchDocumentPdf(
          `/quotations/${record.id}/record-summary.pdf`, { disposition, signal, onProgress }
        )}
      />
      {files.isPending && <p role="status">Loading retained versions…</p>}
      {files.isError && <ApiErrorNotice error={normalizeApiError(files.error, 'Could not load PDF history.')} />}
      {files.isSuccess && files.data.items.length === 0 && <p>No PDF versions have been saved.</p>}
      {files.isSuccess && files.data.items.map((file) => (
        <div key={file.id} className="flex flex-wrap items-center justify-between gap-2 border-t border-theme-border py-2">
          <p className="min-w-0 break-words text-sm">
            Version {file.version} · {file.source_kind === 'generated' ? 'Generated' : 'Uploaded'} · {file.original_name}
            {file.generated_from_revision && ` · Source revision ${file.generated_from_revision}`}
          </p>
          <PdfDocumentActions label={`version ${file.version} PDF`} authorized={authorized}
            sourceIdentity={file.id}
            load={(disposition, signal, onProgress) => fetchDocumentPdf(
              `/quotations/${record.id}/attachments/${file.id}/content`, { disposition, signal, onProgress }
            )}
          />
        </div>
      ))}
      {files.isSuccess && (offset > 0 || files.data.total > 20) && (
        <nav className="flex flex-wrap items-center gap-2" aria-label="PDF history pages">
          <Button disabled={!offset} onClick={() => setOffset(offset - 20)}>Previous versions</Button>
          <Button disabled={offset + 20 >= files.data.total} onClick={() => setOffset(offset + 20)}>
            Next versions
          </Button>
        </nav>
      )}
    </section>
  );
}

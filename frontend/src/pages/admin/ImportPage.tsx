import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Download, Upload } from 'lucide-react';

import {
  downloadTemplate,
  getImportBatchStatus,
  importTemplatesFor,
  importSummaryFailureCode,
  importSummaryIssues,
  listImportBatches,
  previewImport,
  runImportAsync,
  runImport,
  type ImportPreview,
  type ImportRunResult
} from '../../api/imports';
import { formatApiError, formatStoredApiError } from '../../api/errors';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useAuth } from '../../context/useAuth';
import { Pagination } from '../../components/shared/Pagination';
import { PageGuide } from '../../components/help/PageGuide';
import { accountGuides, accountHelp } from '../../guidance/content/account';
import { HelpTooltip } from '../../components/help/HelpTooltip';

const BATCH_PAGE_SIZE = 25;

function batchStatusTone(status: string): 'success' | 'warning' | 'danger' {
  if (status === 'completed') return 'success';
  if (status === 'failed') return 'danger';
  return 'warning';
}

function resultBannerClass(status: string): string {
  if (status === 'completed') {
    return 'alert-success rounded-lg border border-[var(--status-success-border)] p-4 text-sm';
  }
  if (status === 'failed') {
    return 'alert-error rounded-lg border border-[var(--status-error-border)] p-4 text-sm';
  }
  return 'rounded-lg border border-theme-border bg-theme-card p-4 text-sm text-theme-text-primary';
}

export function ImportPage() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const templates = importTemplatesFor(user?.permissions ?? []);
  const [template, setTemplate] = useState(templates[0]);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [result, setResult] = useState<ImportRunResult | null>(null);
  const [batchId, setBatchId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submissionKey = useRef<string>(null);
  const failedImportIssues = result?.status === 'failed' ? importSummaryIssues(result.summary) : [];
  const [batchOffset, setBatchOffset] = useState(0);
  const batches = useQuery({
    queryKey: ['import-batches', batchOffset],
    queryFn: () => listImportBatches({ limit: BATCH_PAGE_SIZE, offset: batchOffset })
  });

  useEffect(() => {
    if (!batchId || !result || (result.status !== 'queued' && result.status !== 'processing')) {
      return;
    }
    let cancelled = false;
    const timer = window.setInterval(() => {
      void (async () => {
        try {
          const next = await getImportBatchStatus(batchId);
          if (cancelled) return;
          setError(null);
          setResult(next);
          if (next.status !== 'queued' && next.status !== 'processing') {
            void queryClient.invalidateQueries({ queryKey: ['import-batches'] });
          }
        } catch (failure) {
          if (cancelled) return;
          setError(formatApiError(failure, 'Unable to refresh import status.'));
        }
      })();
    }, 2000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [batchId, queryClient, result]);

  async function previewSelected() {
    if (!file || busy) return;
    clearImportState();
    setBusy(true);
    try {
      setPreview(await previewImport(template, file));
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to validate import file.'));
    } finally {
      setBusy(false);
    }
  }

  async function runSelected() {
    if (!file || !preview?.valid || busy) return;
    setError(null);
    setBatchId(null);
    setResult(null);
    setBusy(true);
    try {
      const key = (submissionKey.current ??= crypto.randomUUID());
      const batch = await runImport(template, file, key);
      setResult(batch);
      if (batch.status === 'queued' || batch.status === 'processing') setBatchId(batch.batch_id);
      void batches.refetch();
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to run import.'));
    } finally {
      setBusy(false);
    }
  }

  async function runAsyncSelected() {
    if (!file || !preview?.valid || busy) return;
    setError(null);
    setBatchId(null);
    setResult(null);
    setBusy(true);
    try {
      const key = (submissionKey.current ??= crypto.randomUUID());
      const queued = await runImportAsync(template, file, key);
      setBatchId(queued.batch_id);
      setResult(queued);
      void batches.refetch();
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to queue import.'));
    } finally {
      setBusy(false);
    }
  }

  async function refreshBatch() {
    if (!batchId || busy) return;
    setError(null);
    setBusy(true);
    try {
      setResult(await getImportBatchStatus(batchId));
      void batches.refetch();
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to refresh import status.'));
    } finally {
      setBusy(false);
    }
  }

  function clearImportState() {
    setPreview(null);
    setResult(null);
    setBatchId(null);
    setError(null);
  }

  async function downloadSelectedTemplate() {
    setError(null);
    try {
      const blob = await downloadTemplate(template);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${template}.csv`;
      link.click();
      window.URL.revokeObjectURL(url);
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to download import template.'));
    }
  }

  return (
    <section className="space-y-6">
      <div>
        <p className="text-sm font-medium text-brand-600">Admin</p>
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <h1 className="text-2xl font-semibold text-theme-text-primary">Data Imports</h1>
          <PageGuide guide={accountGuides.imports} steps={['template', 'preview', preview?.valid && 'run']} />
        </div>
      </div>

      <div className="rounded-lg border border-theme-border bg-theme-card p-4">
        <div className="grid gap-3 md:grid-cols-[220px_1fr_auto_auto]">
          <select
            aria-label="Import template"
            className="form-field"
            disabled={busy}
            onChange={(event) => {
              setTemplate(event.target.value);
              submissionKey.current = null;
              clearImportState();
            }}
            value={template}
          >
            {templates.map((name) => (
              <option key={name} value={name}>
                {name.replace('_', ' ')}
              </option>
            ))}
          </select>
          <input
            accept=".csv,.xlsx"
            aria-label="Import file"
            className="form-field"
            disabled={busy}
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              submissionKey.current = null;
              clearImportState();
            }}
            type="file"
          />
          <button
            className="button-secondary gap-2"
            onClick={() => void downloadSelectedTemplate()}
            type="button"
          >
            <Download className="h-4 w-4" />
            Template
          </button>
          <button
            className="form-button gap-2"
            disabled={!file || busy}
            onClick={() => void previewSelected()}
            type="button"
          >
            <Upload className="h-4 w-4" />
            Preview
          </button>
        </div>
        <div className="mt-2 text-xs text-theme-text-muted">
          Limits: max 30 MiB per file, up to 50,000 data rows, 64 KiB per cell, and up to 1,000 validation error details shown per run.
        </div>
      </div>

      {error ? <p role="alert" className="alert-error rounded-md px-3 py-2 text-sm">{error}</p> : null}

      {preview ? (
        <div className="rounded-lg border border-theme-border bg-theme-card p-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-theme-text-primary">Validation preview</h3>
              <p className="text-sm text-theme-text-muted">{preview.row_count} rows checked.</p>
            </div>
            <StatusBadge tone={preview.valid ? 'success' : 'warning'}>
              {preview.valid
                ? 'valid'
                : preview.errors_truncated && preview.total_error_count
                  ? `Showing first ${preview.errors.length} of ${preview.total_error_count} errors`
                  : `${preview.total_error_count ?? preview.errors.length} errors`}
            </StatusBadge>
          </div>
          {preview.errors.length > 0 ? (
            <div className="mt-4 divide-y divide-theme-border">
              {preview.errors.map((item) => (
                <p
                  className="py-2 text-sm text-[var(--status-error-text)]"
                  key={`${item.row}-${item.field}`}
                >
                  Row {item.row}, {item.field}: {item.message}
                </p>
              ))}
            </div>
          ) : (
            <div className="mt-4 flex flex-wrap gap-3">
              <button
                className="form-button"
                disabled={busy}
                onClick={() => void runSelected()}
                type="button"
              >
                Run import
              </button>
              <button
                className="rounded-md border border-theme-border px-4 py-2 text-sm font-semibold text-theme-text-secondary"
                disabled={busy}
                onClick={() => void runAsyncSelected()}
                type="button"
              >
                Queue async import
              </button>
              <HelpTooltip topic={accountHelp.asyncImport} />
            </div>
          )}
        </div>
      ) : null}

      {result ? (
        <div className={resultBannerClass(result.status)}>
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <span>
              Import {result.status}: {result.row_count} rows, {result.error_count} errors.
            </span>
            {batchId ? (
              <button
                className="rounded-md border border-current/30 px-3 py-1.5 text-xs font-semibold"
                disabled={busy}
                onClick={() => void refreshBatch()}
                type="button"
              >
                Refresh status
              </button>
            ) : null}
          </div>
          {result.status === 'failed' ? (
            <div className="mt-3 space-y-2" role="alert">
              <p>
                {formatStoredApiError(
                  { code: importSummaryFailureCode(result.summary) },
                  'The import did not complete. Review this batch before starting another import.'
                )}{' '}
                Batch reference: {result.batch_id}.
              </p>
              {failedImportIssues.length > 0 ? (
                <ul className="list-disc space-y-1 ps-5">
                  {failedImportIssues.map((item, index) => (
                    <li key={`${item.row}-${item.field}-${index}`}>
                      Row {item.row}, {item.field}: {item.message}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}

      <div className="rounded-lg border border-theme-border bg-theme-card">
        <div className="border-b border-theme-border px-4 py-3">
          <h3 className="text-base font-semibold text-theme-text-primary">Recent imports</h3>
        </div>
        {batches.data?.items.length ? (
          <div className="divide-y divide-theme-border">
            {batches.data.items.map((batch) => (
              <article
                className="grid gap-3 px-4 py-3 text-sm md:grid-cols-[1fr_auto_auto]"
                key={batch.batch_id}
              >
                <div>
                  <p className="font-medium text-theme-text-primary">
                    {batch.file_name ?? 'Import batch'}
                  </p>
                  <p className="text-theme-text-muted">
                    {batch.template_type.replace('_', ' ')} - {batch.row_count} rows -{' '}
                    {batch.error_count} errors
                  </p>
                </div>
                <StatusBadge tone={batchStatusTone(batch.status)}>
                  {batch.status}
                </StatusBadge>
                <span className="self-center text-xs text-theme-text-muted">
                  {batch.batch_id.slice(0, 8)}
                </span>
              </article>
            ))}
          </div>
        ) : (
          <p className="px-4 py-6 text-sm text-theme-text-muted">
            {batches.isLoading ? 'Loading import batches.' : 'No import batches found.'}
          </p>
        )}
        {(batches.data?.total ?? 0) > BATCH_PAGE_SIZE && (
          <Pagination label="Import history pages" offset={batchOffset} limit={BATCH_PAGE_SIZE}
            total={batches.data?.total ?? 0} pending={batches.isFetching} onOffsetChange={setBatchOffset} />
        )}
      </div>
    </section>
  );
}

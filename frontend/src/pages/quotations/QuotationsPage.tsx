import { useQuery, useQueryClient } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react';

import { labelledAmount, useBusinessPolicy } from '../../api/businessPolicy';
import { formatApiError } from '../../api/errors';
import { QUOTATION_PDF_ACCEPT, validateQuotationPdf } from '../../api/fileValidation';
import {
  attachQuotationPdf,
  createQuotation,
  getQuotation,
  getQuotationDownload,
  listQuotations,
  updateQuotation,
  type Quotation,
  type QuotationFields,
  type QuotationStatus
} from '../../api/quotations';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';

const PAGE_SIZE = 25;
const BUTTON = 'rounded-md border border-theme-border px-3 py-2 text-sm disabled:opacity-50';
const PRIMARY =
  'rounded-md bg-brand-600 px-3 py-2 text-sm font-medium text-white disabled:opacity-50';
const PANEL = 'rounded-md border border-theme-border bg-theme-card p-4';
const INPUT = 'form-field mt-1 w-full';
const STATUSES = {
  pending: { label: 'Pending', tone: 'warning' },
  accepted: { label: 'Accepted', tone: 'success' },
  rejected: { label: 'Rejected', tone: 'danger' }
} as const;
const EMPTY: QuotationFields = {
  quotation_number: '',
  client_name: '',
  description: '',
  quotation_date: '',
  amount: '',
  status: 'pending'
};

type Editor = { mode: 'create' } | { mode: 'edit' | 'attach'; record: Quotation };
type RequestKey = { payload: string; file: File | null; key: string };

function subscribeOnline(listener: () => void) {
  window.addEventListener('online', listener);
  window.addEventListener('offline', listener);
  return () => {
    window.removeEventListener('online', listener);
    window.removeEventListener('offline', listener);
  };
}

function useRequestSignal() {
  const current = useRef<AbortController | null>(null);
  useEffect(() => () => current.current?.abort(), []);
  return () => {
    current.current?.abort();
    current.current = new AbortController();
    return current.current.signal;
  };
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeZone: 'UTC' }).format(
    new Date(`${value}T00:00:00Z`)
  );
}

function StatusOptions() {
  return Object.entries(STATUSES).map(([value, item]) => (
    <option key={value} value={value}>
      {item.label}
    </option>
  ));
}

export default function QuotationsPage() {
  const { user } = useAuth();
  return user ? (
    <QuotationRegister
      key={JSON.stringify([user.id, user.role, user.permissions])}
      userId={user.id}
      role={user.role}
      canManage={user.permissions?.includes('quotations:manage') ?? false}
    />
  ) : null;
}

function QuotationRegister({
  userId,
  role,
  canManage
}: {
  userId: string;
  role: string;
  canManage: boolean;
}) {
  const online = useSyncExternalStore(subscribeOnline, () => navigator.onLine);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<QuotationStatus | ''>('');
  const [offset, setOffset] = useState(0);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [notice, setNotice] = useState('');
  const [downloadError, setDownloadError] = useState('');
  const [downloading, setDownloading] = useState(false);
  const downloadSignal = useRequestSignal();
  const cache = useQueryClient();
  const debouncedSearch = useDebouncedSearch(search.trim());
  const queryScope = ['quotations', userId, role, canManage] as const;
  const filters = {
    search: debouncedSearch || undefined,
    status: status || undefined,
    offset,
    limit: PAGE_SIZE
  };
  const register = useQuery({
    queryKey: [...queryScope, filters],
    queryFn: ({ signal }) => listQuotations(filters, signal),
    enabled: online
  });
  const policy = useBusinessPolicy();
  const editorHeading = useRef<HTMLHeadingElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);

  function openEditor(value: Editor, opener: HTMLElement) {
    returnFocus.current = opener;
    setEditor(value);
    setNotice('');
  }

  useEffect(() => {
    if (editor) editorHeading.current?.focus();
  }, [editor]);

  function closeEditor() {
    setEditor(null);
    const opener = returnFocus.current;
    window.requestAnimationFrame(() => opener?.focus());
  }

  function saved(record: Quotation) {
    if (editor?.mode === 'create') {
      setSearch(record.quotation_number);
      setStatus('');
      setOffset(0);
    }
    setNotice(`Saved quotation ${record.quotation_number}.`);
    closeEditor();
    void cache.invalidateQueries({ queryKey: queryScope });
  }

  async function download(id: string) {
    const signal = downloadSignal();
    setDownloading(true);
    setDownloadError('');
    try {
      const url = await getQuotationDownload(id, signal);
      if (!signal.aborted) {
        const downloadLink = document.createElement('a');
        downloadLink.href = url;
        downloadLink.target = '_blank';
        downloadLink.rel = 'noopener noreferrer';
        downloadLink.click();
      }
    } catch (error) {
      if (!signal.aborted) setDownloadError(formatApiError(error, 'Could not download this PDF.'));
    } finally {
      if (!signal.aborted) setDownloading(false);
    }
  }

  const result = register.data;
  return (
    <section className="space-y-4">
      {canManage && (
        <div className="flex justify-end">
          <button
            type="button"
            className={PRIMARY}
            disabled={!online || !!editor}
            onClick={(event) => openEditor({ mode: 'create' }, event.currentTarget)}
          >
            Add quotation
          </button>
        </div>
      )}
      {!online && <p role="status">Connect to the internet to use the Quotation Register.</p>}
      {notice && (
        <p role="status" className="text-sm">
          {notice}
        </p>
      )}
      {editor && (
        <div className={PANEL}>
          <h2 className="mb-3 font-semibold" ref={editorHeading} tabIndex={-1}>
            {editor.mode === 'create'
              ? 'Add quotation'
              : editor.mode === 'edit'
                ? `Edit ${editor.record.quotation_number}`
                : editor.record.attachment
                  ? 'Replace PDF'
                  : 'Attach PDF'}
          </h2>
          <QuotationEditor
            editor={editor}
            currency={policy.data?.business_currency}
            online={online}
            onClose={closeEditor}
            onSaved={saved}
          />
        </div>
      )}
      {online && (
        <>
          <div className={`${PANEL} grid gap-3 sm:grid-cols-2`}>
            <label className="text-sm">
              Search quotations
              <input
                type="search"
                value={search}
                maxLength={120}
                className={INPUT}
                onChange={(event) => {
                  setSearch(event.target.value);
                  setOffset(0);
                }}
                placeholder="Quotation number or client"
              />
            </label>
            <label className="text-sm">
              Filter by status
              <select
                className={INPUT}
                value={status}
                onChange={(event) => {
                  setStatus(event.target.value as typeof status);
                  setOffset(0);
                }}
              >
                <option value="">All</option>
                <StatusOptions />
              </select>
            </label>
          </div>
          {downloadError && (
            <p role="alert" className="alert-error rounded-md p-3">
              {downloadError}
            </p>
          )}
          {register.isPending && <p role="status">Loading quotations…</p>}
          {register.isError && (
            <div role="alert" className="alert-error rounded-md p-3">
              {formatApiError(register.error, 'Could not load quotations.')}{' '}
              <button type="button" className="underline" onClick={() => void register.refetch()}>
                Retry
              </button>
            </div>
          )}
          {!register.isError && result && (
            <div className={PANEL}>
              {result.items.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-theme-border">
                        {[
                          'Quotation number',
                          'Client',
                          'Description',
                          'Issued date',
                          'Amount',
                          'Status',
                          'PDF',
                          'Actions'
                        ].map((label) => (
                          <th scope="col" className="p-2" key={label}>
                            {label}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {result.items.map((record) => (
                        <tr key={record.id} className="border-b border-theme-border align-top">
                          <th scope="row" className="p-2 font-medium">
                            {record.quotation_number}
                          </th>
                          <td className="p-2">{record.client_name}</td>
                          <td className="p-2 min-w-36">
                            <details>
                              <summary className="cursor-pointer">
                                <span className="inline-block max-w-36 truncate align-bottom">
                                  {record.description}
                                </span>
                              </summary>
                              <p className="mt-2 max-w-72 whitespace-pre-wrap break-words">
                                {record.description}
                              </p>
                            </details>
                          </td>
                          <td className="whitespace-nowrap p-2">
                            {formatDate(record.quotation_date)}
                          </td>
                          <td className="whitespace-nowrap p-2">
                            {labelledAmount(record.amount, record.currency)}
                          </td>
                          <td className="p-2">
                            <StatusBadge tone={STATUSES[record.status].tone}>
                              {STATUSES[record.status].label}
                            </StatusBadge>
                          </td>
                          <td className="p-2">
                            {record.attachment ? (
                              <button
                                type="button"
                                className="underline disabled:opacity-50"
                                disabled={downloading}
                                aria-label={`Download PDF for ${record.quotation_number}`}
                                title={record.attachment.original_name}
                                onClick={() => void download(record.id)}
                              >
                                Download PDF
                              </button>
                            ) : (
                              'No PDF'
                            )}
                          </td>
                          <td className="p-2">
                            {canManage && record.can_edit && (
                              <div className="flex flex-wrap gap-2">
                                <button
                                  type="button"
                                  className={BUTTON}
                                  disabled={!!editor}
                                  onClick={(event) =>
                                    openEditor({ mode: 'edit', record }, event.currentTarget)
                                  }
                                >
                                  Edit
                                </button>
                                <button
                                  type="button"
                                  className={BUTTON}
                                  disabled={!!editor}
                                  onClick={(event) =>
                                    openEditor({ mode: 'attach', record }, event.currentTarget)
                                  }
                                >
                                  {record.attachment ? 'Replace PDF' : 'Attach PDF'}
                                </button>
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p>
                  {debouncedSearch || status
                    ? 'No quotations match these filters.'
                    : offset
                      ? 'No quotations on this page.'
                      : 'No quotations have been recorded yet.'}
                </p>
              )}
              {(offset > 0 || result.total > PAGE_SIZE) && (
                <nav className="mt-3 flex items-center gap-3 text-sm" aria-label="Quotation pages">
                  <button
                    type="button"
                    className={BUTTON}
                    disabled={offset === 0}
                    onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                  >
                    Previous
                  </button>
                  <span>
                    Page {Math.floor(offset / PAGE_SIZE) + 1} · {result.total} quotations
                  </span>
                  <button
                    type="button"
                    className={BUTTON}
                    disabled={offset + PAGE_SIZE >= result.total}
                    onClick={() => setOffset(offset + PAGE_SIZE)}
                  >
                    Next
                  </button>
                </nav>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}

function QuotationEditor({
  editor,
  currency,
  online,
  onClose,
  onSaved
}: {
  editor: Editor;
  currency: string | undefined;
  online: boolean;
  onClose: () => void;
  onSaved: (record: Quotation) => void;
}) {
  const [record, setRecord] = useState(editor.mode === 'create' ? null : editor.record);
  const [fields, setFields] = useState<QuotationFields>(() => editableFields(record));
  const [file, setFile] = useState<File | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [pending, setPending] = useState(false);
  const [stale, setStale] = useState(false);
  const [error, setError] = useState('');
  const beginRequest = useRequestSignal();
  const previousRequest = useRef<RequestKey | null>(null);
  const alert = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    if (error) alert.current?.focus();
  }, [error]);

  function requestKey(payload: string) {
    const previous = previousRequest.current;
    if (previous?.payload === payload && previous.file === file) return previous.key;
    const key = crypto.randomUUID();
    previousRequest.current = { payload, file, key };
    return key;
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || stale || !online) return;
    const signal = beginRequest();
    setPending(true);
    setError('');
    try {
      if (file) await validateQuotationPdf(file);
      if (signal.aborted) return;
      let saved: Quotation;
      if (editor.mode === 'create') {
        saved = await createQuotation(fields, file, requestKey(JSON.stringify(fields)), signal);
      } else if (record && editor.mode === 'edit') {
        saved = await updateQuotation(
          record.id,
          { ...fields, expected_revision: record.record_revision },
          signal
        );
      } else if (record && file) {
        saved = await attachQuotationPdf(
          record.id,
          record.record_revision,
          file,
          requestKey(`${record.id}:${record.record_revision}`),
          signal
        );
      } else {
        return;
      }
      if (!signal.aborted) onSaved(saved);
    } catch (failure) {
      if (!signal.aborted) {
        setStale(
          isAxiosError(failure) &&
            failure.response?.data?.error_code === 'QUOTATION_REVISION_CONFLICT'
        );
        setError(
          formatApiError(
            failure,
            !isAxiosError(failure) && failure instanceof Error
              ? failure.message
              : 'Could not save the quotation. You can retry.'
          )
        );
      }
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  async function reload() {
    if (!record) return;
    const signal = beginRequest();
    setPending(true);
    try {
      const latest = await getQuotation(record.id, signal);
      if (signal.aborted) return;
      setRecord(latest);
      setFields(editableFields(latest));
      setConfirmed(false);
      setStale(false);
      setError('');
    } catch (failure) {
      if (!signal.aborted) setError(formatApiError(failure, 'Could not reload the quotation.'));
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  const attachment = record?.attachment;
  const replacing = editor.mode === 'attach' && !!attachment;
  const displayedCurrency = record?.currency ?? currency;
  return (
    <form className="space-y-3" onSubmit={(event) => void submit(event)}>
      {error && (
        <p ref={alert} tabIndex={-1} role="alert" className="alert-error rounded-md p-3">
          {error}
        </p>
      )}
      <fieldset className="grid gap-3 sm:grid-cols-2" disabled={pending || !online}>
        {editor.mode !== 'attach' && (
          <>
            <label className="text-sm">
              Quotation number
              <input
                className={INPUT}
                required
                maxLength={120}
                value={fields.quotation_number}
                onChange={(event) => setFields({ ...fields, quotation_number: event.target.value })}
              />
            </label>
            <label className="text-sm">
              Client name
              <input
                className={INPUT}
                required
                maxLength={200}
                value={fields.client_name}
                onChange={(event) => setFields({ ...fields, client_name: event.target.value })}
              />
            </label>
            <label className="text-sm sm:col-span-2">
              Description
              <textarea
                className={INPUT}
                required
                maxLength={4000}
                rows={3}
                value={fields.description}
                onChange={(event) => setFields({ ...fields, description: event.target.value })}
              />
            </label>
            <label className="text-sm">
              Quotation date
              <input
                type="date"
                className={INPUT}
                required
                value={fields.quotation_date}
                onChange={(event) => setFields({ ...fields, quotation_date: event.target.value })}
              />
            </label>
            <label className="text-sm">
              Quotation amount{displayedCurrency ? ` (${displayedCurrency})` : ''}
              <input
                className={INPUT}
                required
                inputMode="decimal"
                pattern="[0-9]{1,12}(\.[0-9]{1,2})?"
                value={fields.amount}
                onChange={(event) => setFields({ ...fields, amount: event.target.value })}
              />
            </label>
            <label className="text-sm">
              Status
              <select
                className={INPUT}
                value={fields.status}
                onChange={(event) =>
                  setFields({ ...fields, status: event.target.value as QuotationStatus })
                }
              >
                <StatusOptions />
              </select>
            </label>
          </>
        )}
        {record && (
          <p className="text-sm sm:col-span-2">
            {attachment ? `Current PDF: ${attachment.original_name}` : 'No PDF attached'}
          </p>
        )}
        {editor.mode !== 'edit' && (
          <label className="text-sm sm:col-span-2">
            {editor.mode === 'create' ? 'PDF (optional)' : 'PDF'}
            <input
              type="file"
              accept={QUOTATION_PDF_ACCEPT}
              className={INPUT}
              required={editor.mode === 'attach'}
              onChange={(event) => {
                setFile(event.target.files?.item(0) ?? null);
                setConfirmed(false);
              }}
            />
          </label>
        )}
        {replacing && (
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(event) => setConfirmed(event.target.checked)}
            />
            Replace the current PDF
          </label>
        )}
      </fieldset>
      <div className="flex flex-wrap gap-2">
        <button
          type="submit"
          className={PRIMARY}
          disabled={pending || stale || !online || (replacing && !confirmed)}
        >
          {pending
            ? 'Working…'
            : editor.mode === 'attach'
              ? replacing
                ? 'Replace PDF'
                : 'Attach PDF'
              : 'Save quotation'}
        </button>
        {stale && (
          <button
            type="button"
            className={BUTTON}
            disabled={pending || !online}
            onClick={() => void reload()}
          >
            Reload latest quotation
          </button>
        )}
        <button type="button" className={BUTTON} disabled={pending} onClick={onClose}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function editableFields(record: Quotation | null): QuotationFields {
  if (!record) return EMPTY;
  const { quotation_number, client_name, description, quotation_date, amount, status } = record;
  return { quotation_number, client_name, description, quotation_date, amount, status };
}

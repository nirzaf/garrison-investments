import type { AxiosProgressEvent } from 'axios';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { useEffect, useRef, useState, type FormEvent } from 'react';

import { labelledAmount, useBusinessPolicy } from '../../api/businessPolicy';
import { onBrowserSessionCleared } from '../../api/browserSession';
import { downloadProtectedBlob } from '../../api/fileUrls';
import { formatApiError, isAccessDenied } from '../../api/errors';
import { QUOTATION_PDF_ACCEPT, validateQuotationPdf } from '../../api/fileValidation';
import {
  attachQuotationPdf,
  createQuotation,
  getQuotation,
  getQuotationDownload,
  getQuotationPreview,
  listQuotations,
  updateQuotation,
  type Quotation,
  type QuotationFields,
  type QuotationStatus
} from '../../api/quotations';
import { Button } from '../../components/shared/Button';
import { EmptyState } from '../../components/shared/EmptyState';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { PageGuide } from '../../components/help/PageGuide';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { QuotationPdfComposer, QuotationPdfHistory } from './QuotationPdfPanel';
import { recordGuides, recordHelp } from '../../guidance/content/records';

const PAGE_SIZE = 25;
const BUTTON = 'button-secondary';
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
  const [{ online, connectionRevision }, setConnection] = useState(() => ({
    online: navigator.onLine,
    connectionRevision: 0
  }));
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<QuotationStatus | ''>('');
  const [offset, setOffset] = useState(0);
  const [dateDraft, setDateDraft] = useState({ from: '', to: '' });
  const [dates, setDates] = useState({ from: '', to: '' });
  const [dateError, setDateError] = useState('');
  const [preview, setPreview] = useState<{
    id: string;
    fileId: string;
    url: string;
  } | null>(null);
  const previewRequest = useRef<AbortController | null>(null);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [documents, setDocuments] = useState<{ id: string; mode: 'compose' | 'history' }>();
  const documentOpener = useRef<HTMLElement | null>(null);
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
    date_from: dates.from || undefined,
    date_to: dates.to || undefined,
    offset,
    limit: PAGE_SIZE
  };
  const register = useQuery({
    queryKey: [...queryScope, filters],
    queryFn: ({ signal }) => listQuotations(filters, signal),
    enabled: online
  });
  const documentDetail = useQuery({
    queryKey: [...queryScope, 'document-record', documents?.id, connectionRevision],
    queryFn: ({ signal }) => getQuotation(documents!.id, signal),
    enabled: online && Boolean(documents),
    retry: false,
    gcTime: 0
  });
  const policy = useBusinessPolicy();
  const editorHeading = useRef<HTMLHeadingElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);
  const addQuotation = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    function syncConnection() {
      const nextOnline = navigator.onLine;
      setConnection((current) => current.online === nextOnline ? current : {
        online: nextOnline,
        connectionRevision: current.connectionRevision + 1
      });
    }
    const unsubscribe = subscribeOnline(syncConnection);
    syncConnection();
    return unsubscribe;
  }, []);

  useEffect(() => {
    return () => previewRequest.current?.abort();
  }, [online, search, status, dates, offset]);

  useEffect(() => {
    function clearPreview() {
      previewRequest.current?.abort();
      setPreview(null);
    }
    const unsubscribe = onBrowserSessionCleared(() => {
      clearPreview();
      setDocuments(undefined);
      setNotice('');
    });
    window.addEventListener('offline', clearPreview);
    window.addEventListener('online', clearPreview);
    window.addEventListener('focus', clearPreview);
    return () => {
      unsubscribe();
      window.removeEventListener('offline', clearPreview);
      window.removeEventListener('online', clearPreview);
      window.removeEventListener('focus', clearPreview);
    };
  }, []);

  useEffect(() => {
    if (preview) return () => URL.revokeObjectURL(preview.url);
  }, [preview]);

  function closePreview() {
    previewRequest.current?.abort();
    setPreview(null);
  }

  async function openPreview(record: Quotation) {
    closePreview();
    if (!record.attachment) return;
    const controller = new AbortController();
    previewRequest.current = controller;
    setDownloadError('');
    try {
      const data = await getQuotationPreview(record.id, controller.signal);
      if (!controller.signal.aborted) {
        setPreview({
          id: record.id,
          fileId: record.attachment.id,
          url: URL.createObjectURL(data.blob)
        });
      }
    } catch (error) {
      if (!controller.signal.aborted)
        setDownloadError(formatApiError(error, 'Could not prepare this PDF preview.'));
    }
  }

  function openEditor(value: Editor, opener: HTMLElement) {
    closePreview();
    setDocuments(undefined);
    returnFocus.current = opener;
    setEditor(value);
    setNotice('');
  }

  function openDocuments(
    record: Quotation, mode: 'compose' | 'history', opener: HTMLElement
  ) {
    closePreview();
    documentOpener.current = opener;
    setDocuments({ id: record.id, mode });
    setNotice('');
  }

  function closeDocuments() {
    setDocuments(undefined);
    window.requestAnimationFrame(() => {
      if (documentOpener.current?.isConnected) documentOpener.current.focus();
    });
  }

  useEffect(() => {
    if (editor) editorHeading.current?.focus();
  }, [editor]);

  function closeEditor() {
    setEditor(null);
    const opener = returnFocus.current;
    window.requestAnimationFrame(() => {
      (opener?.isConnected ? opener : addQuotation.current)?.focus();
    });
  }

  function saved(record: Quotation) {
    if (editor?.mode === 'create') {
      setSearch(record.quotation_number);
      setStatus('');
      setDateDraft({ from: '', to: '' });
      setDates({ from: '', to: '' });
      setDateError('');
      setOffset(0);
    }
    closePreview();
    setNotice(`Saved quotation ${record.quotation_number}.`);
    closeEditor();
    void cache.cancelQueries({ queryKey: queryScope })
      .then(() => cache.invalidateQueries({ queryKey: queryScope })).then(() => {
      if (!offset || editor?.mode === 'create') return;
      const refreshed = cache.getQueryData<typeof register.data>([...queryScope, filters]);
      if (refreshed && offset >= refreshed.total) {
        setOffset((current) => (current === offset ? 0 : current));
      }
    });
  }

  async function download(id: string) {
    const signal = downloadSignal();
    setDownloading(true);
    setDownloadError('');
    try {
      const file = await getQuotationDownload(id, signal);
      if (!signal.aborted) downloadProtectedBlob(file.blob, file.filename);
    } catch (error) {
      if (!signal.aborted) setDownloadError(formatApiError(error, 'Could not download this PDF.'));
    } finally {
      if (!signal.aborted) setDownloading(false);
    }
  }

  const result = register.data;
  const activePreview =
    online &&
    !register.isError &&
    preview &&
    result?.items.some(
      (record) => record.id === preview.id && record.attachment?.id === preview.fileId
    )
      ? preview
      : null;

  function pdfActions(record: Quotation) {
    return (
      <div className="flex flex-wrap gap-2">
        {!record.attachment && <span className="self-center text-sm">No PDF</span>}
        {record.attachment && (
          <>
        <button
          type="button"
          className={BUTTON}
          aria-label={`Preview PDF for ${record.quotation_number}`}
          onClick={() => void openPreview(record)}
        >
          Preview PDF
        </button>
        <button
          type="button"
          className={BUTTON}
          disabled={downloading}
          aria-label={`Download PDF for ${record.quotation_number}`}
          title={record.attachment.original_name}
          onClick={() => void download(record.id)}
        >
          Download PDF
        </button>
          </>
        )}
        <Button
          disabled={!!editor || !!documents}
          aria-label={`PDF history for ${record.quotation_number}`}
          onClick={(event) => openDocuments(record, 'history', event.currentTarget)}
        >
          PDF history
        </Button>
      </div>
    );
  }

  function editActions(record: Quotation) {
    if (!canManage || !record.can_edit) return null;
    return (
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className={BUTTON}
          disabled={!!editor || !!documents}
          onClick={(event) => openEditor({ mode: 'edit', record }, event.currentTarget)}
        >
          Edit
        </button>
        <button
          type="button"
          className={BUTTON}
          disabled={!!editor || !!documents}
          onClick={(event) => openEditor({ mode: 'attach', record }, event.currentTarget)}
        >
          {record.attachment ? 'Replace PDF' : 'Attach PDF'}
        </button>
        <Button disabled={!!editor || !!documents}
          aria-label={`Compose PDF for ${record.quotation_number}`}
          onClick={(event) => openDocuments(record, 'compose', event.currentTarget)}>
          Compose PDF
        </Button>
      </div>
    );
  }

  const filtered = Boolean(search.trim() || debouncedSearch || status || dates.from || dates.to);
  const emptyRegister = online && register.isSuccess && register.data.total === 0 && !filtered && offset === 0;
  const currentRows = online && register.isSuccess && !register.isFetching ? register.data.items : [];
  const documentRecord = online && documentDetail.isSuccess ? documentDetail.data : undefined;
  const accessDenied = isAccessDenied(documentDetail.error);
  const composeUnavailable = documents?.mode === 'compose' && documentRecord?.can_edit === false;
  const newQuotation = canManage && <Button
    ref={addQuotation}
    data-help-avoid=""
    variant="primary"
    disabled={!online || !!editor || !!documents}
    onClick={(event) => openEditor({ mode: 'create' }, event.currentTarget)}
  >Add quotation</Button>;

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-end gap-2">
        <h1 className="mr-auto text-2xl font-semibold text-theme-text-primary">Quotations</h1>
        {!emptyRegister && newQuotation}
        {currentRows.length > 0 && <div className="md:hidden"><HelpTooltip topic={recordHelp.quotationStatus} /></div>}
        <PageGuide guide={recordGuides.quotations} freshAt={register.dataUpdatedAt} steps={['find',
          canManage && !editor && currentRows.some((row) => row.can_edit) && 'compose',
          canManage && !editor && currentRows.some((row) => row.can_edit && row.attachment) && 'replace',
          canManage && !editor && currentRows.some((row) => row.can_edit && !row.attachment) && 'attach',
          currentRows.some((row) => Boolean(row.attachment)) && 'pdf',
          currentRows.length > 0 && 'history',
          canManage && !editor && currentRows.some((row) => row.can_edit) && 'edit',
          online && canManage && !editor && 'create']} />
      </div>
      {!online && <p role="status">Connect to the internet to use the Quotation Register.</p>}
      {notice && (
        <p role="status" className="text-sm">
          {notice}
        </p>
      )}
      {documents && online && documentDetail.isPending && <p role="status">Checking quotation access…</p>}
      {documents && online && documentDetail.isError && (
        <div className="space-y-2">
          <p role="alert">{formatApiError(documentDetail.error, 'Could not open this quotation.')}</p>
          {!accessDenied && <Button loading={documentDetail.isFetching}
            onClick={() => void documentDetail.refetch()}>Retry checking quotation access</Button>}
          <Button onClick={closeDocuments}>Close quotation documents</Button>
        </div>
      )}
      {composeUnavailable && (
        <div className="space-y-2">
          <p role="status">Editing this quotation is no longer available.</p>
          <Button onClick={closeDocuments}>Close quotation documents</Button>
        </div>
      )}
      {documents?.mode === 'compose' && canManage && !accessDenied && !composeUnavailable && (
        <QuotationPdfComposer
          key={documents.id}
          record={documentRecord}
          onClose={closeDocuments}
          onRefresh={() => void documentDetail.refetch()}
          onSaved={(version) => {
            setNotice(`Saved quotation PDF version ${version}.`);
            closeDocuments();
            void cache.invalidateQueries({ queryKey: queryScope });
            void cache.invalidateQueries({ queryKey: ['quotation-pdf-history', userId, documents.id] });
          }}
        />
      )}
      {documents?.mode === 'history' && documentRecord && (
        <QuotationPdfHistory
          key={documentRecord.id} record={documentRecord} ownerId={userId}
          onClose={closeDocuments}
        />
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
                  closePreview();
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
                  closePreview();
                  setStatus(event.target.value as typeof status);
                  setOffset(0);
                }}
              >
                <option value="">All</option>
                <StatusOptions />
              </select>
            </label>
          </div>
          <form
            className={`${PANEL} flex flex-wrap items-end gap-3`}
            onSubmit={(event) => {
              event.preventDefault();
              if (dateDraft.from && dateDraft.to && dateDraft.from > dateDraft.to) {
                setDateError('Issued to must be on or after issued from.');
                return;
              }
              setDateError('');
              closePreview();
              setDates(dateDraft);
              setOffset(0);
            }}
          >
            <label>
              Issued from
              <input
                type="date"
                className={INPUT}
                value={dateDraft.from}
                onChange={(event) => setDateDraft({ ...dateDraft, from: event.target.value })}
              />
            </label>
            <label>
              Issued to
              <input
                type="date"
                className={INPUT}
                value={dateDraft.to}
                aria-invalid={!!dateError}
                onChange={(event) => setDateDraft({ ...dateDraft, to: event.target.value })}
              />
            </label>
            <button type="submit" className={BUTTON}>
              Apply dates
            </button>
            <button
              type="button"
              className={BUTTON}
              onClick={() => {
                closePreview();
                setDateDraft({ from: '', to: '' });
                setDates({ from: '', to: '' });
                setDateError('');
                setOffset(0);
              }}
            >
              Clear dates
            </button>
            {dateError && <p role="alert">{dateError}</p>}
          </form>
          {activePreview && (
            <div className={PANEL}>
              <a
                className="underline"
                href={activePreview.url}
                target="_blank"
                rel="noopener noreferrer"
                referrerPolicy="no-referrer"
              >
                Open PDF preview
              </a>{' '}
              <button type="button" className={BUTTON} onClick={closePreview}>
                Close preview
              </button>
            </div>
          )}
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
              <p className="mb-2 text-sm">Matching search and date filters (all statuses)</p>
              <dl className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4">
                {(['total', 'pending', 'accepted', 'rejected'] as const).map((key) => (
                  <div key={key} className="rounded-md border border-theme-border p-2">
                    <dt>{key === 'total' ? 'Total' : STATUSES[key].label}</dt>
                    <dd className="font-semibold">{result.status_counts[key]}</dd>
                  </div>
                ))}
              </dl>
              {result.items.length > 0 ? (
                <div>
                  <ul className="space-y-3 md:hidden">
                    {result.items.map((record) => (
                      <li key={record.id} className={`${PANEL} space-y-2 [overflow-wrap:anywhere]`}>
                        <h2 className="font-semibold">{record.quotation_number}</h2>
                        <p>{record.client_name}</p>
                        <details>
                          <summary>Description</summary>
                          <p className="whitespace-pre-wrap">{record.description}</p>
                        </details>
                        <p>
                          {formatDate(record.quotation_date)} �{' '}
                          {labelledAmount(record.amount, record.currency)}
                        </p>
                        <StatusBadge tone={STATUSES[record.status].tone}>
                          {STATUSES[record.status].label}
                        </StatusBadge>
                        {record.attachment && <p>{record.attachment.original_name}</p>}
                        {pdfActions(record)}
                        {editActions(record)}
                      </li>
                    ))}
                  </ul>
                  <div className="hidden overflow-x-auto md:block">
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
                            <th scope="col" className="p-2" key={label}
                              aria-label={label === 'Status' ? label : undefined}>
                              {label === 'Status' ? <div className="flex items-center gap-1">
                                {label}<HelpTooltip topic={recordHelp.quotationStatus} />
                              </div> : label}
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
                            <td className="p-2" data-help-avoid="">{pdfActions(record)}</td>
                            <td className="p-2" data-help-avoid="">{editActions(record)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                <EmptyState title={emptyRegister ? 'No quotations have been recorded yet.' : 'No quotations on this page.'}
                  description={filtered ? 'No quotations match these filters.' : emptyRegister && canManage
                    ? 'Record an issued quotation to track its status.'
                    : 'Quotations available to your account will appear here.'}
                  action={filtered ? (
                    <Button variant="primary" onClick={() => {
                      setSearch(''); setStatus(''); setDateDraft({ from: '', to: '' });
                      setDates({ from: '', to: '' }); setDateError(''); setOffset(0);
                    }}>Clear filters</Button>
                  ) : emptyRegister && newQuotation} />
              )}
              {(offset > 0 || result.total > PAGE_SIZE) && (
                <nav className="mt-3 flex items-center gap-3 text-sm" aria-label="Quotation pages">
                  <button
                    type="button"
                    className={BUTTON}
                    disabled={offset === 0}
                    onClick={() => {
                      closePreview();
                      setOffset(Math.max(0, offset - PAGE_SIZE));
                    }}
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
                    onClick={() => {
                      closePreview();
                      setOffset(offset + PAGE_SIZE);
                    }}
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
  const [upload, setUpload] = useState<{
    phase: 'validating' | 'uploading' | 'finishing';
    percent?: number;
  } | null>(null);
  const activeUpload = useRef<AbortSignal | null>(null);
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
    if (file) {
      activeUpload.current = signal;
      setUpload({ phase: 'validating' });
    }
    const progress = ({ loaded, total }: AxiosProgressEvent) => {
      if (signal.aborted || activeUpload.current !== signal) return;
      const percent =
        total && Number.isFinite(total) && total > 0
          ? Math.max(0, Math.min(100, Math.floor((100 * loaded) / total)))
          : undefined;
      setUpload({ phase: percent === 100 ? 'finishing' : 'uploading', percent });
    };
    try {
      if (file) await validateQuotationPdf(file);
      if (signal.aborted) return;
      if (file) setUpload({ phase: 'uploading' });
      let saved: Quotation;
      if (editor.mode === 'create') {
        saved = await createQuotation(
          fields,
          file,
          requestKey(JSON.stringify(fields)),
          signal,
          progress
        );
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
          signal,
          progress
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
              : file && isAxiosError(failure) && !failure.response
                ? 'Upload interrupted; retry the same submission to check whether it was saved.'
                : 'Could not save the quotation. You can retry.'
          )
        );
      }
    } finally {
      if (!signal.aborted) {
        setPending(false);
        setUpload(null);
        activeUpload.current = null;
      }
    }
  }

  function cancelUpload() {
    beginRequest();
    activeUpload.current = null;
    setPending(false);
    setUpload(null);
    setError(
      'Upload canceled. The server may already have saved it. Retry the same submission to check.'
    );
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
      {upload && (
        <div>
          <p role="status">
            {upload.phase === 'validating'
              ? 'Validating PDF�'
              : upload.phase === 'finishing'
                ? 'Finishing upload�'
                : 'Uploading PDF�'}
          </p>
          {upload.phase === 'uploading' && (
            <progress aria-label="PDF upload progress" max={100} value={upload.percent} />
          )}
          <button type="button" className={BUTTON} onClick={cancelUpload}>
            Cancel upload
          </button>
        </div>
      )}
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

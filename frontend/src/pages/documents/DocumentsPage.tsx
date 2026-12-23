import { onBrowserSessionCleared } from '../../api/browserSession';
import { downloadProtectedBlob, ProtectedContentError, type ContentProgress } from '../../api/fileUrls';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import { Button } from '../../components/shared/Button';
import { Dialog } from '../../components/shared/Dialog';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Check, Download, Eye, FileUp, Search } from 'lucide-react';
import { FormEvent, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import {
  approveDocumentVersion,
  classifyDocument,
  getDocument,
  getDocumentFile,
  listDocuments,
  uploadDocument,
  uploadDocumentVersion,
  type DocumentListResponse,
  type DocumentRecord,
  type DocumentStorageAvailability
} from '../../api/documents';
import { formatApiError, normalizeApiError, type NormalizedApiError } from '../../api/errors';
import { PDF_IMAGE_ACCEPT, validateDocumentFile } from '../../api/fileValidation';
import { listDocumentProjectOptions, type ProjectOption } from '../../api/projects';
import { EmptyState } from '../../components/shared/EmptyState';
import { StatusBadge } from '../../components/shared/StatusBadge';
import {
  EvidenceClassificationField,
  type EvidenceClassification
} from '../../components/evidence/EvidenceClassificationField';
import { useAuth } from '../../context/useAuth';
import { PageGuide } from '../../components/help/PageGuide';
import { recordGuides, recordHelp } from '../../guidance/content/records';
import { HelpTooltip } from '../../components/help/HelpTooltip';

const documentPageSize = 25;
const documentTypes = [
  ['mar', 'MAR'],
  ['mir', 'MIR'],
  ['wir', 'WIR'],
  ['delivery_note', 'Delivery note'],
  ['drawing', 'Drawing'],
  ['contract', 'Contract'],
  ['invoice', 'Invoice']
] as const;

const unavailableVersionLabels = {
  archived: 'Archived — contact an administrator',
  recovery_pending: 'Recovery in progress — contact an administrator'
} satisfies Record<Exclude<DocumentStorageAvailability, 'live'>, string>;

function versionAvailabilityLabel(availability: DocumentStorageAvailability = 'live') {
  return availability === 'live' ? undefined : unavailableVersionLabels[availability];
}

function isArchiveUnavailable(error: NormalizedApiError) {
  return error.code === 'DOCUMENT_VERSION_ARCHIVED' || error.code === 'DOCUMENT_VERSION_RECOVERY_PENDING';
}

export function DocumentsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const focusedDocumentId = searchParams.get('documentId');
  const focusedVersionId = searchParams.get('versionId');
  const [projectSearch, setProjectSearch] = useState('');
  const [projectOptions, setProjectOptions] = useState<ProjectOption[]>([]);
  const [search, setSearch] = useState('');
  const [committedSearch, setCommittedSearch] = useState('');
  const [page, setPage] = useState(0);
  const [projectId, setProjectId] = useState('');
  const [filterType, setFilterType] = useState('');
  const [uploadProjectId, setUploadProjectId] = useState('');
  const [replacementDocumentId, setReplacementDocumentId] = useState<string | null>(null);
  const [replacementFile, setReplacementFile] = useState<File | null>(null);
  const [pending, setPending] = useState(false);
  const pendingWrite = useRef(false);
  const uploadAttempt = useRef<{
    title: string;
    documentType: string;
    projectId: string;
    expiryDate: string;
    file: File;
    classification: EvidenceClassification;
    key: string;
  } | null>(null);
  const [ambiguousUploadAttempt, setAmbiguousUploadAttempt] = useState(false);
  const replacementAttempt = useRef<{
    documentId: string; file: File; classification: EvidenceClassification; key: string;
  } | null>(null);
  const uploadFileInput = useRef<HTMLInputElement>(null);
  const [title, setTitle] = useState('');
  const [documentType, setDocumentType] = useState('wir');
  const [expiryDate, setExpiryDate] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [uploadClassification, setUploadClassification] = useState<EvidenceClassification | ''>('');
  const [replacementClassification, setReplacementClassification] = useState<EvidenceClassification | ''>('');
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [classificationTarget, setClassificationTarget] = useState<DocumentRecord | null>(null);
  const [classification, setClassification] = useState<'operational' | 'financial'>('operational');
  const [classificationReason, setClassificationReason] = useState('');
  const [preview, setPreview] = useState<{
    documentId: string;
    versionId: string;
    title: string;
    url: string;
    image?: boolean;
  } | null>(null);
  const [previewPending, setPreviewPending] = useState(false);
  const [previewError, setPreviewError] = useState<NormalizedApiError | null>(null);
  const previewTrigger = useRef<HTMLButtonElement>(null);
  const previewRequest = useRef<AbortController>(null);
  const downloadRequest = useRef<AbortController>(null);
  const [downloadProgress, setDownloadProgress] = useState<ContentProgress>();
  const [downloadError, setDownloadError] = useState<NormalizedApiError>();
  const previewBlob = useRef<string>(null);
  const activePreview = useRef<{ documentId: string; versionId: string; title: string }>(null);

  function clearPreview() {
    previewRequest.current?.abort();
    if (previewBlob.current) URL.revokeObjectURL(previewBlob.current);
    previewBlob.current = null;
  }

  useEffect(() => {
    const unsubscribe = onBrowserSessionCleared(() => {
      clearPreview();
      downloadRequest.current?.abort();
      setDownloadError(undefined);
      activePreview.current = null;
      setPreview(null);
    });
    return () => {
      unsubscribe();
      clearPreview();
      downloadRequest.current?.abort();
      downloadRequest.current = null;
    };
  }, []);
  const documentRefs = useRef<Record<string, HTMLElement | null>>({});
  const canManageDocuments = user?.permissions?.includes('documents:manage') ?? false;
  const canViewFinancial = user?.permissions?.includes('financial:view') ?? false;
  const canUseCompanyScope = ['managing_director', 'operations_director'].includes(user?.role ?? '');
  const projectsQuery = useQuery({
    queryKey: ['documents', 'project-options', projectSearch],
    queryFn: () => listDocumentProjectOptions({ search: projectSearch || undefined, limit: 100 })
  });
  const projects = [...(projectsQuery.data?.items ?? []), ...projectOptions.filter(
    (option) => !projectsQuery.data?.items.some((item) => item.id === option.id)
  )];

  const normalizedType = filterType.trim().toLowerCase();
  const documentList = useQuery({
    queryKey: ['documents', 'page', projectId, committedSearch, normalizedType, page],
    queryFn: ({ signal }) => listDocuments({
      search: committedSearch || undefined,
      project_id: projectId || undefined,
      document_type: normalizedType || undefined,
      limit: documentPageSize,
      offset: page * documentPageSize
    }, signal)
  });
  const focusedDocument = useQuery({
    queryKey: ['documents', 'detail', focusedDocumentId],
    queryFn: ({ signal }) => getDocument(focusedDocumentId!, signal),
    enabled: Boolean(focusedDocumentId)
  });
  const documents = useMemo(() => {
    const items = documentList.data?.items ?? [];
    const focused = focusedDocument.data;
    if (focused && !items.some((item) => item.id === focused.id)) {
      return [focused, ...items];
    }
    return items;
  }, [documentList.data, focusedDocument.data]);
  const totalPages = Math.max(1, Math.ceil((documentList.data?.total ?? 0) / documentPageSize));
  const pagingDisabled = documentList.isPending || search.trim() !== committedSearch;
  const resultTotal = !pagingDisabled && documentList.isSuccess ? documentList.data.total : null;

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setCommittedSearch(search.trim());
      setPage(0);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    if (!focusedDocumentId) return;
    const element = documentRefs.current[focusedDocumentId];
    element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [documents, focusedDocumentId]);

  async function saveDocument(action: () => Promise<void>, fallback: string) {
    if (pendingWrite.current) return;
    pendingWrite.current = true;
    setPending(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      await queryClient.invalidateQueries({ queryKey: ['documents'] });
    } catch (reason) {
      setError(formatApiError(reason, reason instanceof Error && reason.name !== 'AxiosError'
        ? reason.message : fallback));
    } finally {
      setPending(false);
      pendingWrite.current = false;
    }
  }

  function retainProjectOption(id: string) {
    const option = projects.find((project) => project.id === id);
    if (option) setProjectOptions((previous) => previous.some((project) => project.id === id)
      ? previous : [...previous, option]);
  }

  function submitUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingWrite.current) return;
    if (!file) {
      setError('Select a document file.');
      return;
    }
    const canonicalFinancial = ['contract', 'invoice'].includes(documentType.trim().toLowerCase());
    if (!canonicalFinancial && !uploadClassification) {
      setError('Select an evidence classification before uploading.');
      return;
    }
    const effectiveClassification: EvidenceClassification = canonicalFinancial
      ? 'financial'
      : uploadClassification as EvidenceClassification;
    const candidate = {
      title,
      documentType,
      projectId: uploadProjectId,
      expiryDate,
      file,
      classification: effectiveClassification
    };
    const prior = uploadAttempt.current;
    const matchesPrior = Boolean(
      prior
      && prior.title === candidate.title
      && prior.documentType === candidate.documentType
      && prior.projectId === candidate.projectId
      && prior.expiryDate === candidate.expiryDate
      && prior.file === candidate.file
      && prior.classification === candidate.classification
    );
    if (prior && !matchesPrior && ambiguousUploadAttempt) {
      setError(
        'Finish retrying or abandon the previous interrupted upload before changing fields or file.'
      );
      return;
    }
    void saveDocument(async () => {
      await validateDocumentFile(candidate.file);
      const attempt = prior && matchesPrior
        ? prior
        : { ...candidate, key: crypto.randomUUID() };
      uploadAttempt.current = attempt;
      try {
        await uploadDocument({
          title: attempt.title,
          documentType: attempt.documentType,
          projectId: attempt.projectId || undefined,
          expiryDate: attempt.expiryDate || undefined,
          file: attempt.file,
          classification: attempt.classification,
          idempotencyKey: attempt.key
        });
      } catch (failure) {
        const status = (failure as { response?: { status?: number } })?.response?.status;
        if (!status || status >= 500) {
          setAmbiguousUploadAttempt(true);
        } else {
          setAmbiguousUploadAttempt(false);
        }
        throw failure;
      }
      uploadAttempt.current = null;
      setAmbiguousUploadAttempt(false);
      setTitle('');
      setExpiryDate('');
      setFile(null);
      setUploadClassification('');
      if (uploadFileInput.current) uploadFileInput.current.value = '';
      setNotice('Document uploaded for approval.');
      setPage(0);
    }, 'Unable to upload document.');
  }

  function abandonUploadAttempt() {
    uploadAttempt.current = null;
    setAmbiguousUploadAttempt(false);
    setError(null);
    setNotice('Previous interrupted upload attempt cleared.');
  }

  function submitReplacement(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!replacementDocumentId || !replacementFile) return;
    if (!replacementClassification) {
      setError('Select an evidence classification before uploading.');
      return;
    }
    void saveDocument(async () => {
      await validateDocumentFile(replacementFile);
      const current = replacementAttempt.current;
      if (current && (current.documentId !== replacementDocumentId || current.file !== replacementFile
        || current.classification !== replacementClassification)) {
        await getDocument(current.documentId);
        await queryClient.invalidateQueries({ queryKey: ['documents'] }, { throwOnError: true });
        replacementAttempt.current = null;
        throw new Error('Document versions have been refreshed. Review them before submitting a different replacement.');
      }
      const attempt = current ?? {
        documentId: replacementDocumentId, file: replacementFile,
        classification: replacementClassification, key: crypto.randomUUID()
      };
      replacementAttempt.current = attempt;
      await uploadDocumentVersion(attempt.documentId, attempt.file, attempt.key, attempt.classification);
      replacementAttempt.current = null;
      setReplacementDocumentId(null);
      setReplacementFile(null);
      setReplacementClassification('');
      setNotice('Replacement uploaded for approval.');
    }, 'Unable to upload the replacement.');
  }

  function approve(document: DocumentRecord, versionId: string) {
    void saveDocument(async () => {
      const approved = await approveDocumentVersion({ documentId: document.id, versionId });
      const listQueries = { queryKey: ['documents', 'page'] };
      const detailQuery = { queryKey: ['documents', 'detail', approved.id], exact: true };
      await Promise.all([
        queryClient.cancelQueries(listQueries),
        queryClient.cancelQueries(detailQuery)
      ]);
      queryClient.setQueriesData<DocumentListResponse>(listQueries, (previous) =>
        previous?.items.some((item) => item.id === approved.id)
          ? { ...previous, items: previous.items.map((item) => item.id === approved.id ? approved : item) }
          : previous
      );
      queryClient.setQueryData<DocumentRecord>(detailQuery.queryKey, approved);
      setNotice('Document version approved.');
    }, 'Unable to approve document version.');
  }

  function reviewClassification(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!classificationTarget || pendingWrite.current) return;
    void saveDocument(async () => {
      const reviewed = await classifyDocument(
        classificationTarget.id,
        classification,
        classificationReason,
        classificationTarget.classification,
        classificationTarget.updated_at
      );
      queryClient.setQueryData<DocumentRecord>(['documents', 'detail', reviewed.id], reviewed);
      setClassificationTarget(null);
      setClassificationReason('');
      setNotice('Evidence classification reviewed.');
    }, 'Unable to review evidence classification.');
  }

  async function download(document: DocumentRecord, versionId?: string) {
    if (downloadRequest.current) return;
    const controller = new AbortController();
    downloadRequest.current = controller;
    setDownloadError(undefined);
    setDownloadProgress({ received: 0 });
    try {
      const response = await getDocumentFile(document.id, versionId, controller.signal, (progress) => {
        if (downloadRequest.current === controller && !controller.signal.aborted) setDownloadProgress(progress);
      });
      if (controller.signal.aborted) return;
      if (response.superseded_warning) {
        setNotice('This is a superseded document version.');
      }
      downloadProtectedBlob(response.blob, response.filename);
    } catch (reason) {
      if (!controller.signal.aborted) {
        const error = normalizeApiError(reason,
          reason instanceof ProtectedContentError ? reason.message : 'Unable to download the document.');
        setDownloadError(error);
        if (isArchiveUnavailable(error)) void queryClient.invalidateQueries({ queryKey: ['documents'] });
      }
    } finally {
      if (downloadRequest.current === controller) {
        downloadRequest.current = null;
        setDownloadProgress(undefined);
      }
    }
  }

  async function openPreview(documentId: string, versionId: string, title: string) {
    clearPreview();
    const request = new AbortController();
    previewRequest.current = request;
    activePreview.current = { documentId, versionId, title };
    setPreview({ documentId, versionId, title, url: '' });
    setPreviewPending(true);
    setPreviewError(null);
    setError(null);
    try {
      const response = await getDocumentFile(documentId, versionId, request.signal);
      if (request.signal.aborted) return;
      const url = URL.createObjectURL(response.blob);
      previewBlob.current = url;
      const image = response.blob.type === 'image/jpeg' || response.blob.type === 'image/png';
      setPreview({ documentId, versionId, title, url, image });
      if (response.superseded_warning) setNotice('This is a superseded document version.');
    } catch (reason) {
      if (request.signal.aborted) return;
      const error = normalizeApiError(reason, 'Unable to load document preview.');
      setPreviewError(error);
      if (isArchiveUnavailable(error)) {
        activePreview.current = null;
        void queryClient.invalidateQueries({ queryKey: ['documents'] });
      }
    } finally {
      if (!request.signal.aborted) setPreviewPending(false);
    }
  }

  useEffect(() => {
    const refresh = () => {
      const current = activePreview.current;
      if (current) void openPreview(current.documentId, current.versionId, current.title);
    };
    window.addEventListener('focus', refresh);
    window.addEventListener('online', refresh);
    return () => {
      window.removeEventListener('focus', refresh);
      window.removeEventListener('online', refresh);
    };
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-end">
        <div>
          <p className="text-sm font-medium text-brand-600">Documents</p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h1 className="text-2xl font-semibold text-theme-text-primary">Document Library</h1>
            <PageGuide guide={recordGuides.documents} steps={['find', canManageDocuments && 'upload', documents.some((document) => document.allowed_actions?.includes('upload_version')) && 'replace', documents.some((document) => document.versions?.some((version) => version.allowed_actions?.includes('approve'))) && 'approve', documents.some((document) => document.allowed_actions?.includes('review_classification')) && 'classify']} />
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <input
            aria-label="Find projects by name or code"
            className="form-field"
            maxLength={100}
            onChange={(event) => setProjectSearch(event.target.value)}
            placeholder="Find projects"
            value={projectSearch}
          />
          <select
            aria-label="Filter documents by project"
            className="form-field"
            onChange={(event) => {
              retainProjectOption(event.target.value);
              setProjectId(event.target.value);
              setPage(0);
            }}
            value={projectId}
          >
            <option value="">All projects</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.code} - {project.name}
              </option>
            ))}
          </select>
          <input
            aria-label="Filter documents by type"
            className="form-field"
            list="document-type-options"
            onChange={(event) => {
              setFilterType(event.target.value);
              setPage(0);
            }}
            placeholder="All types"
            value={filterType}
          />
          <datalist id="document-type-options">
            {documentTypes.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </datalist>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-theme-text-muted" />
            <input
              aria-label="Search documents"
              className="form-field pl-9"
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search documents"
              value={search}
            />
          </div>
        </div>
      </div>

      {notice ? <Alert tone="success" message={notice} /> : null}
      {error ? <Alert tone="error" message={error} /> : null}
      {downloadError && <ApiErrorNotice error={downloadError} />}
      {downloadProgress && <div className="flex flex-wrap items-center gap-3 rounded-lg border border-theme-border bg-theme-card p-3">
        <span role="status" className="text-sm">Downloading document…</span>
        <progress aria-label="Document download progress" max={downloadProgress.total || undefined}
          value={downloadProgress.total ? downloadProgress.received : undefined} />
        <Button onClick={() => downloadRequest.current?.abort()}>Cancel download</Button>
      </div>}
      {projectsQuery.isError ? (
        <Alert tone="error" message={formatApiError(projectsQuery.error, 'Unable to load project options.')} />
      ) : null}
      {documentList.isError ? (
        <div>
          <Alert tone="error" message={formatApiError(documentList.error, 'Unable to load documents.')} />
          <button onClick={() => void documentList.refetch()} type="button">Retry loading documents</button>
        </div>
      ) : null}
      {focusedDocument.isError ? (
        <Alert tone="error" message={formatApiError(focusedDocument.error, 'Unable to open linked document.')} />
      ) : null}
      {projectId || projectSearch || filterType || search ? (
        <button
          className="form-field"
          onClick={() => {
            setProjectId('');
            setProjectSearch('');
            setFilterType('');
            setSearch('');
            setCommittedSearch('');
            setPage(0);
          }}
          type="button"
        >
          Clear filters
        </button>
      ) : null}

      <p className="text-sm text-theme-text-secondary" role="status">
        {resultTotal === null
          ? ''
          : `${resultTotal} matching document${resultTotal === 1 ? '' : 's'}`}
      </p>

      {canManageDocuments ? (
        <form
          className="grid grid-cols-1 gap-3 rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs sm:grid-cols-2 lg:grid-cols-3"
          onSubmit={submitUpload}
        >
          <input
            aria-label="Document title"
            className="form-field"
            disabled={pending}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Document title"
            required
            value={title}
          />
          <select
            aria-label="Upload document type"
            className="form-field"
            disabled={pending}
            onChange={(event) => setDocumentType(event.target.value)}
            value={documentType}
          >
            {documentTypes.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <select
            aria-label="Upload document project"
            className="form-field"
            disabled={pending}
            onChange={(event) => {
              retainProjectOption(event.target.value);
              setUploadProjectId(event.target.value);
            }}
            required={!canUseCompanyScope}
            value={uploadProjectId}
          >
            <option value="">{canUseCompanyScope ? 'Company-wide document' : 'Select a project'}</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>{project.code} - {project.name}</option>
            ))}
          </select>
          <input
            aria-label="Document expiry date"
            className="form-field"
            disabled={pending}
            onChange={(event) => setExpiryDate(event.target.value)}
            type="date"
            value={expiryDate}
          />
          {!['contract', 'invoice'].includes(documentType.trim().toLowerCase()) ? (
            <EvidenceClassificationField
              disabled={pending}
              onChange={setUploadClassification}
              value={uploadClassification}
            />
          ) : (
            <p className="text-sm text-theme-text-muted">
              Contracts and invoices are always financial and restricted.
            </p>
          )}
          <input
            accept={PDF_IMAGE_ACCEPT}
            aria-label="Document file"
            className="form-field"
            disabled={pending}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            ref={uploadFileInput}
            required
            type="file"
          />
          <button
            className="inline-flex min-h-10 items-center justify-center gap-2 rounded-md bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            disabled={pending}
            type="submit"
          >
            <FileUp className="h-4 w-4" />
            Upload
          </button>
          {ambiguousUploadAttempt ? (
            <button
              className="inline-flex min-h-10 items-center justify-center rounded-md border border-theme-border px-3 py-2 text-sm font-medium text-theme-text-primary"
              disabled={pending}
              onClick={abandonUploadAttempt}
              type="button"
            >
              Abandon previous attempt
            </button>
          ) : null}
        </form>
      ) : null}

      {documents.length === 0 ? (
        documentList.isError ? null : (
          <EmptyState
            description={documentList.isPending ? 'Fetching document records.' : 'No documents match these filters.'}
            title={documentList.isPending ? 'Loading documents' : 'No documents found'}
          />
        )
      ) : (
        <div className="grid gap-4">
          {documents.map((document) => {
            const canApprove = canManageDocuments && document.status !== 'archived';
            const outsideResults = document.id === focusedDocumentId &&
              !documentList.data?.items.some((item) => item.id === document.id);
            const active = document.versions.find(
              (version) => version.version === document.active_version
            );
            return (
              <article
                className={`min-w-0 rounded-lg border bg-theme-card p-4 shadow-xs [overflow-wrap:anywhere] ${
                  document.id === focusedDocumentId
                    ? 'border-brand-600 ring-2 ring-brand-600/20'
                    : 'border-theme-border'
                }`}
                key={document.id}
                ref={(element) => {
                  documentRefs.current[document.id] = element;
                }}
              >
                <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-start">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-theme-text-primary">
                        {document.title}
                      </h3>
                      <StatusBadge tone={document.status === 'active' ? 'success' : 'warning'}>
                        {document.status.replace('_', ' ')}
                      </StatusBadge>
                      <StatusBadge tone={document.classification === 'operational' ? 'success' : 'warning'}>
                        {document.classification === 'unclassified'
                          ? 'Unclassified · restricted'
                          : `${document.classification} evidence`}
                      </StatusBadge>
                    </div>
                    {outsideResults ? (
                      <p className="mt-1 text-sm text-theme-text-muted">Linked document outside the current results</p>
                    ) : null}
                    <p className="mt-1 text-sm text-theme-text-muted">
                      {document.document_type} · {projects.find((project) => project.id === document.project_id)?.name ??
                        (document.project_id ? 'Project document' : 'Company-wide')} · {active ? `Active v${active.version}` : 'No active version'}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {document.allowed_actions?.includes('review_classification') ? (
                      <button
                        className="form-field"
                        disabled={pending}
                        onClick={() => {
                          setClassificationTarget(document);
                          setClassification('operational');
                          setClassificationReason('');
                          setError(null);
                        }}
                        type="button"
                      >Review classification</button>
                    ) : canManageDocuments && document.classification === 'unclassified' &&
                      document.uploaded_by === user?.id ? (
                      <span className="text-sm text-theme-text-muted">Awaiting independent classification review</span>
                    ) : null}
                    {document.allowed_actions?.includes('upload_version') && replacementDocumentId !== document.id ? (
                      <button
                        className="form-field"
                        disabled={pending}
                        onClick={() => {
                          setReplacementFile(null);
                          setReplacementClassification('');
                          setReplacementDocumentId(document.id);
                        }}
                        type="button"
                      >
                        Upload replacement
                      </button>
                    ) : null}
                    {active && !versionAvailabilityLabel(active.storage_availability) ? (
                      <>
                        <button
                          className="inline-flex min-h-11 items-center gap-2 rounded-md border border-theme-border-control px-3 py-2 text-sm font-semibold text-theme-text-secondary md:min-h-10"
                          disabled={previewPending}
                          onClick={(event) => {
                            previewTrigger.current = event.currentTarget;
                            void openPreview(document.id, active.id, document.title);
                          }}
                          type="button"
                        >
                          <Eye className="h-4 w-4" />
                          View
                        </button>
                        <button
                          className="inline-flex min-h-11 items-center gap-2 rounded-md border border-theme-border-control px-3 py-2 text-sm font-semibold text-theme-text-secondary md:min-h-10"
                          disabled={Boolean(downloadProgress)}
                          onClick={() => void download(document)}
                          type="button"
                        >
                          <Download className="h-4 w-4" />
                          Download
                        </button>
                      </>
                    ) : null}
                  </div>
                </div>
                {replacementDocumentId === document.id ? (
                  <form className="mt-4 flex flex-wrap items-center gap-3" onSubmit={submitReplacement}>
                    <EvidenceClassificationField
                      disabled={pending}
                      id={`replacement-classification-${document.id}`}
                      onChange={setReplacementClassification}
                      value={replacementClassification}
                    />
                    <label className="text-sm">
                      Replacement file · PDF, JPEG, PNG up to 60 MiB
                      <input
                        accept={PDF_IMAGE_ACCEPT}
                        className="form-field block"
                        disabled={pending}
                        onChange={(event) => {
                          setReplacementFile(event.target.files?.[0] ?? null);
                        }}
                        type="file"
                      />
                    </label>
                    <button className="form-field" disabled={pending || !replacementFile} type="submit">
                      Upload for approval
                    </button>
                    <button
                      className="form-field"
                      disabled={pending}
                      onClick={() => {
                        setReplacementDocumentId(null);
                        setReplacementFile(null);
                        setReplacementClassification('');
                      }}
                      type="button"
                    >
                      Cancel replacement
                    </button>
                  </form>
                ) : null}
                <div className="mt-4 grid gap-2 text-sm text-theme-text-secondary">
                  {document.versions.map((version) => {
                    const availability = versionAvailabilityLabel(version.storage_availability);
                    return (
                      <div
                        className={`flex flex-wrap items-center justify-between gap-2 rounded-md px-2 py-1 ${
                          version.id === focusedVersionId ? 'bg-theme-main' : ''
                        }`}
                        key={version.id}
                      >
                        <span className="min-w-0 break-words">
                          v{version.version} - {version.original_name}
                        </span>
                        <div className="min-w-0 flex flex-wrap items-center gap-2">
                          <span>{version.status.replace('_', ' ')}</span>
                          {availability ? (
                            <StatusBadge tone="warning">{availability}</StatusBadge>
                          ) : (
                            <button
                              className="form-field"
                              onClick={() => void download(document, version.id)}
                              type="button"
                            >
                              Download v{version.version}
                            </button>
                          )}
                          {version.allowed_actions?.includes('approve') ? (
                            <button
                              className="form-field"
                              disabled={pending}
                              onClick={() => approve(document, version.id)}
                              type="button"
                            >
                              Approve v{version.version}
                            </button>
                          ) : null}
                          {canApprove && version.status === 'pending_approval' &&
                          version.uploaded_by === user?.id ? (
                            <span className="text-sm text-theme-text-muted">
                              Awaiting approval by another authorized user
                            </span>
                          ) : null}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </article>
            );
          })}
        </div>
      )}

      {page > 0 || totalPages > 1 ? (
        <nav aria-label="Document pages" className="flex items-center justify-end gap-3">
          <button
            className="form-field disabled:opacity-50"
            disabled={page === 0 || pagingDisabled}
            onClick={() => setPage(page - 1)}
            type="button"
          >
            Previous
          </button>
          <span className="text-sm text-theme-text-secondary" aria-live="polite">
            Page {page + 1}{documentList.data ? ` of ${totalPages}` : ''}
          </span>
          <button
            className="form-field disabled:opacity-50"
            disabled={page + 1 >= totalPages || pagingDisabled}
            onClick={() => setPage(page + 1)}
            type="button"
          >
            Next
          </button>
        </nav>
      ) : null}

      {preview ? (
        <Dialog open title={preview.title} closeLabel="Close preview" placement="right" returnFocus={previewTrigger} onClose={() => {
          clearPreview();
          activePreview.current = null;
          setPreview(null);
          setPreviewPending(false);
          setPreviewError(null);
        }}>
          {(!previewError || !isArchiveUnavailable(previewError)) && (
            <button className="form-button mb-3" disabled={previewPending}
              onClick={() => void openPreview(preview.documentId, preview.versionId, preview.title)} type="button">
              {previewPending ? 'Refreshing…' : 'Refresh preview'}
            </button>
          )}
          {previewError ? <ApiErrorNotice error={previewError} /> : null}
          {previewPending ? <p role="status">Loading preview…</p> : null}
          {preview.url && (preview.image ? (
            <img className="max-w-full" src={preview.url} alt={preview.title} />
          ) : (
            <div>
              <a className="button-secondary" href={preview.url} target="_blank" rel="noopener noreferrer">
                Open PDF in a new tab
              </a>
            </div>
          ))}
        </Dialog>
      ) : null}
      {classificationTarget ? (
        <Dialog open title={`Review ${classificationTarget.title}`} busy={pending} onClose={() => setClassificationTarget(null)}>
          <form className="w-full max-w-lg space-y-4 rounded-lg bg-theme-card p-5" onSubmit={reviewClassification}>
            <p className="text-sm text-theme-text-secondary">Unclassified files stay restricted until an independent reviewer records their classification.</p>
            <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-1">
              <label className="block space-y-1 text-sm">
              <span>Classification</span>
              <select className="form-field w-full" disabled={pending} onChange={(event) => setClassification(event.target.value as 'operational' | 'financial')} value={classification}>
                <option value="operational">Operational evidence</option>
                {canViewFinancial ? <option value="financial">Financial evidence</option> : null}
              </select>
            </label>
              <HelpTooltip topic={recordHelp.classification} />
            </div>
            <label className="block space-y-1 text-sm">
              <span>Review reason</span>
              <textarea className="form-field min-h-24 w-full" disabled={pending} maxLength={500} minLength={3} onChange={(event) => setClassificationReason(event.target.value)} required value={classificationReason} />
            </label>
            {error ? <Alert message={error} tone="error" /> : null}
            <div className="flex justify-end gap-2">
              <button className="form-field" disabled={pending} onClick={() => setClassificationTarget(null)} type="button">Cancel</button>
              <button className="form-field" disabled={pending || classificationReason.trim().length < 3} type="submit">Save review</button>
            </div>
          </form>
        </Dialog>
      ) : null}
    </div>
  );
}

function Alert({ message, tone }: { message: string; tone: 'error' | 'success' }) {
  const Icon = tone === 'success' ? Check : AlertTriangle;
  const cls = tone === 'success' ? 'alert-success' : 'alert-error';
  return (
    <div className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm ${cls}`} role={tone === 'error' ? 'alert' : 'status'}>
      <Icon className="h-4 w-4" />
      <span>{message}</span>
    </div>
  );
}

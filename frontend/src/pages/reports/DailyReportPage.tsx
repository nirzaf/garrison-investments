import { WorkflowTimeline } from '../../components/shared/WorkflowTimeline';
import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, Check, Save, Send } from 'lucide-react';
import { FormEvent, lazy, Suspense, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { getBrowserSession } from '../../api/browserSession';
import { sameScope, type OfflineScope } from '../../api/offlineDb';
import { formatApiError, isAccessDenied, normalizeApiError } from '../../api/errors';
import { MAX_REPORT_PHOTOS, PDF_IMAGE_ACCEPT, REPORT_PHOTO_ACCEPT } from '../../api/fileValidation';
import {
  clearReportDraft,
  checkReportDraftAccess,
  purgeDeniedReportProject,
  flushAfterQueueWrite,
  flushPhotoQueue,
  getReportDraft,
  getQueuedUploadIssues,
  isReportSyncActive,
  queueFiles,
  queuedPhotoCount,
  queuedDraftPhotoCount,
  acknowledgeReportEvidenceRevision,
  registerBackgroundSync,
  removeQueuedUploadIssue,
  saveReportDraft,
  type QueuedUploadIssue
} from '../../api/offlineQueue';
import {
  listPhotos,
  prepareMediaFiles,
  uploadMediaFiles,
  type MediaUploadIntent,
  type PhotoRecord
} from '../../api/photos';
import { listReportProjectOptions, type ProjectOption } from '../../api/projects';
import {
  getDailyReport,
  downloadReportPdf,
  listDailyReports,
  submitDailyReport,
  type DailyReportPayload,
  type DailyReportRecord
} from '../../api/reports';
import {
  listReportSupervisorUpdates,
  listSupervisorUpdates,
  type SupervisorUpdateRecord
} from '../../api/supervisorUpdates';
import { EmptyState } from '../../components/shared/EmptyState';
import { Button } from '../../components/shared/Button';
import { GuideHint } from '../../components/help/GuideHint';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { PageGuide } from '../../components/help/PageGuide';
import { StatusBadge } from '../../components/shared/StatusBadge';
import {
  EvidenceClassificationField,
  type EvidenceClassification
} from '../../components/evidence/EvidenceClassificationField';
import { useAuth } from '../../context/useAuth';
import { createEmptyPayload, emptyPayload, extraValue, formHasDraftContent, parseRefs, reportForm,
  withManpowerTotals, type ReportExtraField } from './dailyReportForm';
import { DynamicRows, Field, RemoveButton, ReportMetadata, SectionHeader } from './DailyReportFormSections';
import { DailyReportDraftStatus, type DraftStatus } from './DailyReportDraftStatus';

const ReportPdfCopyBody = lazy(() => import('./PdfEvidenceActions')
  .then(({ ReportPdfCopyBody }) => ({ default: ReportPdfCopyBody })));

const storageFullMessage =
  'Browser storage is full. Your changes are still in this form. Free space and retry before closing this page.';

const t = (str: string) => str;
const emptyReports: DailyReportRecord[] = [];

function ReportPdfCopy({ reportId, revision }: { reportId: string; revision: number }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="mt-3 rounded-md border border-theme-border p-2 text-sm"
      onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="min-h-11 cursor-pointer py-2 font-medium">PDF evidence copy</summary>
      {open && (
        <Suspense fallback={<p role="status">Opening PDF controls…</p>}>
          <ReportPdfCopyBody reportId={reportId} revision={revision} />
        </Suspense>
      )}
    </details>
  );
}

export function DailyReportPage() {
  const { user } = useAuth();
  const currentUserId = user?.id;
  const browserScope = getBrowserSession()?.scope;
  const scope = browserScope?.ownerUserId === currentUserId ? browserScope : undefined;
  const [searchParams] = useSearchParams();
  const focusedReportId = searchParams.get('reportId');
  const [projects, setProjects] = useState<ProjectOption[]>([]);
  const [supervisorUpdates, setSupervisorUpdates] = useState<SupervisorUpdateRecord[]>([]);
  const [form, setForm] = useState(createEmptyPayload);
  const projectInput = useRef<HTMLSelectElement>(null);
  const [reportResult, setReportResult] = useState<{ scope: OfflineScope; projectId: string; items: DailyReportRecord[] }>();
  const visibleReportResult = reportResult?.projectId === form.project_id && sameScope(scope, reportResult.scope)
    ? reportResult : undefined;
  const reportList = visibleReportResult?.items ?? emptyReports;
  const reportRequest = useRef<AbortController | null>(null);
  const currentProject = useRef(form.project_id);
  useLayoutEffect(() => { currentProject.current = form.project_id; }, [form.project_id]);
  const focusedReport = useQuery({
    queryKey: ['daily-report', 'detail', currentUserId, focusedReportId],
    queryFn: ({ signal }) => getDailyReport(focusedReportId!, scope, signal),
    enabled: Boolean(
      currentUserId && focusedReportId && !reportList.some((report) => report.id === focusedReportId)
    ),
    retry: false
  });
  const linkedReport = focusedReport.isSuccess ? focusedReport.data : null;
  const reports = useMemo(
    () => linkedReport && !reportList.some((report) => report.id === linkedReport.id)
      ? [linkedReport, ...reportList]
      : reportList,
    [linkedReport, reportList]
  );
  const linkedReportError = focusedReport.isError
    ? formatApiError(focusedReport.error, 'Unable to open linked report.')
    : null;
  const [photoNames, setPhotoNames] = useState('');
  const [attachmentNames, setAttachmentNames] = useState('');
  const [uploadedFiles, setUploadedFiles] = useState<PhotoRecord[]>([]);
  const [evidenceClassification, setEvidenceClassification] = useState<EvidenceClassification | ''>('');
  const [failedUpload, setFailedUpload] = useState<{
    entityId: string;
    items: MediaUploadIntent[];
  } | null>(null);
  const [queuedDraftPhotos, setQueuedDraftPhotos] = useState(0);
  const [uploadPending, setUploadPending] = useState(false);
  const uploadInProgress = useRef(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedReportId, setSavedReportId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [draftStatus, setDraftStatus] = useState<DraftStatus>('idle');
  const [queuedUploads, setQueuedUploads] = useState(0);
  const [syncConflicts, setSyncConflicts] = useState(0);
  const [queuedUploadIssues, setQueuedUploadIssues] = useState<QueuedUploadIssue[]>([]);
  const [queuedUploadPending, setQueuedUploadPending] = useState(false);
  const [draftHydrated, setDraftHydrated] = useState(false);
  const [draftAccessMessage, setDraftAccessMessage] = useState<string | null>(null);
  const [draftAccessAttempt, setDraftAccessAttempt] = useState(0);
  const [isOnline, setIsOnline] = useState(() => navigator.onLine);
  const reportRefs = useRef<Record<string, HTMLElement | null>>({});
  const persistedDraftSnapshot = useRef(JSON.stringify(form));
  const serverSavedSnapshot = useRef(JSON.stringify(form));
  const draftKey = useRef<string | null>(null);
  const baseRevision = useRef<number | undefined>(undefined);

  const getDraftKey = useCallback(() => {
    draftKey.current ??= `local-${crypto.randomUUID()}`;
    return draftKey.current;
  }, []);

  const selectedProject = useMemo(
    () => projects.find((project) => project.id === form.project_id),
    [form.project_id, projects]
  );
  const canSubmitReports = user?.permissions?.includes('reports:submit') ?? false;
  const saveLocalDraft = useCallback(
    (payload: DailyReportPayload) =>
      scope
        ? saveReportDraft(
            scope,
            payload,
            getDraftKey(),
            savedReportId
              ? { id: savedReportId, engineerId: scope.ownerUserId, revision: baseRevision.current }
              : undefined
          )
        : Promise.resolve(false),
    [getDraftKey, savedReportId, scope]
  );

  const showDraftSaveError = useCallback((error: unknown, fallback: string) => {
    if (error instanceof DOMException && error.name === 'QuotaExceededError') {
      setDraftStatus((status) => (status === 'conflict' ? status : 'storage-full'));
      setError(storageFullMessage);
    } else {
      setError(formatApiError(error, fallback));
    }
  }, []);

  const loadReports = useCallback(async (projectId = '') => {
    if (!scope || currentProject.current !== projectId) return;
    reportRequest.current?.abort();
    const controller = new AbortController();
    reportRequest.current = controller;
    try {
      const response = await listDailyReports({ project_id: projectId || undefined }, controller.signal);
      if (!controller.signal.aborted && sameScope(getBrowserSession()?.scope, scope)) {
        setReportResult({ scope, projectId, items: response.items });
      }
    } catch (failure) {
      if (controller.signal.aborted || !sameScope(getBrowserSession()?.scope, scope)) return;
      if (isAccessDenied(failure)) setReportResult(undefined);
      throw failure;
    }
  }, [scope]);

  useEffect(() => {
    if (!scope) return;
    const controller = new AbortController();
    void listReportProjectOptions({ limit: 100 }, controller.signal)
      .then(({ items }) => { if (!controller.signal.aborted) setProjects(items); })
      .catch((failure) => {
        if (!controller.signal.aborted && !normalizeApiError(failure, '').cancelled) {
          if (isAccessDenied(failure)) setProjects([]);
          setError(formatApiError(failure, 'Unable to load report projects.'));
        }
      });
    return () => controller.abort();
  }, [scope]);

  useEffect(() => {
    let active = true;
    void loadReports(form.project_id).catch((failure) => {
      if (active) setError(formatApiError(failure, 'Unable to load reports.'));
    });
    return () => { active = false; reportRequest.current?.abort(); };
  }, [form.project_id, loadReports]);

  useEffect(() => {
    if (!scope) return;
    let mounted = true;
    const controller = new AbortController();
    const active = () => mounted && sameScope(getBrowserSession()?.scope, scope);

    async function restoreDraft() {
      if (!scope) return;
      let deniedProject: string | undefined;
      try {
        const draft = await getReportDraft(scope);
        if (!active()) return;
        if (draft?.payload && formHasDraftContent(draft.payload)) {
          const localOnly = !draft.serverReport && !draft.pendingCreate &&
            draft.authoredGeneration === scope.generation;
          if (!(localOnly && (!navigator.onLine || !draft.payload.project_id))) {
            const authorized = await checkReportDraftAccess(
              scope, draft, controller.signal, (id) => { deniedProject = id; }
            );
            if (!active()) return;
            if (!authorized) {
              setDraftAccessMessage('This saved draft needs review before it can be reopened.');
              return;
            }
          }
          if (draftKey.current !== draft.localDraftId) {
            draftKey.current = draft.localDraftId;
            setSavedReportId(draft.serverReport?.id ?? null);
            baseRevision.current = draft.baseServerRevision;
            setForm(draft.payload);
            setPhotoNames(draft.payload.photo_refs.map(({ name }) => name).join('\n'));
            setAttachmentNames(draft.payload.attachment_refs.map(({ name }) => name).join('\n'));
            persistedDraftSnapshot.current = JSON.stringify(draft.payload);
            setDraftStatus(draft.syncState);
          }
        }
        setDraftAccessMessage(null);
        setDraftHydrated(true);
      } catch {
        if (!active()) return;
        setDraftAccessMessage('This draft is unavailable. Connect to the portal and check access again.');
        if (deniedProject) {
          draftKey.current = null;
          setSavedReportId(null);
          setForm(emptyPayload);
          setPhotoNames('');
          setAttachmentNames('');
          setUploadedFiles([]);
          setFailedUpload(null);
          setReportResult((result) => result && { ...result, items: result.items.filter((row) => row.project_id !== deniedProject) });
          setProjects((rows) => rows.filter((row) => row.id !== deniedProject));
          setQueuedDraftPhotos(0);
          setQueuedUploadIssues([]);
          setQueuedUploads(0);
          await purgeDeniedReportProject(scope, deniedProject).catch(() => {});
        }
      }
    }

    function recheck() {
      setDraftHydrated(false);
      setDraftAccessMessage(null);
      setDraftAccessAttempt((attempt) => attempt + 1);
    }

    void restoreDraft();
    window.addEventListener('online', recheck);
    return () => {
      mounted = false;
      controller.abort();
      window.removeEventListener('online', recheck);
    };
  }, [scope, draftAccessAttempt]);

  useEffect(() => {
    if (!draftHydrated || !scope) return;
    const snapshot = JSON.stringify(form);
    if (snapshot === persistedDraftSnapshot.current || snapshot === serverSavedSnapshot.current) {
      return;
    }
    const active = () => sameScope(getBrowserSession()?.scope, scope);
    const onError = (error: unknown) => {
      if (active()) showDraftSaveError(error, 'Unable to save the local draft.');
    };
    if (!formHasDraftContent(form)) {
      const localDraftId = draftKey.current;
      if (!localDraftId) return;
      const timer = window.setTimeout(() => {
        void clearReportDraft(scope, localDraftId)
          .then(() => {
            if (!active()) return;
            persistedDraftSnapshot.current = snapshot;
            setDraftStatus('idle');
          })
          .catch(onError);
      }, 800);
      return () => window.clearTimeout(timer);
    }
    const continueSync = isReportSyncActive(scope);
    const save = () => {
      void saveLocalDraft(form)
        .then((saved) => {
          if (!saved || !active()) return;
          persistedDraftSnapshot.current = snapshot;
          setDraftStatus((current) => (current === 'conflict' ? current : 'local'));
          setError((current) => (current === storageFullMessage ? null : current));
          if (continueSync && navigator.onLine) void flushPhotoQueue(true).catch(() => {});
        })
        .catch(onError);
    };
    const timer = window.setTimeout(save, 800);
    const interval = window.setInterval(save, 30_000);
    return () => {
      window.clearTimeout(timer);
      window.clearInterval(interval);
    };
  }, [draftHydrated, form, saveLocalDraft, scope, showDraftSaveError]);

  useEffect(() => {
    if (!scope) return;
    let mounted = true;
    const refreshQueuedCount = () => {
      void Promise.all([
        queuedPhotoCount(scope),
        draftKey.current ? queuedDraftPhotoCount(scope, draftKey.current) : 0,
        draftKey.current ? getQueuedUploadIssues(scope, draftKey.current) : []
      ])
        .then(([count, photos, issues]) => {
          if (!mounted || !sameScope(getBrowserSession()?.scope, scope)) return;
          setQueuedUploads(count);
          setQueuedDraftPhotos(photos);
          setQueuedUploadIssues(issues);
        })
        .catch(() => {});
    };
    const refreshDraftState = () => {
      const localDraftId = draftKey.current;
      if (!localDraftId) return;
      void getReportDraft(scope, localDraftId)
        .then((draft) => {
          if (
            !draft ||
            !mounted ||
            !sameScope(getBrowserSession()?.scope, scope) ||
            draftKey.current !== localDraftId
          )
            return;
          setDraftStatus((status) => (status === 'storage-full' ? status : draft.syncState));
          if (draft.serverReport) {
            setSavedReportId(draft.serverReport.id);
            baseRevision.current = draft.baseServerRevision;
            if (
              draft.syncState === 'saved' &&
              draft.lastSyncedLocalRevision >= draft.localRevision
            ) {
              serverSavedSnapshot.current = JSON.stringify(draft.payload);
            }
          }
        })
        .catch(() => {});
    };
    const syncQueued = () => {
      setIsOnline(true);
      void flushPhotoQueue()
        .then(() => {
          refreshQueuedCount();
          refreshDraftState();
        })
        .catch(() => {});
    };
    const handleSync = (event: Event) => {
      const { scope: source, conflicts } = (
        event as CustomEvent<{
          scope: OfflineScope;
          conflicts: number;
        }>
      ).detail;
      if (!sameScope(source, scope)) return;
      refreshQueuedCount();
      refreshDraftState();
      setSyncConflicts(conflicts);
    };
    const handleOffline = () => setIsOnline(false);
    window.addEventListener('online', syncQueued);
    window.addEventListener('offline', handleOffline);
    window.addEventListener('photo-queue-sync-complete', handleSync);
    refreshQueuedCount();
    if (navigator.onLine) syncQueued();
    return () => {
      mounted = false;
      window.removeEventListener('online', syncQueued);
      window.removeEventListener('offline', handleOffline);
      window.removeEventListener('photo-queue-sync-complete', handleSync);
    };
  }, [scope]);

  useEffect(() => {
    if (!scope || !savedReportId) return;
    let controller: AbortController | undefined;
    const loadFiles = async () => {
      controller?.abort();
      const request = new AbortController();
      controller = request;
      const files: PhotoRecord[] = [];
      try {
        do {
          const page = await listPhotos(
            { entityType: 'daily_report', entityId: savedReportId, offset: files.length },
            request.signal
          );
          files.push(...page.items);
          if (!page.items.length || files.length >= page.total) break;
        } while (!request.signal.aborted);
        if (!request.signal.aborted && sameScope(getBrowserSession()?.scope, scope)) {
          setUploadedFiles(files);
        }
      } catch (error) {
        if (
          !request.signal.aborted &&
          navigator.onLine &&
          sameScope(getBrowserSession()?.scope, scope)
        ) {
          setError(formatApiError(error, 'Unable to load the saved report attachments.'));
        }
      }
    };
    const refreshFiles = (event: Event) => {
      const { scope: source } = (event as CustomEvent<{ scope: OfflineScope }>).detail;
      if (sameScope(source, scope)) void loadFiles();
    };
    void loadFiles();
    window.addEventListener('photo-queue-sync-complete', refreshFiles);
    return () => {
      controller?.abort();
      window.removeEventListener('photo-queue-sync-complete', refreshFiles);
    };
  }, [savedReportId, scope]);

  useEffect(() => {
    if (!form.project_id) {
      setSupervisorUpdates([]);
      return;
    }
    let active = true;
    const controller = new AbortController();
    void Promise.all([
      listSupervisorUpdates({ project_id: form.project_id, status: 'verified' }, controller.signal),
      savedReportId ? listReportSupervisorUpdates(savedReportId, controller.signal) : Promise.resolve([])
    ])
      .then(([submitted, linked]) => {
        if (!active) return;
        const updates = new Map(submitted.items.filter((update) =>
          update.eligible_for_report ||
          (savedReportId && update.verified_report_id === savedReportId)
        ).map((update) => [update.id, update]));
        for (const update of linked) {
          if (update.project_id === form.project_id) updates.set(update.id, update);
        }
        setSupervisorUpdates([...updates.values()]);
      })
      .catch((failure) => {
        if (!active || normalizeApiError(failure, '').cancelled) return;
        if (isAccessDenied(failure)) setSupervisorUpdates([]);
        setError(formatApiError(failure, 'Unable to load supervisor updates.'));
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [form.project_id, savedReportId]);

  useEffect(() => {
    if (!focusedReportId) return;
    const element = reportRefs.current[focusedReportId];
    element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [focusedReportId, reports]);

  function validate() {
    const nextErrors: Record<string, string> = {};
    if (!form.project_id) nextErrors.project_id = 'Select a project.';
    if (!form.report_date) nextErrors.report_date = 'Select a date.';
    if (!form.work_location.trim()) nextErrors.work_location = 'Enter the work location.';
    if (!form.work_completed.trim()) nextErrors.work_completed = 'Enter work completed.';
    if (!form.next_day_plan.trim()) nextErrors.next_day_plan = 'Enter the next-day plan.';
    if (!extraValue(form, 'weather_condition').trim()) {
      nextErrors.weather_condition = 'Select or enter the weather condition.';
    }
    if (!extraValue(form, 'site_visitors').trim()) {
      nextErrors.site_visitors = 'Enter site visitors or write none.';
    }
    if (!extraValue(form, 'subcontractors').trim()) {
      nextErrors.subcontractors = 'Enter subcontractors or write none.';
    }
    if (!extraValue(form, 'wir_number').trim()) {
      nextErrors.wir_number = 'Enter the WIR number or write not required.';
    }
    if (Number(form.progress_percentage) < 0 || Number(form.progress_percentage) > 100) {
      nextErrors.progress_percentage = 'Progress must be between 0 and 100.';
    }
    if (form.manpower_entries.some((entry) => !entry.trade.trim())) {
      nextErrors.manpower_entries = 'Every manpower row needs a trade.';
    }
    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  }

  function buildPayload(): DailyReportPayload {
    return {
      ...form,
      manpower_entries: form.manpower_entries.filter((entry) => entry.trade.trim()),
      equipment_entries: form.equipment_entries.filter((entry) => entry.equipment_name.trim()),
      material_consumption: form.material_consumption.filter((entry) => entry.material_name.trim())
    };
  }

  const clearFieldError = useCallback((field: string) => {
    setErrors((current) => {
      if (!current[field]) return current;
      const next = { ...current };
      delete next[field];
      return next;
    });
  }, []);

  const updateExtraField = useCallback(
    (key: ReportExtraField, value: string) => {
      clearFieldError(key);
      setForm((current) => ({
        ...current,
        extra_fields: {
          ...current.extra_fields,
          [key]: value
        }
      }));
    },
    [clearFieldError]
  );

  const handleMetadataChange = useCallback(
    (field: 'project_id' | 'report_date' | 'work_location' | 'progress_percentage', value: string) => {
      setForm((current) => ({ ...current, [field]: value }));
      clearFieldError(field);
    },
    [clearFieldError]
  );

  const handleCheckDraftAccess = useCallback(() => {
    setDraftAccessMessage(null);
    setDraftAccessAttempt((attempt) => attempt + 1);
  }, []);

  async function resumeReport(report: DailyReportRecord) {
    const hasLocalEdits =
      formHasDraftContent({ ...form, project_id: '' }) &&
      JSON.stringify(form) !== serverSavedSnapshot.current;
    if (
      hasLocalEdits &&
      !window.confirm('Open the server draft? Other local drafts stay on this device.')
    )
      return;

    const payload = reportForm(report);
    const snapshot = JSON.stringify(payload);
    setError(null);
    setErrors({});
    setIsSaving(true);
    setSavedReportId(report.id);
    draftKey.current = draftKey.current && savedReportId === report.id ? draftKey.current : null;
    baseRevision.current = report.revision;
    setForm(payload);
    setPhotoNames(payload.photo_refs.map(({ name }) => name).join('\n'));
    setAttachmentNames(payload.attachment_refs.map(({ name }) => name).join('\n'));
    setUploadedFiles([]);
    setFailedUpload(null);
    setQueuedDraftPhotos(0);
    serverSavedSnapshot.current = snapshot;
    persistedDraftSnapshot.current = snapshot;
    setDraftStatus('idle');
    setNotice(
      report.rejection_comments
        ? `Review feedback: ${report.rejection_comments}`
        : 'Report reopened.'
    );
    try {
      if (!scope) return;
      await saveReportDraft(
        scope,
        payload,
        getDraftKey(),
        {
          id: report.id,
          engineerId: report.engineer_id,
          revision: report.revision
        },
        true
      );
    } catch (loadError) {
      setError(formatApiError(loadError, 'Unable to save the reopened report on this device.'));
    } finally {
      setIsSaving(false);
    }
  }

  async function saveDraft() {
    if (!scope || !validate()) return null;
    setIsSaving(true);
    setError(null);
    setNotice(null);
    const localDraftId = getDraftKey();
    try {
      const payload = buildPayload();
      const saved = await saveReportDraft(
        scope,
        payload,
        localDraftId,
        savedReportId
          ? { id: savedReportId, engineerId: scope.ownerUserId, revision: baseRevision.current }
          : undefined
      );
      if (!saved) return null;
      if (!navigator.onLine) {
        setDraftStatus('local');
        setNotice('Daily report draft saved on this device.');
        return null;
      }
      setDraftStatus('syncing');
      await flushPhotoQueue(true);
      const result = await getReportDraft(scope, localDraftId);
      if (!result || !sameScope(getBrowserSession()?.scope, scope)) return null;
      setDraftStatus(result.syncState);
      if (result.syncState !== 'saved' || !result.serverReport) {
        setError(
          result.syncState === 'conflict'
            ? 'The server report changed. Your local draft is still available.'
            : 'The draft is saved locally. Resolve the issue or retry synchronization.'
        );
        return null;
      }
      const reportId = result.serverReport.id;
      setSavedReportId(reportId);
      baseRevision.current = result.baseServerRevision;
      serverSavedSnapshot.current = JSON.stringify(payload);
      persistedDraftSnapshot.current = JSON.stringify(payload);
      setNotice('Daily report draft saved.');
      await loadReports(payload.project_id);
      return reportId;
    } catch (saveError) {
      showDraftSaveError(saveError, 'Unable to save the daily report.');
      return null;
    } finally {
      setIsSaving(false);
    }
  }

  async function removeQueuedUpload(issue: QueuedUploadIssue) {
    if (
      !scope ||
      queuedUploadPending ||
      !window.confirm(`Remove the local queued copy of ${issue.name}?`)
    )
      return;
    setQueuedUploadPending(true);
    try {
      await removeQueuedUploadIssue(scope, issue.id);
      const [count, issues] = await Promise.all([
        queuedPhotoCount(scope),
        draftKey.current ? getQueuedUploadIssues(scope, draftKey.current) : []
      ]);
      if (!sameScope(getBrowserSession()?.scope, scope)) return;
      setQueuedUploads(count);
      setQueuedUploadIssues(issues);
    } catch {
      setError('Unable to remove the local queued file.');
    } finally {
      setQueuedUploadPending(false);
    }
  }

  async function retryQueuedUploads() {
    if (queuedUploadPending || !isOnline) return;
    setQueuedUploadPending(true);
    try {
      await flushPhotoQueue(true);
    } catch {
      setError('Unable to retry the queued uploads.');
    } finally {
      setQueuedUploadPending(false);
    }
  }

  async function reloadServerDraft() {
    if (!scope || !savedReportId) return;
    try {
      const latest = await getDailyReport(savedReportId, scope);
      if (latest.status !== 'draft') {
        setError(
          'The server report is no longer editable. You can keep this draft or copy the text into a new one.'
        );
        return;
      }
      await resumeReport(latest);
    } catch (loadError) {
      setError(formatApiError(loadError, 'Unable to reload the server report.'));
    }
  }

  function copyDraftText() {
    if (
      !window.confirm(
        'Copy the report text into a new draft? Linked evidence will stay with the existing report.'
      )
    )
      return;
    draftKey.current = null;
    baseRevision.current = undefined;
    setSavedReportId(null);
    setUploadedFiles([]);
    setPhotoNames('');
    setAttachmentNames('');
    setError(null);
    setDraftStatus('local');
    setForm({
      ...createEmptyPayload(),
      project_id: form.project_id,
      work_location: form.work_location,
      work_completed: form.work_completed,
      next_day_plan: form.next_day_plan,
      safety_notes: form.safety_notes,
      delay_notes: form.delay_notes
    });
  }

  const draftActionHandlers = useRef({
    reloadServerDraft,
    copyDraftText,
    saveDraft,
    removeQueuedUpload,
    retryQueuedUploads
  });
  useLayoutEffect(() => {
    draftActionHandlers.current = {
      reloadServerDraft,
      copyDraftText,
      saveDraft,
      removeQueuedUpload,
      retryQueuedUploads
    };
  });
  const handleReloadServerDraft = useCallback(() => {
    void draftActionHandlers.current.reloadServerDraft();
  }, []);
  const handleCopyDraftText = useCallback(() => {
    draftActionHandlers.current.copyDraftText();
  }, []);
  const handleSaveDraft = useCallback(() => {
    void draftActionHandlers.current.saveDraft();
  }, []);
  const handleRemoveQueuedUpload = useCallback((issue: QueuedUploadIssue) => {
    void draftActionHandlers.current.removeQueuedUpload(issue);
  }, []);
  const handleRetryQueuedUploads = useCallback(() => {
    void draftActionHandlers.current.retryQueuedUploads();
  }, []);

  async function submitReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!scope || !validate()) return;
    if (!navigator.onLine) {
      setError('Reconnect to submit this report. Your draft can be saved locally.');
      return;
    }
    const unchanged = JSON.stringify(buildPayload()) === serverSavedSnapshot.current;
    const reportId = savedReportId && unchanged ? savedReportId : await saveDraft();
    if (!reportId) return;
    setIsSaving(true);
    setError(null);
    setNotice(null);
    try {
      const report = await submitDailyReport(reportId, scope);
      const resetForm = createEmptyPayload();
      setForm(resetForm);
      setPhotoNames('');
      setAttachmentNames('');
      setUploadedFiles([]);
      setFailedUpload(null);
      setQueuedDraftPhotos(0);
      setSavedReportId(null);
      baseRevision.current = undefined;
      if (draftKey.current) await clearReportDraft(scope, draftKey.current);
      draftKey.current = null;
      serverSavedSnapshot.current = JSON.stringify(resetForm);
      persistedDraftSnapshot.current = JSON.stringify(resetForm);
      setDraftStatus('idle');
      setNotice(`Daily report ${report.report_number} submitted.`);
      await loadReports(report.project_id);
    } catch (submitError) {
      setError(formatApiError(submitError, 'Unable to submit the daily report.'));
    } finally {
      setIsSaving(false);
    }
  }

  async function downloadPdf(report: DailyReportRecord) {
    setError(null);
    try {
      const blob = await downloadReportPdf(report.id);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${report.report_number ?? report.id}.pdf`;
      link.click();
      window.URL.revokeObjectURL(url);
    } catch {
      setError('Unable to download the report PDF.');
    }
  }

  async function recordUploads(
    entityId: string,
    items: MediaUploadIntent[],
    selectionErrors: string[]
  ) {
    if (!scope || !sameScope(getBrowserSession()?.scope, scope)) return;
    const previousRevision = baseRevision.current;
    const result = await uploadMediaFiles('daily_report', entityId, items, scope, previousRevision);
    if (!sameScope(getBrowserSession()?.scope, scope)) return;
    if (
      previousRevision !== undefined &&
      result.reportRevision !== undefined &&
      result.reportRevision > previousRevision
    ) {
      baseRevision.current = result.reportRevision;
      if (draftKey.current) {
        await acknowledgeReportEvidenceRevision(
          scope,
          draftKey.current,
          entityId,
          previousRevision,
          result.reportRevision
        );
      }
    }
    setUploadedFiles((current) => [
      ...current,
      ...result.uploaded.filter((file) => !current.some((existing) => existing.id === file.id))
    ]);
    setFailedUpload((current) => {
      const previous = current?.entityId === entityId ? current.items : [];
      const untouched = previous.filter((item) => !items.some((sent) => sent.key === item.key));
      const next = [...untouched, ...result.failed];
      return next.length ? { entityId, items: next } : null;
    });
    const errors = [...selectionErrors, ...result.errors];
    if (errors.length) setError(errors.join(' '));
    if (result.uploaded.length) {
      setNotice(`${result.uploaded.length} file${result.uploaded.length === 1 ? '' : 's'} saved.`);
    }
  }

  async function uploadFiles(files: FileList | null, kind: 'photo' | 'attachment') {
    if (!scope || !files?.length || uploadInProgress.current) return;
    if (!evidenceClassification) {
      setError('Select an evidence classification before uploading.');
      return;
    }
    uploadInProgress.current = true;
    setUploadPending(true);
    setError(null);
    setNotice(null);
    const selection = Array.from(files);
    try {
      const serverPhotos = uploadedFiles.filter((file) => file.kind === 'photo').length;
      const localDraftId = getDraftKey();
      const queued = await queuedDraftPhotoCount(scope, localDraftId);
      const { items, errors } = await prepareMediaFiles(
        selection,
        kind,
        MAX_REPORT_PHOTOS - serverPhotos - queued,
        evidenceClassification
      );
      if (errors.length) setError(errors.join(' '));
      if (!items.length) return;
      if (!navigator.onLine) {
        if (!validate()) return;
        const payload = buildPayload();
        const entityId = savedReportId ?? localDraftId;
        if (!(await saveLocalDraft(payload))) return;
        let queuedFilesCount = 0;
        for (const entry of items) {
          const saved = await queueFiles(scope, {
            entityType: 'daily_report',
            entityId,
            localDraftId,
            kind: entry.kind,
            classification: entry.classification,
            files: [entry.file]
          });
          if (saved) queuedFilesCount += 1;
        }
        if (!queuedFilesCount || !sameScope(getBrowserSession()?.scope, scope)) return;
        void flushAfterQueueWrite(scope).catch(() => {});
        void registerBackgroundSync();
        setQueuedUploads(await queuedPhotoCount(scope));
        setQueuedDraftPhotos(await queuedDraftPhotoCount(scope, localDraftId));
        setDraftStatus('local');
        setNotice(
          `${queuedFilesCount} file${queuedFilesCount === 1 ? '' : 's'} queued for upload.`
        );
        return;
      }
      const reportId = savedReportId ?? (await saveDraft());
      if (reportId) await recordUploads(reportId, items, errors);
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to process the selected files.'));
    } finally {
      uploadInProgress.current = false;
      setUploadPending(false);
    }
  }

  async function retryMediaUploads() {
    if (!failedUpload || uploadInProgress.current) return;
    uploadInProgress.current = true;
    setUploadPending(true);
    setError(null);
    setNotice(null);
    try {
      await recordUploads(failedUpload.entityId, failedUpload.items, []);
    } finally {
      uploadInProgress.current = false;
      setUploadPending(false);
    }
  }

  if (!canSubmitReports) {
    return (
      <section className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-sm font-medium text-brand-600">Reports</p>
            <h2 className="text-2xl font-semibold text-theme-text-primary">Daily Reports</h2>
            <p className="mt-1 text-sm text-theme-text-muted">
              Review submitted and approved site reports across accessible projects.
            </p>
          </div>
          <PageGuide view="dailyReports" steps={['read',
            reports.some((report) => report.approval_history.length > 0) && 'readHistory']} />
        </div>

        {error ? <Alert tone="error" message={error} /> : null}
        {linkedReportError ? <Alert tone="error" message={linkedReportError} /> : null}

        {reports.length === 0 && !visibleReportResult ? (
          !error && !linkedReportError && <p role="status">Loading daily reports…</p>
        ) : reports.length === 0 ? (
          <EmptyState
            description="Daily reports for projects you can access will appear here."
            title="No daily reports found"
          />
        ) : (
          <div className="grid gap-3">
            {reports.map((report) => (
              <article
                className={`rounded-lg border bg-theme-card p-4 shadow-xs ${
                  report.id === focusedReportId
                    ? 'border-brand-600 ring-2 ring-brand-600/20'
                    : 'border-theme-border'
                }`}
                key={report.id}
                ref={(element) => {
                  reportRefs.current[report.id] = element;
                }}
              >
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-theme-text-primary">
                        {report.report_number ?? 'Draft report'}
                      </h3>
                      <StatusBadge tone={report.status === 'submitted' ? 'info' : 'warning'}>
                        {report.status}
                      </StatusBadge>
                    </div>
                    <p className="mt-1 text-sm text-theme-text-muted">
                      {report.report_date} - {report.work_location}
                    </p>
                  </div>
                  <p className="text-sm font-medium text-theme-text-secondary">
                    {report.progress_percentage}% progress
                  </p>
                </div>

                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  <div>
                    <h4 className="text-sm font-semibold text-theme-text-primary">
                      Work completed
                    </h4>
                    <p className="mt-1 text-sm text-theme-text-secondary">
                      {report.work_completed}
                    </p>
                  </div>
                  <div>
                    <h4 className="text-sm font-semibold text-theme-text-primary">Next-day plan</h4>
                    <p className="mt-1 text-sm text-theme-text-secondary">{report.next_day_plan}</p>
                  </div>
                  <div>
                    <h4 className="text-sm font-semibold text-theme-text-primary">Safety</h4>
                    <p className="mt-1 text-sm text-theme-text-secondary">
                      {report.safety_incidents} incidents. {report.safety_notes || 'No notes.'}
                    </p>
                  </div>
                  <div>
                    <h4 className="text-sm font-semibold text-theme-text-primary">History</h4>
                    <p className="mt-1 text-sm text-theme-text-secondary">
                      {report.approval_history.length} workflow events recorded.
                    </p>
                    {report.approval_history.length > 0 && (
                      <details className="mt-2">
                        <summary className="min-h-11 py-2 text-sm font-medium text-theme-link">Show workflow history</summary>
                        <WorkflowTimeline events={report.approval_history.map((event) => ({
                          id: event.id,
                          stage: event.decision.replace(/_/g, ' '),
                          time: event.decided_at,
                          comment: event.comments
                        }))} />
                      </details>
                    )}
                  </div>
                </div>

                {report.allowed_actions?.includes('export_pdf') ? (
                  <button
                    className="mt-4 rounded-md border border-theme-border px-3 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-main"
                    onClick={() => void downloadPdf(report)}
                    type="button"
                  >
                    Download PDF
                  </button>
                ) : null}
                {scope && isOnline && report.allowed_actions?.includes('export_pdf') && (
                  <ReportPdfCopy key={report.revision} reportId={report.id} revision={report.revision} />
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    );
  }

  const canChooseProject = Boolean(scope && draftHydrated && projects.length);
  const canWorkOnDraft = Boolean(scope && draftHydrated && !draftAccessMessage &&
    (selectedProject || (!isOnline && form.project_id)));
  const canSubmitCurrent = !savedReportId ||
    reports.some((report) => report.id === savedReportId && report.allowed_actions?.includes('submit'));

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
      <section className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-sm font-medium text-brand-600">Reports</p>
            <div className="flex items-center gap-1">
              <h2 className="text-2xl font-semibold text-theme-text-primary">Engineer Daily Report</h2>
              <HelpTooltip topic="reportDraft" reserve authorized={canChooseProject || canWorkOnDraft} />
            </div>
            {selectedProject && <p className="mt-1 text-sm text-theme-text-muted">
              {selectedProject.code} - {selectedProject.name}
            </p>}
          </div>
          <PageGuide view="dailyReports" hint="dailyReports" steps={[
            canWorkOnDraft && (draftStatus === 'conflict' || syncConflicts > 0) && 'conflict',
            canWorkOnDraft && queuedUploads > 0 && 'queued',
            canWorkOnDraft && draftStatus === 'saved' && 'saved',
            canChooseProject && !form.project_id && 'chooseProject',
            canWorkOnDraft && 'start', canWorkOnDraft && 'draft',
            canWorkOnDraft && isOnline && canSubmitCurrent && draftStatus !== 'conflict' && syncConflicts === 0 && 'submit',
            canWorkOnDraft && !isOnline && 'reconnect',
            reports.some((report) => report.id !== savedReportId && report.allowed_actions?.includes('edit')) && 'edit',
            'history'
          ]} />
        </div>

        {notice ? <Alert tone="success" message={notice} /> : null}
        {error ? <Alert tone="error" message={error} /> : null}
        {linkedReportError ? <Alert tone="error" message={linkedReportError} /> : null}
        <DailyReportDraftStatus draftStatus={draftStatus} syncConflicts={syncConflicts}
          savedReportId={savedReportId} isOnline={isOnline} isSaving={isSaving} draftHydrated={draftHydrated}
          queuedUploadIssues={queuedUploadIssues} queuedUploadPending={queuedUploadPending} queuedUploads={queuedUploads}
          draftAccessMessage={draftAccessMessage} reloadServerDraft={handleReloadServerDraft}
          copyDraftText={handleCopyDraftText} saveDraft={handleSaveDraft}
          removeQueuedUpload={handleRemoveQueuedUpload} retryQueuedUploads={handleRetryQueuedUploads}
          checkDraftAccess={handleCheckDraftAccess} />
        {draftHydrated && <form className="space-y-4" onSubmit={submitReport}>
          {!form.project_id && <GuideHint view="dailyReports" eligible={canChooseProject}
            focusTarget={() => projectInput.current?.focus({ preventScroll: true })} />}
          <ReportMetadata form={form} projects={projects} errors={errors} projectInputRef={projectInput}
            onChange={handleMetadataChange} onExtraChange={updateExtraField} />

          <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
            <SectionHeader title="Supervisor Updates" />
            {user?.role === 'quantity_surveyor' && (
              <Link className="text-brand-600 underline" to="/reports/supervisor-update">
                Review assigned site progress
              </Link>
            )}
            {supervisorUpdates.length === 0 ? (
              <p className="text-sm text-theme-text-muted">
                {t('No confirmed supervisor updates found.')}
              </p>
            ) : (
              <div className="grid gap-2">
                {supervisorUpdates.map((update) => (
                  <label
                    className="flex items-start gap-3 rounded-md border border-theme-border p-3 text-sm"
                    key={update.id}
                  >
                    <input
                      checked={form.supervisor_update_ids.includes(update.id)}
                      disabled={Boolean(update.verified_report_id)}
                      className="mt-1"
                      onChange={(event) => {
                        const selected = event.target.checked
                          ? [...form.supervisor_update_ids, update.id]
                          : form.supervisor_update_ids.filter((id) => id !== update.id);
                        setForm({ ...form, supervisor_update_ids: selected });
                      }}
                      type="checkbox"
                    />
                    <span>
                      <span className="block font-medium text-theme-text-primary">
                        {update.update_date} - {update.work_location}
                      </span>
                      <span className="line-clamp-2 text-theme-text-muted">
                        {update.progress_notes}
                      </span>
                      {update.verified_report_id && (
                        <span className="block text-theme-text-muted">
                          Verified evidence retained on this report
                        </span>
                      )}
                    </span>
                  </label>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
            <SectionHeader title="Work Summary" />
            <div className="grid gap-4">
              <Field label="Work completed" error={errors.work_completed}>
                <textarea
                  className="form-field min-h-28"
                  onChange={(event) => setForm({ ...form, work_completed: event.target.value })}
                  value={form.work_completed}
                />
              </Field>
              <Field label="Delays">
                <textarea
                  className="form-field min-h-20"
                  onChange={(event) => setForm({ ...form, delay_notes: event.target.value })}
                  value={form.delay_notes ?? ''}
                />
              </Field>
              <Field label="Next-day plan" error={errors.next_day_plan}>
                <textarea
                  className="form-field min-h-24"
                  onChange={(event) => setForm({ ...form, next_day_plan: event.target.value })}
                  value={form.next_day_plan}
                />
              </Field>
              <div className="grid gap-4 md:grid-cols-2">
                <Field label="Site visitors" error={errors.site_visitors}>
                  <textarea
                    className="form-field min-h-20"
                    onChange={(event) => updateExtraField('site_visitors', event.target.value)}
                    placeholder="Client engineer, consultant, none"
                    value={extraValue(form, 'site_visitors')}
                  />
                </Field>
                <Field label="Subcontractors" error={errors.subcontractors}>
                  <textarea
                    className="form-field min-h-20"
                    onChange={(event) => updateExtraField('subcontractors', event.target.value)}
                    placeholder="MEP subcontractor, plaster crew, none"
                    value={extraValue(form, 'subcontractors')}
                  />
                </Field>
              </div>
            </div>
          </section>

          <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
            <SectionHeader title="Safety And Inspection" />
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="Safety incidents">
                <input
                  className="form-field"
                  min="0"
                  onChange={(event) =>
                    setForm({ ...form, safety_incidents: Number(event.target.value) })
                  }
                  type="number"
                  value={form.safety_incidents}
                />
              </Field>
              <Field label="WIR status">
                <select
                  className="form-field"
                  onChange={(event) => setForm({ ...form, wir_status: event.target.value })}
                  value={form.wir_status}
                >
                  <option value="pending">Pending</option>
                  <option value="passed">Passed</option>
                  <option value="failed">Failed</option>
                  <option value="not_required">Not required</option>
                </select>
              </Field>
              <Field label="Inspection status">
                <select
                  className="form-field"
                  onChange={(event) => setForm({ ...form, inspection_status: event.target.value })}
                  value={form.inspection_status}
                >
                  <option value="pending">Pending</option>
                  <option value="completed">Completed</option>
                  <option value="failed">Failed</option>
                  <option value="not_required">Not required</option>
                </select>
              </Field>
              <Field label="WIR number" error={errors.wir_number}>
                <input
                  className="form-field"
                  onChange={(event) => updateExtraField('wir_number', event.target.value)}
                  placeholder="GAR-WIR-2026-001 or not required"
                  value={extraValue(form, 'wir_number')}
                />
              </Field>
              <Field label="Safety notes">
                <textarea
                  className="form-field min-h-20"
                  onChange={(event) => setForm({ ...form, safety_notes: event.target.value })}
                  value={form.safety_notes ?? ''}
                />
              </Field>
            </div>
          </section>

          <DynamicRows
            addLabel="Add manpower"
            error={errors.manpower_entries}
            render={(entry, index) => (
              <div className="grid gap-3 md:grid-cols-[1fr_120px_140px_auto]">
                <input
                  className="form-field"
                  onChange={(event) =>
                    updateRow('manpower_entries', index, { ...entry, trade: event.target.value })
                  }
                  placeholder="Trade"
                  value={entry.trade}
                />
                <input
                  className="form-field"
                  min="0"
                  onChange={(event) =>
                    updateRow('manpower_entries', index, {
                      ...entry,
                      count: Number(event.target.value)
                    })
                  }
                  type="number"
                  value={entry.count}
                />
                <input
                  className="form-field"
                  min="0"
                  onChange={(event) =>
                    updateRow('manpower_entries', index, {
                      ...entry,
                      overtime_hours: event.target.value
                    })
                  }
                  type="number"
                  value={entry.overtime_hours}
                />
                <RemoveButton onClick={() => removeRow('manpower_entries', index)} />
              </div>
            )}
            rows={form.manpower_entries}
            title="Manpower"
            onAdd={() =>
              setForm({
                ...form,
                manpower_entries: [
                  ...form.manpower_entries,
                  { trade: '', count: 0, overtime_hours: '0' }
                ]
              })
            }
          />

          <DynamicRows
            addLabel="Add equipment"
            render={(entry, index) => (
              <div className="grid gap-3 md:grid-cols-[1fr_100px_120px_1fr_auto]">
                <input
                  className="form-field"
                  onChange={(event) =>
                    updateRow('equipment_entries', index, {
                      ...entry,
                      equipment_name: event.target.value
                    })
                  }
                  placeholder="Equipment"
                  value={entry.equipment_name}
                />
                <input
                  className="form-field"
                  min="0"
                  onChange={(event) =>
                    updateRow('equipment_entries', index, {
                      ...entry,
                      quantity: Number(event.target.value)
                    })
                  }
                  type="number"
                  value={entry.quantity}
                />
                <input
                  className="form-field"
                  min="0"
                  onChange={(event) =>
                    updateRow('equipment_entries', index, {
                      ...entry,
                      hours_used: event.target.value
                    })
                  }
                  type="number"
                  value={entry.hours_used}
                />
                <input
                  className="form-field"
                  onChange={(event) =>
                    updateRow('equipment_entries', index, {
                      ...entry,
                      remarks: event.target.value
                    })
                  }
                  placeholder="Remarks"
                  value={entry.remarks ?? ''}
                />
                <RemoveButton onClick={() => removeRow('equipment_entries', index)} />
              </div>
            )}
            rows={form.equipment_entries}
            title="Equipment"
            onAdd={() =>
              setForm({
                ...form,
                equipment_entries: [
                  ...form.equipment_entries,
                  { equipment_name: '', quantity: 0, hours_used: '0', remarks: '' }
                ]
              })
            }
          />

          <DynamicRows
            addLabel="Add material"
            render={(entry, index) => (
              <div className="grid gap-3 md:grid-cols-[1fr_90px_120px_1fr_auto]">
                <input
                  className="form-field"
                  onChange={(event) =>
                    updateRow('material_consumption', index, {
                      ...entry,
                      material_name: event.target.value
                    })
                  }
                  placeholder="Material"
                  value={entry.material_name}
                />
                <input
                  className="form-field"
                  onChange={(event) =>
                    updateRow('material_consumption', index, {
                      ...entry,
                      unit: event.target.value
                    })
                  }
                  placeholder="Unit"
                  value={entry.unit}
                />
                <input
                  className="form-field"
                  min="0"
                  onChange={(event) =>
                    updateRow('material_consumption', index, {
                      ...entry,
                      quantity: event.target.value
                    })
                  }
                  type="number"
                  value={entry.quantity}
                />
                <input
                  className="form-field"
                  onChange={(event) =>
                    updateRow('material_consumption', index, {
                      ...entry,
                      remarks: event.target.value
                    })
                  }
                  placeholder="Remarks"
                  value={entry.remarks ?? ''}
                />
                <RemoveButton onClick={() => removeRow('material_consumption', index)} />
              </div>
            )}
            rows={form.material_consumption}
            title="Material Consumption"
            onAdd={() =>
              setForm({
                ...form,
                material_consumption: [
                  ...form.material_consumption,
                  { material_name: '', unit: '', quantity: '0', remarks: '' }
                ]
              })
            }
          />

          <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
            <SectionHeader title="Photos And Attachments" />
            <p className="mb-3 text-sm text-theme-text-muted">
              {uploadedFiles.filter((file) => file.kind === 'photo').length} of 5 photos saved
              {queuedDraftPhotos > 0 ? ` · ${queuedDraftPhotos} photos queued for this draft` : ''}.
              JPEG, PNG and HEIC photos or PDF, JPEG and PNG attachments, up to 10 MiB per file.
            </p>
            <EvidenceClassificationField
              disabled={isSaving || uploadPending}
              onChange={setEvidenceClassification}
              value={evidenceClassification}
            />
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="Upload photos">
                <input
                  accept={REPORT_PHOTO_ACCEPT}
                  capture="environment"
                  className="form-field"
                  disabled={isSaving || uploadPending}
                  multiple
                  onChange={(event) => {
                    void uploadFiles(event.target.files, 'photo');
                    event.target.value = '';
                  }}
                  type="file"
                />
              </Field>
              <Field label="Upload attachments">
                <input
                  accept={PDF_IMAGE_ACCEPT}
                  className="form-field"
                  disabled={isSaving || uploadPending}
                  multiple
                  onChange={(event) => {
                    void uploadFiles(event.target.files, 'attachment');
                    event.target.value = '';
                  }}
                  type="file"
                />
              </Field>
              <Field label="Photo file names">
                <textarea
                  className="form-field min-h-20"
                  onChange={(event) => {
                    const names = event.target.value;
                    setPhotoNames(names);
                    setForm((current) => ({ ...current, photo_refs: parseRefs(names, 'photo') }));
                  }}
                  placeholder="zone-a.jpg"
                  value={photoNames}
                />
              </Field>
              <Field label="Attachment file names">
                <textarea
                  className="form-field min-h-20"
                  onChange={(event) => {
                    const names = event.target.value;
                    setAttachmentNames(names);
                    setForm((current) => ({
                      ...current,
                      attachment_refs: parseRefs(names, 'file')
                    }));
                  }}
                  placeholder="inspection.pdf"
                  value={attachmentNames}
                />
              </Field>
            </div>
            {failedUpload ? (
              <button
                className="form-field mt-3"
                disabled={uploadPending || !isOnline}
                onClick={() => void retryMediaUploads()}
                type="button"
              >
                Retry {failedUpload.items.length} failed file(s)
              </button>
            ) : null}
            {uploadedFiles.length > 0 ? (
              <div className="mt-4 grid gap-2 text-sm text-theme-text-secondary">
                {uploadedFiles.map((file) => (
                  <div
                    className="flex items-center justify-between rounded-md border border-theme-border px-3 py-2"
                    key={file.id}
                  >
                    <span>{file.restricted ? 'Restricted evidence receipt' : file.original_name ?? 'Evidence file'}</span>
                    <StatusBadge tone={file.restricted ? 'warning' : 'success'}>{file.processing_status}</StatusBadge>
                  </div>
                ))}
              </div>
            ) : null}
          </section>

          <div data-help-avoid="" className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] z-10 flex flex-wrap gap-3 rounded-lg border border-theme-border bg-theme-card p-3 sm:justify-end lg:static lg:border-0 lg:bg-transparent lg:p-0">
            <button
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-theme-border px-4 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-main disabled:opacity-60"
              disabled={isSaving || uploadPending}
              onClick={() => void saveDraft()}
              type="button"
            >
              <Save className="h-4 w-4" />
              Save draft
            </button>
            <button
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
              disabled={isSaving || uploadPending}
              type="submit"
            >
              <Send className="h-4 w-4" />
              Submit report
            </button>
          </div>
        </form>}
      </section>

      <aside className="space-y-4">
        <div>
          <p className="text-sm font-medium text-brand-600">Official Reports</p>
          <h3 className="text-xl font-semibold text-theme-text-primary">Recent Daily Reports</h3>
        </div>
        {reports.length === 0 && !visibleReportResult ? (
          !error && !linkedReportError && <p role="status">Loading daily reports…</p>
        ) : reports.length === 0 ? (
          <EmptyState
            description={canChooseProject && !form.project_id
              ? 'Choose a project to start a daily report.'
              : 'Draft and submitted reports you can access will appear here.'}
            title="No daily reports found"
            action={canChooseProject && !form.project_id &&
              <Button variant="primary" onClick={() => projectInput.current?.focus()}>Choose project</Button>}
          />
        ) : (
          <div className="space-y-3">
            {reports.map((report) => (
              <article
                className={`rounded-lg border bg-theme-card p-4 shadow-xs ${
                  report.id === focusedReportId
                    ? 'border-brand-600 ring-2 ring-brand-600/20'
                    : 'border-theme-border'
                }`}
                key={report.id}
                ref={(element) => {
                  reportRefs.current[report.id] = element;
                }}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-theme-text-primary">
                      {report.report_number ?? 'Draft report'}
                    </p>
                    <p className="text-xs text-theme-text-muted">{report.report_date}</p>
                  </div>
                  <StatusBadge tone={report.status === 'submitted' ? 'info' : 'warning'}>
                    {report.status}
                  </StatusBadge>
                </div>
                <p className="mt-3 text-sm text-theme-text-secondary">{report.work_location}</p>
                <p className="mt-1 text-xs text-theme-text-muted">
                  {report.progress_percentage}% progress
                </p>
                {report.allowed_actions?.includes('edit') ? (
                  <button
                    className="mt-3 rounded-md border border-theme-border px-3 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-main disabled:opacity-50"
                    disabled={
                      !draftHydrated || isSaving || uploadPending || savedReportId === report.id
                    }
                    onClick={() => void resumeReport(report)}
                    type="button"
                  >
                    {savedReportId === report.id ? 'Editing this report' : 'Resume report'}
                  </button>
                ) : null}
                {report.allowed_actions?.includes('export_pdf') ? (
                  <button
                    className="mt-3 rounded-md border border-theme-border px-3 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-main"
                    onClick={() => void downloadPdf(report)}
                    type="button"
                  >
                    Download PDF
                  </button>
                ) : null}
                {scope && isOnline && report.allowed_actions?.includes('export_pdf') && (
                  <ReportPdfCopy key={report.revision} reportId={report.id} revision={report.revision} />
                )}
              </article>
            ))}
          </div>
        )}
      </aside>
    </div>
  );

  function updateRow<
    K extends keyof Pick<
      DailyReportPayload,
      'manpower_entries' | 'equipment_entries' | 'material_consumption'
    >
  >(key: K, index: number, value: DailyReportPayload[K][number]) {
    const rows = [...form[key]];
    rows[index] = value;
    const nextForm = { ...form, [key]: rows };
    setForm(key === 'manpower_entries' ? withManpowerTotals(nextForm) : nextForm);
  }

  function removeRow<
    K extends keyof Pick<
      DailyReportPayload,
      'manpower_entries' | 'equipment_entries' | 'material_consumption'
    >
  >(key: K, index: number) {
    const rows = form[key].filter((_, rowIndex) => rowIndex !== index);
    const nextForm = { ...form, [key]: rows };
    setForm(key === 'manpower_entries' ? withManpowerTotals(nextForm) : nextForm);
  }
}

function Alert({ message, tone }: { message: string; tone: 'error' | 'success' }) {
  const Icon = tone === 'success' ? Check : AlertTriangle;
  const cls = tone === 'success' ? 'alert-success' : 'alert-error';
  return (
    <div
      className={`flex items-center gap-2 rounded-md px-3 py-2 text-sm ${cls}`}
      role={tone === 'error' ? 'alert' : 'status'}
    >
      <Icon className="h-4 w-4" />
      <span>{message}</span>
    </div>
  );
}

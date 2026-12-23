import { WorkflowTimeline } from '../../components/shared/WorkflowTimeline';
import { AlertTriangle, Check, Save, Send } from 'lucide-react';
import { FormEvent, lazy, Suspense, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { getMe } from '../../api/auth';
import { getBrowserSession } from '../../api/browserSession';
import { sameScope, type OfflineScope } from '../../api/offlineDb';
import {
  formatApiError,
  formatStoredApiError,
  isAccessDenied,
  normalizeApiError,
  type ApiFieldIssue,
  type StoredApiFailure
} from '../../api/errors';
import { MAX_REPORT_PHOTOS } from '../../api/fileValidation';
import {
  clearReportDraft,
  checkReportDraftAccess,
  purgeDeniedReportProject,
  flushAfterQueueWrite,
  flushPhotoQueue,
  getReportDraft,
  getDraftQueueSummary,
  isReportSyncActive,
  queueFiles,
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
import type { ProjectOption } from '../../api/projects';
import { checkReportMaterials } from '../../api/reports';
import { checkableMaterialLines, materialWarningsByRow } from './materialCheck';
import {
  getDailyReport,
  downloadReportPdf,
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
  type ProjectPickerPageState
} from '../../components/shared/ProjectOptionPicker';
import type { EvidenceClassification } from '../../components/evidence/EvidenceClassificationField';
import { useAuth } from '../../context/useAuth';
import { createEmptyPayload, emptyPayload, extraValue, formHasDraftContent, parseRefs, reportForm,
  mapReportValidationIssues, withManpowerTotals, isLateReportDate, lateReasonError,
  type ReportExtraField } from './dailyReportForm';
import { LateReportBadge, LateReportReason } from './LateReportNote';
import { Field, ReportMetadata, ReportResourceRows, SectionHeader, type OnResourceRowsChange } from './DailyReportFormSections';
import { DailyReportDraftStatus, type RecoveryReason, type DraftStatus } from './DailyReportDraftStatus';
import { DailyReportEvidencePanel } from './DailyReportEvidencePanel';
import { REPORT_HISTORY_PAGE_SIZE, useDailyReportHistory } from './useDailyReportHistory';
import { Pagination } from '../../components/shared/Pagination';
import { reportStatusLabel } from '../approvals/approvalLabels';
import { guideContent, helpTopics } from '../../guidance/registry';

const ReportPdfCopyBody = lazy(() => import('./PdfEvidenceActions')
  .then(({ ReportPdfCopyBody }) => ({ default: ReportPdfCopyBody })));

const storageFullMessage =
  'Browser storage is full. Your changes are still in this form. Free space and retry before closing this page.';

const t = (str: string) => str;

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
  const [params, setParams] = useSearchParams();
  const requestedDraftId = params.get('draft') ?? undefined;
  const [freshId, setFreshId] = useState<string>();
  const startNewReport = useCallback(() => {
    const id = `local-${crypto.randomUUID()}`;
    setFreshId(id);
    setParams({ draft: id }, { replace: true });
  }, [setParams]);

  // Remount on a draft switch so uploads, revisions and form state stay separate.
  return <DailyReportEditor key={requestedDraftId} requestedDraftId={requestedDraftId}
    freshId={freshId === requestedDraftId ? freshId : undefined} startNewReport={startNewReport} />;
}

function DailyReportEditor({ requestedDraftId, freshId, startNewReport }: {
  requestedDraftId?: string;
  freshId?: string;
  startNewReport: () => void;
}) {
  const { user } = useAuth();
  const currentUserId = user?.id;
  const browserScope = getBrowserSession()?.scope;
  const scope = browserScope?.ownerUserId === currentUserId ? browserScope : undefined;
  const [searchParams] = useSearchParams();
  const focusedReportId = searchParams.get('reportId');
  const [selectedProject, setSelectedProject] = useState<ProjectOption | null>(null);
  const [projectOptionsState, setProjectOptionsState] = useState<ProjectPickerPageState>('loading');
  const [projectOptionsTotal, setProjectOptionsTotal] = useState(0);
  const [supervisorUpdates, setSupervisorUpdates] = useState<SupervisorUpdateRecord[]>([]);
  const [form, setForm] = useState(createEmptyPayload);
  const currentForm = useRef(form);
  currentForm.current = form;
  const projectInput = useRef<HTMLSelectElement>(null);
  const reportFormElement = useRef<HTMLFormElement>(null);
  const focusInvalid = useRef(false);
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
  const [notice, setNotice] = useState<string | null>(freshId
    ? 'New report. To resume another device draft, open Action needed on the Dashboard.'
    : null);
  const [error, setError] = useState<string | null>(null);
  const applyServerValidation = useCallback((
    currentPayload: DailyReportPayload,
    issues: ApiFieldIssue[],
    submittedPayload?: DailyReportPayload,
    failure?: StoredApiFailure
  ) => {
    const mapped = mapReportValidationIssues(currentPayload, issues, submittedPayload);
    focusInvalid.current = Object.keys(mapped.fieldErrors).length > 0;
    setErrors(mapped.fieldErrors);
    setError(mapped.unmappedCount || issues.length === 0
      ? formatStoredApiError(
          failure ?? {},
          'The report was not saved. Review the form fields, correct the issue, and save again.'
        )
      : null);
  }, []);
  const changeResourceRows = useCallback<OnResourceRowsChange>((key, rows) => {
    const prefix = `${key}.`;
    setErrors((current) => Object.fromEntries(
      Object.entries(current).filter(([field]) => !field.startsWith(prefix) &&
        !(key === 'manpower_entries' && field === 'manpower_entries'))
    ));
    setForm((current) => {
      const next = { ...current, [key]: rows };
      const editingManpower = key === 'manpower_entries' && rows.length <= current.manpower_entries.length;
      return editingManpower ? withManpowerTotals(next) : next;
    });
  }, []);
  useEffect(() => {
    if (focusInvalid.current) {
      focusInvalid.current = false;
      reportFormElement.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
    }
  }, [errors]);
  const {
    reports, linkedReportError, visibleReportResult, loadReports, removeProjectReports,
    reportOffset, reportTotal, setReportOffset
  } = useDailyReportHistory(scope, form.project_id, focusedReportId, setError);
  const reportPager = reportTotal > REPORT_HISTORY_PAGE_SIZE ? (
    <Pagination label="Daily report pages" offset={reportOffset} limit={REPORT_HISTORY_PAGE_SIZE}
      total={reportTotal} pending={visibleReportResult?.offset !== reportOffset}
      onOffsetChange={setReportOffset} />
  ) : null;
  const [savedReportId, setSavedReportId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [draftStatus, setDraftStatus] = useState<DraftStatus>('idle');
  const [queuedUploads, setQueuedUploads] = useState(0);
  const [queuedUploadIssues, setQueuedUploadIssues] = useState<QueuedUploadIssue[]>([]);
  const [queuedUploadPending, setQueuedUploadPending] = useState(false);
  const [draftHydrated, setDraftHydrated] = useState(false);
  const [recoveryReason, setRecoveryReason] = useState<RecoveryReason | null>(null);
  const incompleteDraft = useRef<string | null>(null);
  const recoverRequested = useRef(false);
  const [draftAccessAttempt, setDraftAccessAttempt] = useState(0);
  const [isOnline, setIsOnline] = useState(() => navigator.onLine);
  const [materialWarnings, setMaterialWarnings] = useState<Record<number, string>>({});
  const reportRefs = useRef<Record<string, HTMLElement | null>>({});
  const persistedDraftSnapshot = useRef(JSON.stringify(form));
  const serverSavedSnapshot = useRef(JSON.stringify(form));
  const draftKey = useRef<string | null>(null);
  const baseRevision = useRef<number | undefined>(undefined);

  // Advisory check: flags material lines that approval could not take from stock,
  // so the supervisor can fix them now instead of the report bouncing back later.
  const materialRows = form.material_consumption;
  const materialProjectId = form.project_id;
  useEffect(() => {
    const { lines, rowIndexes } = checkableMaterialLines(materialRows);
    if (!materialProjectId || lines.length === 0 || !isOnline) {
      setMaterialWarnings((current) => (Object.keys(current).length ? {} : current));
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      checkReportMaterials({ project_id: materialProjectId, lines: lines.slice(0, 100) }, controller.signal)
        .then((problems) => setMaterialWarnings(materialWarningsByRow(problems, rowIndexes)))
        .catch(() => {
          // The check only gives advice; approval still runs the full check.
          if (!controller.signal.aborted) setMaterialWarnings({});
        });
    }, 700);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [materialProjectId, materialRows, isOnline]);

  const getDraftKey = useCallback(() => {
    draftKey.current ??= `local-${crypto.randomUUID()}`;
    return draftKey.current;
  }, []);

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

  const handleProjectSelectionState = useCallback((option: ProjectOption | null) => {
    setSelectedProject((current) =>
      current?.id === option?.id && current?.code === option?.code && current?.name === option?.name
        ? current
        : option
    );
  }, []);
  const handleProjectPageState = useCallback((state: ProjectPickerPageState, total: number) => {
    setProjectOptionsState(state);
    setProjectOptionsTotal(total);
  }, []);

  useEffect(() => {
    if (!scope) return;
    let mounted = true;
    const controller = new AbortController();
    const active = () => mounted && sameScope(getBrowserSession()?.scope, scope);

    function blockDraft(reason: RecoveryReason) {
      // Fixed codes only. A local refusal may have no HTTP request to correlate.
      console.warn('Daily report recovery:', reason);
      setRecoveryReason(reason);
    }

    async function restoreDraft() {
      if (!scope) return;
      let deniedProject: string | undefined;
      try {
        const draft = await getReportDraft(scope, draftKey.current ?? incompleteDraft.current ?? requestedDraftId);
        if (!active()) return;
        // Only bootstrap the editor once. Reconnecting after submission must
        // never reuse the completed report's create key.
        if (!draft && freshId && draftAccessAttempt === 0) draftKey.current = freshId;
        if (draft?.payload && formHasDraftContent(draft.payload)) {
          const restoredPayload: DailyReportPayload = {
            ...draft.payload,
            material_consumption: Array.isArray(draft.payload.material_consumption)
              ? draft.payload.material_consumption.map((entry) => ({
                  ...entry,
                  unit: typeof entry?.unit === 'string' ? entry.unit : ''
                }))
              : []
          };
          const deviceOnly = !draft.serverReport && !draft.pendingCreate &&
            draft.baseServerRevision == null && draft.lastSyncedLocalRevision === 0;
          const unassigned = deviceOnly && draft.payload.project_id === '' &&
            draft.payload.supervisor_update_ids.length === 0;
          const currentSession = draft.authoredGeneration === scope.generation;
          if (unassigned && !currentSession) {
            if (!recoverRequested.current || incompleteDraft.current !== draft.localDraftId) {
              incompleteDraft.current = draft.localDraftId;
              blockDraft('PROJECT_MISSING');
              return;
            }
            // A new session must verify its owner before opening older device-only text.
            const actor = await getMe(scope);
            if (!active()) return;
            if (actor.id !== scope.ownerUserId || !actor.permissions?.includes('reports:submit')) {
              blockDraft('ACCESS_DENIED');
              return;
            }
          } else if (!unassigned && !(deviceOnly && currentSession && !navigator.onLine)) {
            let reportRead = false;
            const authorized = await checkReportDraftAccess(
              scope, draft, controller.signal, (id) => { deniedProject = id; }, () => { reportRead = true; }
            );
            if (!active()) return;
            if (!authorized) {
              blockDraft(reportRead ? 'REPORT_LOCKED' : 'REVIEW_REQUIRED');
              return;
            }
          }
          if (draftKey.current !== draft.localDraftId) {
            const summary = await getDraftQueueSummary(scope, draft.localDraftId);
            if (!active()) return;
            setQueuedUploads(summary.count);
            setQueuedDraftPhotos(summary.photos);
            setQueuedUploadIssues(summary.issues);
            draftKey.current = draft.localDraftId;
            setSavedReportId(draft.serverReport?.id ?? null);
            baseRevision.current = draft.baseServerRevision;
            setForm(restoredPayload);
            setPhotoNames(restoredPayload.photo_refs.map(({ name }) => name).join('\n'));
            setAttachmentNames(restoredPayload.attachment_refs.map(({ name }) => name).join('\n'));
            persistedDraftSnapshot.current = JSON.stringify(restoredPayload);
            setDraftStatus(draft.syncState);
            if (draft.validationIssues !== undefined) {
              applyServerValidation(restoredPayload, draft.validationIssues, draft.validationPayload, {
                code: draft.validationCode,
                status: draft.validationStatus,
                requestId: draft.validationRequestId
              });
            }
          }
        }
        setRecoveryReason(null);
        setDraftHydrated(true);
      } catch (failure) {
        if (!active()) return;
        blockDraft(deniedProject || isAccessDenied(failure) ? 'ACCESS_DENIED' : 'CHECK_FAILED');
        if (deniedProject) {
          draftKey.current = null;
          setSavedReportId(null);
          setForm(emptyPayload);
          setPhotoNames('');
          setAttachmentNames('');
          setUploadedFiles([]);
          setFailedUpload(null);
          removeProjectReports(deniedProject);
          setSelectedProject((current) => current?.id === deniedProject ? null : current);
          setQueuedDraftPhotos(0);
          setQueuedUploadIssues([]);
          setQueuedUploads(0);
          await purgeDeniedReportProject(scope, deniedProject).catch(() => {});
        }
      }
    }

    function recheck() {
      setDraftHydrated(false);
      setRecoveryReason(null);
      setDraftAccessAttempt((attempt) => attempt + 1);
    }

    void restoreDraft();
    window.addEventListener('online', recheck);
    return () => {
      mounted = false;
      controller.abort();
      window.removeEventListener('online', recheck);
    };
  }, [scope, requestedDraftId, freshId, draftAccessAttempt, removeProjectReports, applyServerValidation]);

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
      const id = draftKey.current;
      if (!id) return;
      void getDraftQueueSummary(scope, id)
        .then(({ count, photos, issues }) => {
          if (!mounted || draftKey.current !== id || !sameScope(getBrowserSession()?.scope, scope)) return;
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
          if (
            draft.validationIssues !== undefined &&
            JSON.stringify(draft.payload) === JSON.stringify(currentForm.current)
          ) {
            applyServerValidation(currentForm.current, draft.validationIssues, draft.validationPayload, {
              code: draft.validationCode,
              status: draft.validationStatus,
              requestId: draft.validationRequestId
            });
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
      // The event's conflict count covers every draft. Read only this draft's state.
      const { scope: source } = (event as CustomEvent<{ scope: OfflineScope }>).detail;
      if (!sameScope(source, scope)) return;
      refreshQueuedCount();
      refreshDraftState();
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
  }, [scope, applyServerValidation]);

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
    const lateError = lateReasonError(form);
    if (lateError) nextErrors.late_reason = lateError;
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
    (form.material_consumption ?? []).forEach((entry, index) => {
      if (typeof entry?.material_name === 'string' && entry.material_name.trim() &&
          (typeof entry.unit !== 'string' || !entry.unit.trim())) {
        nextErrors[`material_consumption.${index}.unit`] = 'Enter a unit for this material';
      }
    });
    focusInvalid.current = Object.keys(nextErrors).length > 0;
    setErrors(nextErrors);
    return !focusInvalid.current;
  }

  function buildPayload(): DailyReportPayload {
    return {
      ...form,
      manpower_entries: form.manpower_entries.filter((entry) => entry.trade.trim()),
      equipment_entries: form.equipment_entries.filter((entry) => entry.equipment_name.trim()),
      material_consumption: (form.material_consumption ?? []).filter(
        (entry) => typeof entry?.material_name === 'string' && entry.material_name.trim()
      )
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
    (field: 'project_id' | 'report_date' | 'work_location' | 'progress_percentage' | 'late_reason', value: string) => {
      setForm((current) => ({ ...current, [field]: value }));
      if (field === 'project_id') setSelectedProject(null);
      clearFieldError(field);
    },
    [clearFieldError]
  );

  useEffect(() => {
    if (draftHydrated && (freshId || recoverRequested.current) && !form.project_id) {
      projectInput.current?.focus();
    }
  }, [draftHydrated, freshId, form.project_id]);

  const handleCheckDraftAccess = useCallback(() => {
    recoverRequested.current = incompleteDraft.current !== null;
    setRecoveryReason(null);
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
        form,
        localDraftId,
        savedReportId
          ? { id: savedReportId, engineerId: scope.ownerUserId, revision: baseRevision.current }
          : undefined,
        false,
        true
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
      if (result.validationIssues !== undefined) {
        applyServerValidation(currentForm.current, result.validationIssues, result.validationPayload, {
          code: result.validationCode,
          status: result.validationStatus,
          requestId: result.validationRequestId
        });
        return null;
      }
      if (result.syncState !== 'saved' || !result.serverReport) {
        setError(formatStoredApiError({
          code: result.validationCode,
          status: result.validationStatus,
          requestId: result.validationRequestId
        }, 'The server did not confirm this draft save. Review the report and any message above before retrying.'));
        return null;
      }
      const reportId = result.serverReport.id;
      setSavedReportId(reportId);
      baseRevision.current = result.baseServerRevision;
      serverSavedSnapshot.current = JSON.stringify(payload);
      persistedDraftSnapshot.current = JSON.stringify(form);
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
      const id = draftKey.current;
      if (!id) return;
      const summary = await getDraftQueueSummary(scope, id);
      if (!sameScope(getBrowserSession()?.scope, scope) || draftKey.current !== id) return;
      setQueuedUploads(summary.count);
      setQueuedDraftPhotos(summary.photos);
      setQueuedUploadIssues(summary.issues);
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
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to download the report PDF.'));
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
      const { photos: queued } = await getDraftQueueSummary(scope, localDraftId);
      const { items, errors } = await prepareMediaFiles(
        selection,
        kind,
        MAX_REPORT_PHOTOS - serverPhotos - queued,
        evidenceClassification
      );
      if (errors.length) setError(errors.join(' '));
      if (!items.length) return;
      if (navigator.onLine && savedReportId) {
        await recordUploads(savedReportId, items, errors);
        return;
      }
      const queuedSelection = await queueFiles(scope, {
        entityType: 'daily_report',
        entityId: localDraftId,
        localDraftId,
        items: items.map((item) => ({
          id: item.key,
          file: item.file,
          kind: item.kind,
          classification: item.classification
        }))
      });
      if (!queuedSelection) {
        setError('The selected files could not be saved on this device. Keep this page open and try again.');
        return;
      }
      if (!(await saveLocalDraft(form))) {
        setError('The selected files are queued. Save the report draft locally before uploading them.');
        return;
      }
      const summary = await getDraftQueueSummary(scope, localDraftId);
      if (!sameScope(getBrowserSession()?.scope, scope) || draftKey.current !== localDraftId) return;
      setQueuedUploads(summary.count);
      setQueuedDraftPhotos(summary.photos);
      if (!navigator.onLine) {
        if (!sameScope(getBrowserSession()?.scope, scope)) return;
        void flushAfterQueueWrite(scope).catch(() => {});
        void registerBackgroundSync();
        setDraftStatus('local');
        setNotice(
          `${items.length} file${items.length === 1 ? '' : 's'} queued for upload.`
        );
        if (errors.length) setError(errors.join(' '));
        return;
      }
      const reportId = await saveDraft();
      if (reportId && errors.length) setError(errors.join(' '));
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
            <h1 className="text-2xl font-semibold text-theme-text-primary">Daily Reports</h1>
            <p className="mt-1 text-sm text-theme-text-muted">
              Review submitted and approved site reports across accessible projects.
            </p>
          </div>
          <PageGuide guide={guideContent.dailyReports} steps={['read',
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
                      <StatusBadge tone={reportStatusLabel(report.status).tone}>
                        {reportStatusLabel(report.status).label}
                      </StatusBadge>
                      <LateReportBadge lateReason={report.late_reason} />
                    </div>
                    <p className="mt-1 text-sm text-theme-text-muted">
                      {report.report_date} - {report.work_location}
                    </p>
                    <LateReportReason lateReason={report.late_reason} />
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
        {reportPager}
      </section>
    );
  }

  const canChooseProject = Boolean(
    scope && draftHydrated && projectOptionsState === 'ready' && projectOptionsTotal > 0
  );
  const canWorkOnDraft = Boolean(scope && draftHydrated && !recoveryReason &&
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
              <h1 className="text-2xl font-semibold text-theme-text-primary">Engineer Daily Report</h1>
              <HelpTooltip topic={helpTopics.reportDraft} reserve authorized={canChooseProject || canWorkOnDraft} />
            </div>
            {draftHydrated && selectedProject && <p className="mt-1 text-sm text-theme-text-muted">
              {selectedProject.code} - {selectedProject.name}
            </p>}
          </div>
          <PageGuide guide={guideContent.dailyReports} hint="dailyReports" steps={[
            canWorkOnDraft && draftStatus === 'conflict' && 'conflict',
            canWorkOnDraft && queuedUploads > 0 && 'queued',
            canWorkOnDraft && draftStatus === 'saved' && 'saved',
            canChooseProject && !form.project_id && 'chooseProject',
            canWorkOnDraft && 'start', canWorkOnDraft && 'draft',
            canWorkOnDraft && isOnline && canSubmitCurrent && draftStatus !== 'conflict' && 'submit',
            canWorkOnDraft && !isOnline && 'reconnect',
            reports.some((report) => report.id !== savedReportId && report.allowed_actions?.includes('edit')) && 'edit',
            'history'
          ]} />
        </div>

        {draftHydrated && notice ? <Alert tone="success" message={notice} /> : null}
        {draftHydrated && error ? <Alert tone="error" message={error} /> : null}
        {linkedReportError ? <Alert tone="error" message={linkedReportError} /> : null}
        <DailyReportDraftStatus draftStatus={draftStatus}
          savedReportId={savedReportId} isOnline={isOnline} isSaving={isSaving} draftHydrated={draftHydrated}
          queuedUploadIssues={queuedUploadIssues} queuedUploadPending={queuedUploadPending} queuedUploads={queuedUploads}
          recoveryReason={recoveryReason} startNewReport={startNewReport} reloadServerDraft={handleReloadServerDraft}
          copyDraftText={handleCopyDraftText} saveDraft={handleSaveDraft}
          removeQueuedUpload={handleRemoveQueuedUpload} retryQueuedUploads={handleRetryQueuedUploads}
          checkDraftAccess={handleCheckDraftAccess} />
        {draftHydrated && <form ref={reportFormElement} className="space-y-4" onSubmit={submitReport}>
          {!form.project_id && <GuideHint view="dailyReports" eligible={canChooseProject}
            focusTarget={() => projectInput.current?.focus({ preventScroll: true })} />}
          <ReportMetadata form={form} errors={errors} projectInputRef={projectInput}
            late={isLateReportDate(form.report_date)}
            onChange={handleMetadataChange} onExtraChange={updateExtraField}
            onProjectSelectionState={handleProjectSelectionState} onProjectPageState={handleProjectPageState} />

          <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
            <SectionHeader title="Supervisor Updates" />
            {user?.role === 'quantity_surveyor' && (
              <Link className="inline-flex min-h-11 items-center text-theme-link underline md:min-h-10" to="/reports/supervisor-update">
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
                  onChange={(event) => {
                    clearFieldError('work_completed');
                    setForm({ ...form, work_completed: event.target.value });
                  }}
                  value={form.work_completed}
                />
              </Field>
              <Field label="Delays" error={errors.delay_notes}>
                <textarea
                  className="form-field min-h-20"
                  onChange={(event) => {
                    clearFieldError('delay_notes');
                    setForm({ ...form, delay_notes: event.target.value });
                  }}
                  value={form.delay_notes ?? ''}
                />
              </Field>
              <Field label="Next-day plan" error={errors.next_day_plan}>
                <textarea
                  className="form-field min-h-24"
                  onChange={(event) => {
                    clearFieldError('next_day_plan');
                    setForm({ ...form, next_day_plan: event.target.value });
                  }}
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
              <Field label="Safety incidents" error={errors.safety_incidents}>
                <input
                  className="form-field"
                  min="0"
                  onChange={(event) => {
                    clearFieldError('safety_incidents');
                    setForm({ ...form, safety_incidents: Number(event.target.value) });
                  }}
                  type="number"
                  value={form.safety_incidents}
                />
              </Field>
              <Field label="WIR status" error={errors.wir_status}>
                <select
                  className="form-field"
                  onChange={(event) => {
                    clearFieldError('wir_status');
                    setForm({ ...form, wir_status: event.target.value });
                  }}
                  value={form.wir_status}
                >
                  <option value="pending">Pending</option>
                  <option value="passed">Passed</option>
                  <option value="failed">Failed</option>
                  <option value="not_required">Not required</option>
                </select>
              </Field>
              <Field label="Inspection status" error={errors.inspection_status}>
                <select
                  className="form-field"
                  onChange={(event) => {
                    clearFieldError('inspection_status');
                    setForm({ ...form, inspection_status: event.target.value });
                  }}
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
              <Field label="Safety notes" error={errors.safety_notes}>
                <textarea
                  className="form-field min-h-20"
                  onChange={(event) => {
                    clearFieldError('safety_notes');
                    setForm({ ...form, safety_notes: event.target.value });
                  }}
                  value={form.safety_notes ?? ''}
                />
              </Field>
            </div>
          </section>

          <ReportResourceRows
            manpower={form.manpower_entries}
            equipment={form.equipment_entries}
            materials={form.material_consumption}
            projectId={form.project_id}
            materialWarnings={materialWarnings}
            manpowerError={errors.manpower_entries}
            fieldErrors={errors}
            onRowsChange={changeResourceRows}
          />

          <DailyReportEvidencePanel
            uploadedFiles={uploadedFiles}
            queuedDraftPhotos={queuedDraftPhotos}
            evidenceClassification={evidenceClassification}
            photoNames={photoNames}
            attachmentNames={attachmentNames}
            busy={isSaving || uploadPending}
            failedUploadCount={failedUpload?.items.length ?? 0}
            retryDisabled={uploadPending || !isOnline}
            onClassification={setEvidenceClassification}
            onUpload={(files, kind) => void uploadFiles(files, kind)}
            onPhotoNames={(names) => {
              setPhotoNames(names);
              setForm((current) => ({ ...current, photo_refs: parseRefs(names, 'photo') }));
            }}
            onAttachmentNames={(names) => {
              setAttachmentNames(names);
              setForm((current) => ({ ...current, attachment_refs: parseRefs(names, 'file') }));
            }}
            onRetry={() => void retryMediaUploads()}
          />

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
                    <p className="text-xs text-theme-text-muted">
                      {report.report_date}
                      {report.late_reason && ' · Late'}
                    </p>
                  </div>
                  <StatusBadge tone={reportStatusLabel(report.status).tone}>
                    {reportStatusLabel(report.status).label}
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
        {reportPager}
      </aside>
    </div>
  );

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

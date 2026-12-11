import { PhotoPreview } from '../../components/evidence/PhotoPreview';
import { Button } from '../../components/shared/Button';
import { Dialog } from '../../components/shared/Dialog';
import { AlertTriangle, Check, ClipboardList, Image, Paperclip, Save, Send } from 'lucide-react';
import { useCallback, useEffect, useId, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { useSearchParams } from 'react-router-dom';

import { getBrowserSession } from '../../api/browserSession';
import { sameScope, type OfflineScope } from '../../api/offlineDb';
import {
  clearSupervisorDraft,
  clearSupervisorRecoveryDraft,
  getPendingSupervisorEvidence,
  getSupervisorRecoveryDraft,
  getSupervisorDraft,
  savePendingSupervisorEvidence,
  saveSupervisorRecoveryDraft,
  saveSupervisorDraft,
  type PendingSupervisorEvidence
} from '../../api/offlineQueue';
import { formatApiError, isAccessDenied, normalizeApiError } from '../../api/errors';
import { MAX_REPORT_PHOTOS, PDF_IMAGE_ACCEPT, REPORT_PHOTO_ACCEPT } from '../../api/fileValidation';
import {
  deletePhoto,
  usePhotoDownload,
  listPhotos,
  prepareMediaFiles,
  uploadMediaFiles,
  type MediaUploadIntent,
  type PhotoRecord
} from '../../api/photos';
import { listReportProjectOptions, type ProjectOption } from '../../api/projects';
import { ProjectSearchField } from './ProjectSearchField';
import {
  mergeProjectOptions,
  projectSearchThreshold,
  useProjectOptionSearch,
  visibleProjectOptions
} from './projectOptionSearch';
import {
  correctVerifiedSupervisorUpdate,
  createSupervisorUpdate,
  listSupervisorUpdates,
  submitSupervisorUpdate,
  updateSupervisorUpdate,
  type SupervisorUpdateRecord
} from '../../api/supervisorUpdates';
import { businessDate, formatEventTimestamp } from '../../businessDate';
import { EmptyState } from '../../components/shared/EmptyState';
import { FileUpload } from '../../components/shared/FileUpload';
import { StatusBadge } from '../../components/shared/StatusBadge';
import {
  EvidenceClassificationField,
  type EvidenceClassification
} from '../../components/evidence/EvidenceClassificationField';
import { useAuth } from '../../context/useAuth';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { PageGuide } from '../../components/help/PageGuide';
import { EvidenceFiles, SupervisorSubmissionHistory } from './SupervisorEvidence';

type DayType = 'weekday' | 'friday' | 'public_holiday';

type UpdateFormValues = {
  project_id: string;
  update_date: string;
  day_type: DayType;
  work_location: string;
  attendance_count: number;
  overtime_hours: number;
  activity_scope?: string;
  remaining_work?: string;
  completed_area?: string;
  completed_quantity?: string;
  quantity_unit?: string;
  progress_percentage?: string;
  progress_notes: string;
  delay_notes?: string;
  required_notes: string;
  attachment_names?: string;
};

type UpdateFormInput = Omit<UpdateFormValues, 'attendance_count' | 'overtime_hours' | 'day_type'> & {
  day_type: string;
  attendance_count: number | string;
  overtime_hours: number | string;
};

type FormFieldErrors = Partial<Record<keyof UpdateFormValues, { message: string }>>;

function validateUpdateForm(
  input: UpdateFormInput
): { success: true; data: UpdateFormValues } | { success: false; errors: FormFieldErrors } {
  const errors: FormFieldErrors = {};
  if (!input.project_id) errors.project_id = { message: 'Select a project.' };
  if (!input.update_date) errors.update_date = { message: 'Select a date.' };
  if (
    input.day_type !== 'weekday' &&
    input.day_type !== 'friday' &&
    input.day_type !== 'public_holiday'
  ) {
    errors.day_type = { message: 'Select a valid day type.' };
  }
  if (!input.work_location) errors.work_location = { message: 'Enter the work location.' };
  else if (input.work_location.length > 255) {
    errors.work_location = { message: 'Work location must be at most 255 characters.' };
  }

  const attendance = Number(input.attendance_count === '' ? 0 : input.attendance_count);
  if (!Number.isInteger(attendance) || attendance < 0) {
    errors.attendance_count = { message: 'Attendance cannot be negative.' };
  }
  const overtime = Number(input.overtime_hours === '' ? 0 : input.overtime_hours);
  if (!Number.isFinite(overtime) || overtime < 0) {
    errors.overtime_hours = { message: 'Overtime cannot be negative.' };
  }

  if ((input.activity_scope ?? '').length > 2000) {
    errors.activity_scope = { message: 'Activity scope must be at most 2000 characters.' };
  }
  if ((input.remaining_work ?? '').length > 2000) {
    errors.remaining_work = { message: 'Remaining work must be at most 2000 characters.' };
  }
  if ((input.completed_area ?? '').length > 255) {
    errors.completed_area = { message: 'Completed area must be at most 255 characters.' };
  }
  if ((input.quantity_unit ?? '').length > 30) {
    errors.quantity_unit = { message: 'Quantity unit must be at most 30 characters.' };
  }
  if (!input.progress_notes) errors.progress_notes = { message: 'Enter progress notes.' };
  if (!input.required_notes) errors.required_notes = { message: 'Enter required notes.' };

  if (Object.keys(errors).length > 0) {
    return { success: false, errors };
  }
  return {
    success: true,
    data: {
      ...input,
      day_type: input.day_type as DayType,
      attendance_count: attendance,
      overtime_hours: overtime
    }
  };
}

function projectAccessEnded(failure: unknown) {
  return ['PROJECT_FORBIDDEN', 'PROJECT_NOT_FOUND', 'SUPERVISOR UPDATE_NOT_FOUND'].includes(
    normalizeApiError(failure, '').code ?? ''
  );
}

function createDefaultValues(): UpdateFormValues {
  return {
    project_id: '',
    update_date: businessDate(),
    day_type: 'weekday',
    work_location: '',
    attendance_count: 0,
    overtime_hours: 0,
    activity_scope: '',
    remaining_work: '',
    completed_area: '',
    completed_quantity: '',
    quantity_unit: '',
    progress_percentage: '',
    progress_notes: '',
    delay_notes: '',
    required_notes: '',
    attachment_names: ''
  };
}

function parseAttachmentNames(value?: string) {
  return (value ?? '')
    .split('\n')
    .map((name) => name.trim())
    .filter(Boolean)
    .map((name) => ({ name, kind: name.match(/\.(jpg|jpeg|png|webp)$/i) ? 'photo' : 'file' }));
}

function buildPayload(values: UpdateFormValues, draft: SupervisorUpdateRecord | null) {
  return {
    project_id: values.project_id,
    update_date: values.update_date,
    day_type: values.day_type,
    work_location: values.work_location,
    attendance_count: values.attendance_count,
    overtime_hours: values.overtime_hours.toString(),
    activity_scope: values.activity_scope || null,
    remaining_work: values.remaining_work || null,
    completed_area: values.completed_area || null,
    completed_quantity: values.completed_quantity || null,
    quantity_unit: values.quantity_unit || null,
    progress_percentage: values.progress_percentage || null,
    expected_revision: draft?.revision,
    progress_notes: values.progress_notes,
    delay_notes: values.delay_notes || null,
    required_notes: values.required_notes,
    attachment_refs: draft
      ? draft.attachment_refs.flatMap(({ name, kind }) =>
          typeof name === 'string'
            ? [{ name, kind: typeof kind === 'string' ? kind : 'photo' }]
            : []
        )
      : parseAttachmentNames(values.attachment_names)
  };
}

function supervisorUpdateValues(update: SupervisorUpdateRecord): UpdateFormInput | undefined {
  if (update.day_type !== 'weekday' && update.day_type !== 'friday' && update.day_type !== 'public_holiday') {
    return undefined;
  }
  return {
    project_id: update.project_id,
    update_date: update.update_date,
    day_type: update.day_type,
    work_location: update.work_location,
    attendance_count: update.attendance_count,
    overtime_hours: Number(update.overtime_hours),
    activity_scope: update.activity_scope ?? '',
    remaining_work: update.remaining_work ?? '',
    completed_area: update.completed_area ?? '',
    completed_quantity: update.completed_quantity == null ? '' : String(update.completed_quantity),
    quantity_unit: update.quantity_unit ?? '',
    progress_percentage: update.progress_percentage == null ? '' : String(update.progress_percentage),
    progress_notes: update.progress_notes,
    delay_notes: update.delay_notes ?? '',
    required_notes: update.required_notes,
    attachment_names: ''
  };
}

function supervisorDraftKey(projectId: string, updateDate: string) {
  return JSON.stringify([projectId, updateDate]);
}

function persistDraft(
  values: UpdateFormValues,
  draft: SupervisorUpdateRecord | null,
  scope: OfflineScope
) {
  const payload = buildPayload(values, draft);
  return draft
    ? updateSupervisorUpdate(draft.id, payload, scope)
    : createSupervisorUpdate(payload, scope);
}

export function SupervisorUpdatePage() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const focusedUpdateId = params.get('updateId') ?? undefined;
  const browserScope = getBrowserSession()?.scope;
  const scope = browserScope?.ownerUserId === user?.id ? browserScope : undefined;
  const [projects, setProjects] = useState<ProjectOption[]>([]);
  const [projectTotal, setProjectTotal] = useState(0);
  const mergeFoundProjects = useCallback((found: ProjectOption[]) => {
    setProjects((current) => mergeProjectOptions(current, found));
  }, []);
  const projectSearch = useProjectOptionSearch(mergeFoundProjects);
  const [updates, setUpdates] = useState<SupervisorUpdateRecord[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedDraft, setSavedDraft] = useState<SupervisorUpdateRecord | null>(null);
  const [draftRecovery, setDraftRecovery] = useState<{
    projectId: string;
    updateDate: string;
    record: SupervisorUpdateRecord | null;
  } | null>(null);
  const [localRecoverySnapshot, setLocalRecoverySnapshot] = useState<UpdateFormInput | null>(null);
  const [pendingEvidence, setPendingEvidence] = useState<PendingSupervisorEvidence | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [correctionTarget, setCorrectionTarget] = useState<SupervisorUpdateRecord | null>(null);
  const [correctionReason, setCorrectionReason] = useState('');
  const [correctionError, setCorrectionError] = useState('');

  const [lastAutosavedAt, setLastAutosavedAt] = useState<string | null>(null);
  const [uploadedFiles, setUploadedFiles] = useState<PhotoRecord[]>([]);
  const [evidenceClassification, setEvidenceClassification] = useState<EvidenceClassification | ''>('');
  const [openingFile, setOpeningFile] = useState(false);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const download = usePhotoDownload();
  const [failedUpload, setFailedUpload] = useState<{
    entityId: string;
    items: MediaUploadIntent[];
  } | null>(null);
  const mediaWrite = useRef(false);
  const updatesRequest = useRef<AbortController>(null);
  const pendingEvidenceRef = useRef<PendingSupervisorEvidence | null>(null);
  const createConflictRef = useRef<string | null>(null);

  const [draftHydrated, setDraftHydrated] = useState(false);
  const [formValues, setFormValues] = useState<UpdateFormInput>(createDefaultValues);
  const [errors, setErrors] = useState<FormFieldErrors>({});
  const updateDateErrorId = useId();
  const updateDateInput = useRef<HTMLInputElement>(null);
  const rejectedDateRef = useRef<{ date: string; fieldMessage: string; summary: string } | null>(null);
  const valuesRef = useRef<UpdateFormInput>(formValues);
  const initialSnapshotRef = useRef(JSON.stringify(formValues));
  const lastSavedLocalRef = useRef(JSON.stringify(formValues));
  const formEditedRef = useRef(false);
  const isDirty = JSON.stringify(formValues) !== initialSnapshotRef.current;
  const selectedProjectId = formValues.project_id;

  const getValues = useCallback(() => valuesRef.current, []);

  const updatePendingEvidence = useCallback((next: PendingSupervisorEvidence | null) => {
    pendingEvidenceRef.current = next;
    setPendingEvidence(next);
  }, []);

  const resetForm = useCallback((next: UpdateFormInput) => {
    rejectedDateRef.current = null;
    valuesRef.current = next;
    initialSnapshotRef.current = JSON.stringify(next);
    lastSavedLocalRef.current = initialSnapshotRef.current;
    formEditedRef.current = false;
    setFormValues(next);
    setErrors({});
  }, []);

  const setField = useCallback(<K extends keyof UpdateFormInput>(field: K, value: UpdateFormInput[K]) => {
    formEditedRef.current = true;
    if (field === 'update_date' && rejectedDateRef.current?.date !== String(value)) {
      rejectedDateRef.current = null;
    }
    const next = { ...valuesRef.current, [field]: value };
    if (
      (field === 'project_id' || field === 'update_date') &&
      createConflictRef.current &&
      supervisorDraftKey(next.project_id, next.update_date) !== createConflictRef.current
    ) {
      createConflictRef.current = null;
      setDraftRecovery(null);
    }
    valuesRef.current = next;
    setFormValues(next);
    setErrors((prev) => {
      if (!prev[field]) return prev;
      const copy = { ...prev };
      delete copy[field];
      return copy;
    });
  }, []);

  const fieldProps = <K extends keyof UpdateFormInput>(field: K) => ({
    name: field,
    value: String(formValues[field] ?? ''),
    onChange: (event: { target: { value: string } }) => setField(field, event.target.value as UpdateFormInput[K])
  });

  const handleValidatedSubmit = useCallback(
    (runner: (values: UpdateFormValues) => unknown) =>
      () => {
        const result = validateUpdateForm(valuesRef.current);
        if (!result.success) {
          setErrors(result.errors);
          return;
        }
        setErrors({});
        void runner(result.data);
      },
    []
  );

  const clearInaccessibleDraft = useCallback((projectId: string) => {
    updatesRequest.current?.abort();
    if (projectId) setUpdates((current) => current.filter((record) => record.project_id !== projectId));
    setSavedDraft(null);
    setUploadedFiles([]);
    setFailedUpload(null);
    setDraftRecovery(null);
    setLocalRecoverySnapshot(null);
    updatePendingEvidence(null);
    createConflictRef.current = null;
    setCorrectionTarget(null);
    setLastAutosavedAt(null);
    setNotice(null);
    resetForm(createDefaultValues());
    if (scope) void clearSupervisorDraft(scope).catch(() => {
      setError('Project access ended. Connect and sign in before opening any saved draft.');
    });
  }, [resetForm, scope, updatePendingEvidence]);

  const loadUpdates = useCallback(
    async (projectId?: string) => {
      updatesRequest.current?.abort();
      const controller = new AbortController();
      updatesRequest.current = controller;
      const response = await listSupervisorUpdates({
        project_id: projectId || undefined,
        update_id: focusedUpdateId
      }, controller.signal);
      if (!controller.signal.aborted) setUpdates(response.items);
    },
    [focusedUpdateId]
  );

  const lookupExistingUpdate = useCallback(async (projectId: string, updateDate: string) => {
    const lookupScope = scope;
    const response = await listSupervisorUpdates({
      project_id: projectId,
      reporting_date: updateDate,
      limit: 200
    });
    if (!lookupScope || !sameScope(getBrowserSession()?.scope, lookupScope) || !user?.id) {
      return { hasExisting: false, record: null };
    }
    const owned = response.items.filter((record) =>
      record.project_id === projectId && record.update_date === updateDate &&
      record.supervisor_id === user.id
    );
    const editableDrafts = owned.filter((record) =>
      record.status === 'draft' && record.allowed_actions?.includes('edit')
    );
    return {
      hasExisting: owned.length > 0,
      record: owned.length === 1 && editableDrafts.length === 1 ? editableDrafts[0] : null
    };
  }, [scope, user?.id]);

  const showSaveFailure = useCallback(async (
    failure: unknown,
    values: UpdateFormValues,
    fallback: string
  ) => {
    if (projectAccessEnded(failure)) {
      clearInaccessibleDraft(values.project_id);
      setError('This project is unavailable to your account.');
      return;
    }

    const normalized = normalizeApiError(failure, fallback);
    const summary = formatApiError(failure, fallback);
    if (normalized.code === 'SUPERVISOR_UPDATE_EXISTS' && !savedDraft) {
      const conflictKey = supervisorDraftKey(values.project_id, values.update_date);
      createConflictRef.current = conflictKey;
      setDraftRecovery({ projectId: values.project_id, updateDate: values.update_date, record: null });
      if (scope && sameScope(getBrowserSession()?.scope, scope)) {
        try {
          const stored = await saveSupervisorDraft(scope, values);
          if (!stored) {
            setError(`${summary} Your entries remain on this page, but local recovery could not be confirmed.`);
            return;
          }
        } catch {
          setError(`${summary} Your entries remain on this page, but local recovery could not be confirmed.`);
          return;
        }
      }
      try {
        const match = await lookupExistingUpdate(values.project_id, values.update_date);
        if (match.hasExisting) {
          setDraftRecovery({
            projectId: values.project_id,
            updateDate: values.update_date,
            record: match.record
          });
        }
      } catch {
        // The duplicate is already known. Keep the entry and show safe guidance if lookup is offline.
      }
      setError(summary);
      return;
    }
    if (normalized.code === 'PREVIOUS_DATE_UPDATE_UNSUPPORTED') {
      const fieldMessage = normalized.fieldIssues.find((issue) => issue.field === 'update_date')?.message ??
        'The reporting date is outside the permitted period. Review the server date guidance before saving.';
      rejectedDateRef.current = { date: values.update_date, fieldMessage, summary };
      setErrors((current) => ({ ...current, update_date: { message: fieldMessage } }));
      window.requestAnimationFrame(() => updateDateInput.current?.focus());
      if (scope && sameScope(getBrowserSession()?.scope, scope)) {
        try {
          const stored = await saveSupervisorDraft(scope, values);
          if (!stored) {
            setError(`${summary} Keep this page open; the local draft could not be confirmed on this device.`);
            return;
          }
        } catch {
          setError(`${summary} Keep this page open; the local draft could not be confirmed on this device.`);
          return;
        }
      }
    }
    setError(summary);
  }, [clearInaccessibleDraft, lookupExistingUpdate, savedDraft, scope]);

  useEffect(() => {
    let active = true;
    listReportProjectOptions({ limit: 100 })
      .then((projectResponse) => {
        if (!active) return;
        setProjects(projectResponse.items);
        setProjectTotal(projectResponse.total);
      })
      .catch(() => {
        if (active) {
          setError('Unable to load active projects.');
        }
      })
      .finally(() => {
        if (active) {
          setIsLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!scope) return;
    let active = true;
    void Promise.all([
      getSupervisorDraft<UpdateFormInput>(scope),
      getSupervisorRecoveryDraft<UpdateFormInput>(scope),
      getPendingSupervisorEvidence(scope)
    ])
      .then(async ([stored, recovery, evidence]) => {
        if (!active || !sameScope(getBrowserSession()?.scope, scope)) return;
        setLocalRecoverySnapshot(recovery ?? null);
        updatePendingEvidence(evidence ?? null);
        const recoveryProjectId = stored?.project_id ?? evidence?.projectId ?? recovery?.project_id;
        const recoveryDate = stored?.update_date ?? evidence?.updateDate ?? recovery?.update_date;
        if (recoveryProjectId) {
          try {
            await listSupervisorUpdates({ project_id: recoveryProjectId, limit: 1 });
          } catch (failure) {
            if (!active || !sameScope(getBrowserSession()?.scope, scope)) return;
            if (projectAccessEnded(failure)) clearInaccessibleDraft(recoveryProjectId);
            setError(isAccessDenied(failure) ? 'This project is unavailable to your account.'
              : 'Connect to the portal to verify project access before restoring this draft.');
            return;
          }
        }
        if (!active || !sameScope(getBrowserSession()?.scope, scope)) return;
        if (stored) resetForm({ ...createDefaultValues(), ...stored });
        if (recoveryProjectId && recoveryDate) {
          try {
            const match = await lookupExistingUpdate(recoveryProjectId, recoveryDate);
            if (active && sameScope(getBrowserSession()?.scope, scope) && match.hasExisting) {
              createConflictRef.current = supervisorDraftKey(recoveryProjectId, recoveryDate);
              setDraftRecovery({
                projectId: recoveryProjectId,
                updateDate: recoveryDate,
                record: match.record
              });
            }
          } catch {
            // Local work remains available; the duplicate can be checked when the user reconnects.
          }
        }
        setDraftHydrated(true);
      })
      .catch(() => {
        if (active) setError('Unable to open the local site update draft.');
      });
    return () => {
      active = false;
    };
  }, [clearInaccessibleDraft, lookupExistingUpdate, resetForm, scope, updatePendingEvidence]);

  useEffect(() => {
    if (!scope || !draftHydrated || !formEditedRef.current) return;
    const serialized = JSON.stringify(formValues);
    if (serialized === lastSavedLocalRef.current) return;
    const timer = window.setTimeout(() => {
      void saveSupervisorDraft(scope, formValues).then((saved) => {
        if (!saved && sameScope(getBrowserSession()?.scope, scope)) {
          setError('Unable to save the local site update draft.');
          return;
        }
        if (saved && sameScope(getBrowserSession()?.scope, scope)) lastSavedLocalRef.current = serialized;
      }).catch(() => {
        if (sameScope(getBrowserSession()?.scope, scope)) setError('Unable to save the local site update draft.');
      });
    }, 800);
    return () => {
      window.clearTimeout(timer);
    };
  }, [draftHydrated, formValues, scope]);

  useEffect(() => {
    if (!scope || !draftHydrated) return;
    const interval = window.setInterval(() => {
      if (!sameScope(getBrowserSession()?.scope, scope)) return;
      const parsed = validateUpdateForm(getValues());
      if (!parsed.success || isSaving || (savedDraft && !isDirty)) return;
      if (rejectedDateRef.current?.date === parsed.data.update_date) return;
      if (createConflictRef.current === supervisorDraftKey(parsed.data.project_id, parsed.data.update_date)) return;
      setIsSaving(true);
      void persistDraft(parsed.data, savedDraft, scope)
        .then((update) => {
          if (!sameScope(getBrowserSession()?.scope, scope)) return;
          setSavedDraft(update);
          setLastAutosavedAt(new Date().toLocaleTimeString());
        })
        .catch((failure) => {
          if (projectAccessEnded(failure)) {
            clearInaccessibleDraft(parsed.data.project_id);
            setError('This project is unavailable to your account.');
            return;
          }
          if (['PREVIOUS_DATE_UPDATE_UNSUPPORTED', 'SUPERVISOR_UPDATE_EXISTS']
            .includes(normalizeApiError(failure, '').code ?? '')) {
            return showSaveFailure(failure, parsed.data, 'Unable to save the site update.');
          }
          return saveSupervisorDraft(scope, getValues()).then((saved) => {
            if (!saved && sameScope(getBrowserSession()?.scope, scope)) {
              setError('Unable to save the local site update draft.');
            }
          }).catch(() => {
            if (sameScope(getBrowserSession()?.scope, scope)) setError('Unable to save the local site update draft.');
          });
        })
        .finally(() => setIsSaving(false));
    }, 30000);
    return () => window.clearInterval(interval);
  }, [
    clearInaccessibleDraft,
    draftHydrated,
    getValues,
    isDirty,
    isSaving,
    savedDraft,
    scope,
    showSaveFailure
  ]);

  useEffect(() => {
    let active = true;
    void loadUpdates(selectedProjectId).catch((failure) => {
      if (!active) return;
      if (selectedProjectId && projectAccessEnded(failure)) clearInaccessibleDraft(selectedProjectId);
      setError(formatApiError(failure, 'Unable to load site updates.'));
    });
    return () => {
      active = false;
      updatesRequest.current?.abort();
    };
  }, [clearInaccessibleDraft, loadUpdates, selectedProjectId]);

  async function resumeDraft(update: SupervisorUpdateRecord) {
    if (
      update.supervisor_id !== user?.id ||
      !update.allowed_actions?.includes('edit')
    ) {
      setError('This site update is no longer available to edit. Refresh the list before continuing.');
      return;
    }
    const nextValues = supervisorUpdateValues(update);
    if (!nextValues) {
      setError('This draft has an unsupported day type.');
      return;
    }
    const currentValues = getValues();
    const currentContent = [
      currentValues.work_location,
      currentValues.activity_scope,
      currentValues.remaining_work,
      currentValues.completed_area,
      currentValues.completed_quantity,
      currentValues.quantity_unit,
      currentValues.progress_percentage,
      currentValues.progress_notes,
      currentValues.delay_notes,
      currentValues.required_notes,
      currentValues.attachment_names
    ].some((value) => String(value ?? '').trim().length > 0);
    const preserveLocal = (formEditedRef.current || currentContent || pendingEvidenceRef.current) &&
      JSON.stringify(currentValues) !== JSON.stringify(nextValues);
    if (preserveLocal && scope) {
      const stored = await saveSupervisorRecoveryDraft(scope, currentValues);
      if (!stored) {
        setError('The existing draft was not opened because local entries could not be saved for recovery. Keep this page open and try again.');
        return;
      }
      setLocalRecoverySnapshot(currentValues);
    }
    setError(null);
    setIsSaving(true);
    createConflictRef.current = null;
    setDraftRecovery(null);
    setSavedDraft(update);
    setLastAutosavedAt(null);
    setUploadedFiles([]);
    setFailedUpload(null);
    resetForm(nextValues);
    setNotice(preserveLocal
      ? 'Saved draft opened. Your previous local entries remain available with Restore local entries.'
      : 'Draft reopened.');
    try {
      const files = await listPhotos({ entityType: 'supervisor_update', entityId: update.id });
      setUploadedFiles(files.items);
    } catch (loadError) {
      if (projectAccessEnded(loadError)) clearInaccessibleDraft(update.project_id);
      setError(formatApiError(loadError, 'Unable to load existing attachments.'));
    } finally {
      setIsSaving(false);
    }
  }

  async function recordUploads(
    entityId: string,
    items: MediaUploadIntent[],
    selectionErrors: string[]
  ) {
    if (!scope || !sameScope(getBrowserSession()?.scope, scope)) return;
    const result = await uploadMediaFiles('supervisor_update', entityId, items, scope);
    if (!sameScope(getBrowserSession()?.scope, scope)) return;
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
    const pending = pendingEvidenceRef.current;
    if (pending) {
      const sentKeys = new Set(items.map((item) => item.key));
      const remaining = [
        ...pending.items.filter((item) => !sentKeys.has(item.key)),
        ...result.failed
      ];
      const nextPending = remaining.length ? { ...pending, items: remaining } : null;
      updatePendingEvidence(nextPending);
      const persisted = await savePendingSupervisorEvidence(scope, nextPending ?? undefined);
      if (!persisted) {
        setError('The upload response was received, but the local evidence receipt could not be updated. Refresh the attachment list before retrying.');
      }
    }
    const errors = [...selectionErrors, ...result.errors];
    if (errors.length) setError(errors.join(' '));
    if (result.uploaded.length) {
      setNotice(`${result.uploaded.length} file${result.uploaded.length === 1 ? '' : 's'} saved.`);
    }
  }

  async function applyCurrentEntriesToExistingDraft(record: SupervisorUpdateRecord) {
    const values = getValues();
    const parsed = validateUpdateForm(values);
    if (!parsed.success) {
      setErrors(parsed.errors);
      const firstInvalid = Object.keys(parsed.errors)[0] as keyof UpdateFormValues | undefined;
      if (firstInvalid === 'update_date') window.requestAnimationFrame(() => updateDateInput.current?.focus());
      else if (firstInvalid) document.querySelector<HTMLElement>(`[name="${firstInvalid}"]`)?.focus();
      return;
    }
    if (
      !scope || !sameScope(getBrowserSession()?.scope, scope) ||
      record.supervisor_id !== user?.id ||
      record.status !== 'draft' || !record.allowed_actions?.includes('edit') ||
      record.project_id !== parsed.data.project_id || record.update_date !== parsed.data.update_date
    ) {
      setError('The existing draft no longer matches this project and date. Refresh the update list before continuing.');
      return;
    }
    setError(null);
    setNotice(null);
    setIsSaving(true);
    const submittedSnapshot = JSON.stringify(values);
    try {
      const locallyStored = await saveSupervisorDraft(scope, values);
      if (!locallyStored) {
        setError('The existing draft was not updated because local recovery could not be confirmed. Keep this page open and try again.');
        return;
      }
      const updated = await updateSupervisorUpdate(
        record.id,
        buildPayload(parsed.data, record),
        scope
      );
      setSavedDraft(updated);
      createConflictRef.current = null;
      setDraftRecovery(null);
      initialSnapshotRef.current = submittedSnapshot;
      const currentValues = valuesRef.current;
      const currentSnapshot = JSON.stringify(currentValues);
      if (currentSnapshot === submittedSnapshot) {
        lastSavedLocalRef.current = submittedSnapshot;
        formEditedRef.current = false;
        setNotice('Your current entries were saved to the existing draft.');
      } else {
        const latestLocalSaved = await saveSupervisorDraft(scope, currentValues);
        if (latestLocalSaved) lastSavedLocalRef.current = currentSnapshot;
        formEditedRef.current = true;
        setNotice(latestLocalSaved
          ? 'The submitted entries were saved. Newer edits remain on this device and have not been applied to the server.'
          : 'The submitted entries were saved. Newer edits remain on this page, but local recovery could not be confirmed.');
      }
      const savedFiles = await listPhotos({ entityType: 'supervisor_update', entityId: updated.id });
      setUploadedFiles(savedFiles.items);
      const pending = pendingEvidenceRef.current;
      if (pending?.projectId === updated.project_id && pending.updateDate === updated.update_date) {
        await recordUploads(updated.id, pending.items, pending.selectionErrors);
      }
      await clearSupervisorRecoveryDraft(scope);
      setLocalRecoverySnapshot(null);
      await loadUpdates(updated.project_id);
    } catch (failure) {
      await showSaveFailure(failure, parsed.data, 'Unable to recover the existing site update.');
    } finally {
      setIsSaving(false);
    }
  }

  async function restoreLocalEntries() {
    if (!scope) return;
    let snapshot = localRecoverySnapshot;
    if (!snapshot) {
      snapshot = await getSupervisorRecoveryDraft<UpdateFormInput>(scope) ?? null;
    }
    if (!snapshot) {
      setError('No saved local entries are available to restore.');
      return;
    }
    const record = savedDraft ?? draftRecovery?.record ?? null;
    const serverValues = record ? supervisorUpdateValues(record) : undefined;
    valuesRef.current = snapshot;
    setFormValues(snapshot);
    setErrors({});
    initialSnapshotRef.current = serverValues ? JSON.stringify(serverValues) : JSON.stringify(snapshot);
    lastSavedLocalRef.current = JSON.stringify(snapshot);
    formEditedRef.current = Boolean(serverValues && JSON.stringify(serverValues) !== JSON.stringify(snapshot));
    if (record) setSavedDraft(record);
    setNotice('Your previous local entries were restored. Save the draft to apply them to the server.');
    setError(null);
  }

  async function refreshDuplicateUpdate() {
    if (!draftRecovery) return;
    setIsSaving(true);
    try {
      const match = await lookupExistingUpdate(draftRecovery.projectId, draftRecovery.updateDate);
      setDraftRecovery(match.hasExisting ? {
        projectId: draftRecovery.projectId,
        updateDate: draftRecovery.updateDate,
        record: match.record
      } : null);
      await loadUpdates(draftRecovery.projectId);
      if (!match.hasExisting) {
        setError('The update list no longer shows a matching record. Refresh the page and contact Operations if the conflict continues.');
      } else {
        setError(null);
      }
    } catch {
      setError('Unable to refresh the existing update. Check your connection and try again.');
    } finally {
      setIsSaving(false);
    }
  }

  async function uploadRetainedEvidence() {
    const pending = pendingEvidenceRef.current;
    const record = savedDraft;
    if (
      !scope || !pending || !record || record.status !== 'draft' ||
      record.supervisor_id !== user?.id || !record.allowed_actions?.includes('edit') ||
      pending.projectId !== record.project_id || pending.updateDate !== record.update_date
    ) {
      setError('Open the matching editable draft before uploading its retained evidence.');
      return;
    }
    await updateMedia(async () => {
      await recordUploads(record.id, pending.items, pending.selectionErrors);
    });
  }

  async function discardPendingEvidence() {
    const pending = pendingEvidenceRef.current;
    if (!scope || !pending || !window.confirm(
      `Discard ${pending.items.length} selected file${pending.items.length === 1 ? '' : 's'} kept on this device? This cannot be undone.`
    )) return;
    try {
      const cleared = await savePendingSupervisorEvidence(scope, undefined);
      if (!cleared) {
        setError('The selected files could not be removed from local recovery. Keep them and try again.');
        return;
      }
      updatePendingEvidence(null);
      setError(null);
      setNotice('Selected evidence discarded from this device.');
    } catch {
      setError('The selected files could not be removed from local recovery. Keep them and try again.');
    }
  }

  async function updateMedia(action: () => Promise<void>) {
    if (mediaWrite.current) return;
    mediaWrite.current = true;
    setIsSaving(true);
    setError(null);
    setNotice(null);
    try {
      await action();
    } catch (failure) {
      if (projectAccessEnded(failure)) clearInaccessibleDraft(savedDraft?.project_id ?? selectedProjectId);
      else if (isAccessDenied(failure)) {
        setUploadedFiles([]);
        setFailedUpload(null);
      }
      setError(formatApiError(failure, 'Unable to update site evidence.'));
    } finally {
      mediaWrite.current = false;
      setIsSaving(false);
    }
  }

  async function uploadFiles(files: FileList | null, kind: 'photo' | 'attachment') {
    if (!scope || !files?.length) return;
    if (!evidenceClassification) {
      setError('Select an evidence classification before uploading.');
      return;
    }
    await updateMedia(async () => {
      const current = getValues();
      const existing = pendingEvidenceRef.current;
      const matchesCurrent = !existing || (
        existing.projectId === current.project_id && existing.updateDate === current.update_date
      );
      if (!matchesCurrent) {
        setError(`Selected evidence is still kept for ${existing?.updateDate ?? 'its original date'}. Open that draft or remove its evidence before selecting files for another project or date.`);
        return;
      }
      const pendingPhotoCount = existing?.items.filter((item) => item.kind === 'photo').length ?? 0;
      const { items, errors } = await prepareMediaFiles(
        files,
        kind,
        MAX_REPORT_PHOTOS - uploadedFiles.filter((file) => file.kind === 'photo').length - pendingPhotoCount,
        evidenceClassification
      );
      if (errors.length) setError(errors.join(' '));
      if (!items.length) return;
      const pending = {
        projectId: current.project_id,
        updateDate: current.update_date,
        items: [...(existing?.items ?? []), ...items],
        selectionErrors: [...(existing?.selectionErrors ?? []), ...errors]
      } satisfies PendingSupervisorEvidence;
      updatePendingEvidence(pending);
      try {
        const persisted = await savePendingSupervisorEvidence(scope, pending);
        if (!persisted) {
          setError('Selected evidence could not be saved for recovery on this device. Keep this page open and retry before leaving.');
          return;
        }
      } catch {
        setError('Selected evidence could not be saved for recovery on this device. Keep this page open and retry before leaving.');
        return;
      }
      const parsed = validateUpdateForm(current);
      const validValues: UpdateFormValues = parsed.success
        ? parsed.data
        : ({
            ...current,
            day_type:
              current.day_type === 'friday' || current.day_type === 'public_holiday'
                ? current.day_type
                : 'weekday',
            attendance_count: Number(current.attendance_count) || 0,
            overtime_hours: Number(current.overtime_hours) || 0
          } satisfies UpdateFormValues);
      let update = savedDraft;
      if (!update) {
        if (createConflictRef.current === supervisorDraftKey(validValues.project_id, validValues.update_date)) {
          setError('This project and date already have an update. Choose a recovery action below; no new update or photo upload was attempted.');
          return;
        }
        if (blockRejectedDate(validValues)) return;
        try {
          update = await persistDraft(validValues, null, scope);
        } catch (failure) {
          if (['PREVIOUS_DATE_UPDATE_UNSUPPORTED', 'SUPERVISOR_UPDATE_EXISTS']
            .includes(normalizeApiError(failure, '').code ?? '')) {
            await showSaveFailure(failure, validValues, 'Unable to save the site update.');
            return;
          }
          throw failure;
        }
      }
      setSavedDraft(update);
      createConflictRef.current = null;
      setDraftRecovery(null);
      await recordUploads(update.id, pending.items, pending.selectionErrors);
    });
  }

  async function removeFile(file: PhotoRecord) {
    if (!file.can_delete || !savedDraft || savedDraft.status !== 'draft') return;
    const label = file.restricted ? 'restricted evidence' : file.original_name ?? 'evidence file';
    if (!window.confirm(`Remove ${label} from this site update (${savedDraft.id})?`))
      return;
    await updateMedia(async () => {
      await deletePhoto(file.id);
      setUploadedFiles((current) => current.filter((item) => item.id !== file.id));
      setNotice(`${label} removed.`);
    });
  }

  async function openFile(file: PhotoRecord, preview: boolean) {
    if (file.restricted) return;
    if (preview) {
      setPhotoPreview(file.id);
      return;
    }
    setOpeningFile(true);
    setError(null);
    try {
      await download(file.id);
    } catch (failure) {
      if (projectAccessEnded(failure)) clearInaccessibleDraft(savedDraft?.project_id ?? selectedProjectId);
      else if (isAccessDenied(failure)) setUploadedFiles((current) => current.filter((item) => item.id !== file.id));
      setError(formatApiError(failure, 'Unable to open this file.'));
    } finally {
      setOpeningFile(false);
    }
  }

  async function saveDraft(values: UpdateFormValues) {
    if (!scope) return null;
    if (blockRejectedDate(values)) return null;
    if (!savedDraft && createConflictRef.current === supervisorDraftKey(values.project_id, values.update_date)) {
      setError('This project and date already have an update. Choose a recovery action below; another create request was not sent.');
      return null;
    }
    setError(null);
    setNotice(null);
    setIsSaving(true);
    try {
      const update =
        savedDraft?.status === 'draft' && !isDirty ? savedDraft : await persistDraft(values, savedDraft, scope);
      setSavedDraft(update);
      createConflictRef.current = null;
      setDraftRecovery(null);
      if (localRecoverySnapshot && savedDraft && isDirty) {
        await clearSupervisorRecoveryDraft(scope);
        setLocalRecoverySnapshot(null);
      }
      setNotice('Draft saved.');
      await loadUpdates(values.project_id);
      return update.id;
    } catch (saveError) {
      await showSaveFailure(saveError, values, 'Unable to save the site update.');
      return null;
    } finally {
      setIsSaving(false);
    }
  }

  async function submitUpdate(values: UpdateFormValues) {
    if (!scope) return;
    if (blockRejectedDate(values)) return;
    if (!savedDraft && createConflictRef.current === supervisorDraftKey(values.project_id, values.update_date)) {
      setError('This project and date already have an update. Choose a recovery action below; another create request was not sent.');
      return;
    }
    setError(null);
    setNotice(null);
    setIsSaving(true);
    try {
      const draft =
        savedDraft?.status === 'draft' && !isDirty ? savedDraft : await persistDraft(values, savedDraft, scope);
      setSavedDraft(draft);
      await submitSupervisorUpdate(draft.id, draft.revision ?? 1, scope);
      setSavedDraft(null);
      setUploadedFiles([]);
      setFailedUpload(null);
      setDraftRecovery(null);
      setLocalRecoverySnapshot(null);
      updatePendingEvidence(null);
      createConflictRef.current = null;
      setLastAutosavedAt(null);
      resetForm(createDefaultValues());
      await clearSupervisorDraft(scope);
      setNotice('Site update submitted.');
      await loadUpdates(values.project_id);
    } catch (submitError) {
      await showSaveFailure(submitError, values, 'Unable to submit the site update.');
    } finally {
      setIsSaving(false);
    }
  }

  function blockRejectedDate(values: UpdateFormValues) {
    const rejected = rejectedDateRef.current;
    if (!rejected || rejected.date !== values.update_date) return false;
    setErrors((current) => ({
      ...current,
      update_date: { message: rejected.fieldMessage }
    }));
    setError(rejected.summary);
    updateDateInput.current?.focus();
    return true;
  }

  const eligibleProject = Boolean(scope && draftHydrated &&
    projects.some((project) => project.id === selectedProjectId));
  const currentUpdates = isLoading ? [] : updates.filter((update) => update.project_id === selectedProjectId);
  const recoverableUpdate = draftRecovery?.record ?? null;
  const recoveryMatchesForm = Boolean(recoverableUpdate &&
    recoverableUpdate.project_id === formValues.project_id &&
    recoverableUpdate.update_date === formValues.update_date);
  const pendingMatchesSavedDraft = Boolean(pendingEvidence && savedDraft &&
    savedDraft.status === 'draft' && savedDraft.allowed_actions?.includes('edit') &&
    savedDraft.supervisor_id === user?.id &&
    pendingEvidence.projectId === savedDraft.project_id &&
    pendingEvidence.updateDate === savedDraft.update_date);

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px]">
      {photoPreview && uploadedFiles.some((file) => file.id === photoPreview && !file.restricted) && (
        <PhotoPreview key={photoPreview} id={photoPreview} onClose={() => setPhotoPreview(null)} />
      )}
      <section className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-sm font-medium text-brand-600">Reports</p>
            <div className="flex items-center gap-1">
              <h2 className="text-2xl font-semibold text-theme-text-primary">Supervisor Site Update</h2>
              <HelpTooltip topic="supervisorDraft" reserve authorized={Boolean(scope && draftHydrated)} />
            </div>
          </div>
          <PageGuide view="supervisorUpdate" steps={[
            !selectedProjectId && draftHydrated && projects.length > 0 && 'choose',
            eligibleProject && 'draft', eligibleProject && !isSaving &&
              (!savedDraft || savedDraft.allowed_actions?.includes('submit')) && 'submit',
            currentUpdates.some((update) => update.allowed_actions?.includes('edit')) && 'edit',
            currentUpdates.some((update) => update.allowed_actions?.includes('correct')) && 'correct',
            'history'
          ]} />
        </div>

        {notice ? (
          <div className="alert-success flex items-center gap-2 rounded-md px-3 py-2 text-sm">
            <Check className="h-4 w-4" />
            <span>{notice}</span>
          </div>
        ) : null}
        {error ? (
          <div className="alert-error flex items-center gap-2 rounded-md px-3 py-2 text-sm" role="alert">
            <AlertTriangle className="h-4 w-4" />
            <span>{error}</span>
          </div>
        ) : null}
        {lastAutosavedAt ? (
          <div className="alert-info rounded-md px-3 py-2 text-sm">
            Draft autosaved at {lastAutosavedAt}.
          </div>
        ) : null}

        {draftRecovery && (
          <section className="alert-info space-y-3 rounded-lg border px-4 py-3" aria-live="polite">
            <div>
              <h3 className="font-semibold">An update already exists for {draftRecovery.updateDate}</h3>
              <p className="mt-1 text-sm">
                No second update was created. Your current entries are kept. Choose whether to load the saved version or explicitly save your current entries into the existing draft.
              </p>
            </div>
            {recoverableUpdate ? (
              <div className="flex flex-wrap gap-2">
                <button
                  className="form-field min-h-11"
                  disabled={isSaving}
                  onClick={() => void resumeDraft(recoverableUpdate)}
                  type="button"
                >
                  Load saved draft
                </button>
                <button
                  className="inline-flex min-h-11 items-center justify-center rounded-md bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                  disabled={isSaving || !recoveryMatchesForm}
                  onClick={() => void applyCurrentEntriesToExistingDraft(recoverableUpdate)}
                  type="button"
                >
                  {pendingEvidence?.items.length && recoveryMatchesForm
                    ? `Save current entries and upload ${pendingEvidence.items.length} file${pendingEvidence.items.length === 1 ? '' : 's'}`
                    : 'Save current entries to this draft'}
                </button>
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-sm">
                  An editable draft could not be confirmed. Refresh the list when connected; if the existing update is already submitted, use its current status instead of creating another.
                </p>
                <button
                  className="form-field min-h-11"
                  disabled={isSaving}
                  onClick={() => void refreshDuplicateUpdate()}
                  type="button"
                >
                  Refresh existing update
                </button>
              </div>
            )}
            {localRecoverySnapshot && (
              <button
                className="min-h-11 text-sm font-semibold text-brand-700 underline"
                disabled={isSaving}
                onClick={() => void restoreLocalEntries()}
                type="button"
              >
                Restore previous local entries
              </button>
            )}
          </section>
        )}

        {localRecoverySnapshot && !draftRecovery && (
          <section className="alert-info flex flex-wrap items-center justify-between gap-3 rounded-lg border px-4 py-3" role="status">
            <p className="text-sm">Previous local site update entries are saved on this device and have not been merged into the open draft.</p>
            <button
              className="form-field min-h-11"
              disabled={isSaving}
              onClick={() => void restoreLocalEntries()}
              type="button"
            >
              Restore previous local entries
            </button>
          </section>
        )}

        {pendingEvidence && (
          <section className="alert-info space-y-2 rounded-lg border px-4 py-3" role="status" aria-live="polite">
            <h3 className="font-semibold">Selected evidence is retained on this device</h3>
            <p className="text-sm">
              These files have not been uploaded. They are linked to {pendingEvidence.updateDate}; no upload will start until the matching draft is saved or reopened.
            </p>
            <ul className="list-disc pl-5 text-sm">
              {pendingEvidence.items.map((item) => <li key={item.key}>{item.file.name}</li>)}
            </ul>
            {pendingMatchesSavedDraft && (
              isDirty ? (
                <button
                  className="inline-flex min-h-11 items-center justify-center rounded-md bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                  disabled={isSaving || !savedDraft}
                  onClick={() => savedDraft && void applyCurrentEntriesToExistingDraft(savedDraft)}
                  type="button"
                >
                  Save current entries and upload {pendingEvidence.items.length} retained file{pendingEvidence.items.length === 1 ? '' : 's'}
                </button>
              ) : (
                <button
                  className="inline-flex min-h-11 items-center justify-center rounded-md bg-brand-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                  disabled={isSaving}
                  onClick={() => void uploadRetainedEvidence()}
                  type="button"
                >
                  Upload retained evidence to this draft
                </button>
              )
            )}
            <button
              className="min-h-11 text-sm font-semibold text-theme-text-secondary underline"
              disabled={isSaving}
              onClick={() => void discardPendingEvidence()}
              type="button"
            >
              Discard retained files
            </button>
          </section>
        )}

        <form
          className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs"
          onSubmit={(event) => {
            event.preventDefault();
            handleValidatedSubmit(submitUpdate)();
          }}
        >
          <div className="grid gap-4 md:grid-cols-2">
            {(projects.length >= projectSearchThreshold || projectTotal > projects.length) && (
              <ProjectSearchField
                {...projectSearch}
                shownCount={visibleProjectOptions(projects, projectSearch.search, '').length}
              />
            )}

            <Field label="Project" error={errors.project_id?.message}>
              <select className="form-field" disabled={isLoading} {...fieldProps('project_id')}>
                <option value="">Select project</option>
                {visibleProjectOptions(projects, projectSearch.search, selectedProjectId).map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.code} - {project.name}
                  </option>
                ))}
              </select>
            </Field>

            <Field label="Update date" error={errors.update_date?.message} errorId={updateDateErrorId}>
              <input
                ref={updateDateInput}
                className="form-field"
                type="date"
                aria-invalid={Boolean(errors.update_date)}
                aria-describedby={errors.update_date ? updateDateErrorId : undefined}
                {...fieldProps('update_date')}
              />
            </Field>

            <Field label="Day type" error={errors.day_type?.message}>
              <select className="form-field" {...fieldProps('day_type')}>
                <option value="weekday">Weekday</option>
                <option value="friday">Friday</option>
                <option value="public_holiday">Public holiday</option>
              </select>
            </Field>

            <Field label="Work location" error={errors.work_location?.message}>
              <input
                className="form-field"
                placeholder="Tower A, level 3"
                {...fieldProps('work_location')}
              />
            </Field>

            <Field label="Attendance" error={errors.attendance_count?.message}>
              <input
                className="form-field"
                min="0"
                type="number"
                {...fieldProps('attendance_count')}
              />
            </Field>

            <Field label="Overtime hours" error={errors.overtime_hours?.message}>
              <input
                className="form-field"
                min="0"
                step="0.25"
                type="number"
                {...fieldProps('overtime_hours')}
              />
            </Field>
          </div>

          <div className="mt-4 grid gap-4">
            <Field label="Activity and work scope" error={errors.activity_scope?.message}>
              <textarea className="form-field" maxLength={2000} {...fieldProps('activity_scope')} />
            </Field>
            <Field label="Progress notes" error={errors.progress_notes?.message}>
              <textarea className="form-field min-h-28" {...fieldProps('progress_notes')} />
            </Field>

            <Field label="Remaining work" error={errors.remaining_work?.message}>
              <textarea className="form-field" maxLength={2000} {...fieldProps('remaining_work')} />
            </Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Completed area" error={errors.completed_area?.message}>
                <input className="form-field" maxLength={255} {...fieldProps('completed_area')} />
              </Field>
              <Field label="Progress percentage" error={errors.progress_percentage?.message}>
                <input className="form-field" type="number" min="0" max="100" step="0.01"
                  {...fieldProps('progress_percentage')} />
              </Field>
              <Field label="Completed quantity" error={errors.completed_quantity?.message}>
                <input className="form-field" type="number" min="0" step="0.001"
                  {...fieldProps('completed_quantity')} />
              </Field>
              <Field label="Quantity unit" error={errors.quantity_unit?.message}>
                <input className="form-field" maxLength={30} {...fieldProps('quantity_unit')} />
              </Field>
            </div>
            <Field label="Delay notes" error={errors.delay_notes?.message}>
              <textarea className="form-field min-h-24" {...fieldProps('delay_notes')} />
            </Field>

            <Field label="Required notes" error={errors.required_notes?.message}>
              <textarea className="form-field min-h-24" {...fieldProps('required_notes')} />
            </Field>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="md:col-span-2">
                <EvidenceClassificationField
                  disabled={isSaving}
                  onChange={setEvidenceClassification}
                  value={evidenceClassification}
                />
              </div>
              <div>
                <div className="mb-2 flex items-center gap-2 text-sm font-medium text-theme-text-secondary">
                  <Image className="h-4 w-4" />
                  <span>Upload photos</span>
                </div>
                <FileUpload
                  accept={REPORT_PHOTO_ACCEPT}
                  capture="environment"
                  disabled={isSaving}
                  hint={`${uploadedFiles.filter((file) => file.kind === 'photo').length} of 5 photos saved. JPEG, PNG or HEIC, up to 10 MiB each.`}
                  label="Drop photos here or tap to use camera"
                  multiple
                  onFiles={(files) => void uploadFiles(files, 'photo')}
                />
              </div>
              <div>
                <div className="mb-2 flex items-center gap-2 text-sm font-medium text-theme-text-secondary">
                  <Paperclip className="h-4 w-4" />
                  <span>Upload attachments</span>
                </div>
                <FileUpload
                  accept={PDF_IMAGE_ACCEPT}
                  disabled={isSaving}
                  hint="PDF, JPEG or PNG, up to 10 MiB per file."
                  label="Drop attachments here or tap to browse"
                  multiple
                  onFiles={(files) => void uploadFiles(files, 'attachment')}
                />
              </div>
            </div>
            {failedUpload ? (
              <button
                className="form-field mt-3"
                disabled={isSaving}
                onClick={() => {
                  void updateMedia(() =>
                    recordUploads(failedUpload.entityId, failedUpload.items, [])
                  );
                }}
                type="button"
              >
                Retry {failedUpload.items.length} failed file(s)
              </button>
            ) : null}
            {uploadedFiles.length > 0 ? (
              <ul className="mt-4 grid gap-2 text-sm text-theme-text-secondary">
                {uploadedFiles.map((file) => (
                  <li
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-theme-border px-3 py-2"
                    key={file.id}
                  >
                    <div>
                      <p>{file.restricted ? 'Restricted evidence receipt' : file.original_name ?? 'Evidence file'}</p>
                      {file.mime_type === 'image/heic' && (
                        <p className="text-theme-text-muted">Original only</p>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge tone={file.restricted ? 'warning' : 'success'}>{file.processing_status}</StatusBadge>
                      {!file.restricted && file.thumbnail_path && (
                        <button
                          className="form-field"
                          disabled={openingFile || isSaving}
                          onClick={() => void openFile(file, true)}
                          type="button"
                        >
                          Preview
                        </button>
                      )}
                      {!file.restricted && <button
                        className="form-field"
                        disabled={openingFile || isSaving}
                        onClick={() => void openFile(file, false)}
                        type="button"
                      >
                        {file.mime_type === 'image/heic' ? 'Download original' : 'Open file'}
                      </button>}
                      {file.can_delete && savedDraft?.status === 'draft' ? (
                        <button
                          className="form-field"
                          disabled={isSaving}
                          onClick={() => void removeFile(file)}
                          type="button"
                        >
                          Remove
                        </button>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>

          <div className="sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] z-10 mt-5 flex flex-wrap gap-3 rounded-lg border border-theme-border bg-theme-card p-3 sm:justify-end lg:static lg:border-0 lg:bg-transparent lg:p-0">
            <button
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-theme-border px-4 py-2 text-sm font-semibold text-theme-text-secondary hover:bg-theme-main disabled:opacity-60"
              disabled={isSaving}
              onClick={handleValidatedSubmit(saveDraft)}
              type="button"
            >
              <Save className="h-4 w-4" />
              Save draft
            </button>
            <button
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
              disabled={isSaving}
              type="submit"
            >
              <Send className="h-4 w-4" />
              Submit update
            </button>
          </div>
        </form>
      </section>

      <aside className="space-y-4">
        <div>
          <p className="text-sm font-medium text-brand-600">Current Records</p>
          <h3 className="text-xl font-semibold text-theme-text-primary">Recent Site Updates</h3>
        </div>
        {isLoading ? <p role="status">Loading site updates…</p> : updates.length === 0 && !error ? (
          <EmptyState
            description="Submitted and draft site updates for the selected project will appear here."
            title="No updates found"
          />
        ) : (
          <div className="space-y-3">
            {updates.map((update) => (
              <article
                className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs"
                key={update.id}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-theme-text-primary">
                      {update.update_date}
                    </p>
                    <p className="text-xs text-theme-text-muted">{update.work_location}</p>
                  </div>
                  <StatusBadge tone={update.status === 'submitted' ? 'success' : 'warning'}>
                    {update.status}
                  </StatusBadge>
                </div>
                <div className="mt-3 flex items-center gap-2 text-xs text-theme-text-muted">
                  <ClipboardList className="h-4 w-4" />
                  <span>{update.attendance_count} attendance</span>
                  <span>{update.overtime_hours} overtime</span>
                </div>
                <p className="mt-3 line-clamp-3 text-sm text-theme-text-secondary">
                  {update.progress_notes}
                </p>
                {update.submission_revision != null && (
                  <UpdateHistory updateId={update.id} />
                )}
                {scope && !error && <OwnedProgressPdf key={update.revision} update={update} />}
                {update.verified_at && (
                  <p className="mt-2 text-xs text-theme-text-muted">
                    Verified {formatEventTimestamp(update.verified_at)}
                    {update.verified_by_name ? ` by ${update.verified_by_name}` : ''}
                    {update.verified_report_id && (
                      <span className="block">Linked report {update.verified_report_id}</span>
                    )}
                  </p>
                )}
                {update.previous_id && <p className="text-sm">Correction of {update.previous_id}</p>}
                {update.allowed_actions?.includes('correct') && (
                  <Button disabled={isSaving} onClick={() => {
                    setCorrectionTarget(update);
                    setCorrectionReason('');
                    setCorrectionError('');
                  }}>Correct confirmed progress</Button>
                )}
                {update.allowed_actions?.includes('edit') ? (
                  <button
                    className="mt-3 text-sm font-medium text-brand-600 hover:text-brand-700 disabled:opacity-50"
                    disabled={isSaving}
                    onClick={() => void resumeDraft(update)}
                    type="button"
                  >
                    {update.status === 'draft' ? 'Resume draft' : 'Correct and resubmit'}
                  </button>
                ) : null}
              </article>
            ))}
          </div>
        )}
      </aside>
      {correctionTarget && (
        <Dialog open title="Correct confirmed progress" busy={isSaving}
          onClose={() => setCorrectionTarget(null)}>
          <form className="space-y-4" onSubmit={(event) => {
            event.preventDefault();
            const target = correctionTarget;
            const reason = correctionReason.trim();
            if (isSaving || !reason || target.supervisor_id !== user?.id || target.status !== 'verified') return;
            setIsSaving(true);
            setCorrectionError('');
            void correctVerifiedSupervisorUpdate(target, reason, scope ?? undefined)
              .then(async (corrected) => {
                setCorrectionTarget(null);
                await resumeDraft(corrected);
                await loadUpdates(target.project_id);
              })
              .catch((cause) => setCorrectionError(formatApiError(cause, 'Unable to start the correction.')))
              .finally(() => setIsSaving(false));
          }}>
            <label className="block text-sm" htmlFor="progress-correction-reason">Reason for correcting confirmed progress</label>
            <textarea id="progress-correction-reason" className="form-field min-h-24" required
              disabled={isSaving} value={correctionReason} onChange={(event) => setCorrectionReason(event.target.value)} />
            {correctionError && <p className="alert-error rounded-lg p-3" role="alert">{correctionError}</p>}
            <div className="flex flex-wrap justify-end gap-2">
              <Button autoFocus disabled={isSaving} onClick={() => setCorrectionTarget(null)}>Cancel</Button>
              <Button variant="primary" type="submit" loading={isSaving} disabled={!correctionReason.trim()}>Start correction</Button>
            </div>
          </form>
        </Dialog>
      )}
    </div>
  );
}

function Field({ children, error, errorId, label }: {
  children: ReactNode;
  error?: string;
  errorId?: string;
  label: string;
}) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-theme-text-secondary">{label}</span>
      {children}
      {error ? (
        <span
          id={errorId}
          role="alert"
          aria-live="polite"
          className="mt-1 block text-xs text-[var(--status-error-text)]"
        >
          {error}
        </span>
      ) : null}
    </label>
  );
}

function UpdateHistory({ updateId }: { updateId: string }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="mt-2 text-sm" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer">Submission and decision history</summary>
      {open && <SupervisorSubmissionHistory updateId={updateId} />}
    </details>
  );
}

function OwnedProgressPdf({ update }: { update: SupervisorUpdateRecord }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="mt-2 text-sm" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="min-h-11 cursor-pointer py-2">Site progress PDF</summary>
      {open && <EvidenceFiles update={update} />}
    </details>
  );
}

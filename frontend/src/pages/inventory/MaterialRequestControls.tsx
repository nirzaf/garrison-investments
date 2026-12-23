import { downloadProtectedBlob } from '../../api/fileUrls';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { Link } from 'react-router-dom';
import { useRef, useState } from 'react';

import { getBrowserSession } from '../../api/browserSession';
import { getDocumentVersionDownloadUrl, listDocuments } from '../../api/documents';
import { formatApiError } from '../../api/errors';
import {
  createMaterialRequest,
  createMaterialRequestDraft,
  fulfillMaterialRequest,
  listItemStock,
  listInventoryItemPage,
  listRequestProjects,
  materialSubmissionHistory,
  replaceMaterialRequest,
  resubmitMaterialRequest,
  saveMaterialRequestDraft,
  submitMaterialCorrectionDraft,
  type InventoryItemRecord,
  type MaterialQuantityCommand,
  type MaterialRequestCreatePayload,
  type MaterialRequestRecord,
  type RequestProjectOption,
  type StorageLocationRecord
} from '../../api/inventory';
import { deletePhoto, usePhotoDownload, listPhotos, uploadEntityFiles } from '../../api/photos';
import {
  EvidenceClassificationField,
  type EvidenceClassification
} from '../../components/evidence/EvidenceClassificationField';
import { GuideHint } from '../../components/help/GuideHint';
import { PageGuide } from '../../components/help/PageGuide';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { materialGuides } from '../../guidance/content/materials';

function stockMilliquantity(value: string) {
  const [whole, fraction = ''] = value.split('.');
  return BigInt(whole) * 1000n + BigInt(fraction.padEnd(3, '0'));
}

function unissuedQuantity(quantity: string, issued: string) {
  const remainder = stockMilliquantity(quantity) - stockMilliquantity(issued);
  return `${remainder / 1000n}.${String(remainder % 1000n).padStart(3, '0')}`;
}

const materialStageLabels: Record<number, string> = {
  1: 'Site Engineer',
  2: 'Group Project Manager',
  3: 'Operations Director',
  4: 'Managing Director'
};

const newLine = () => ({ key: crypto.randomUUID(), item_id: '', quantity: '' });
type MaterialItemLabel = Pick<InventoryItemRecord, 'id' | 'name' | 'unit'>;

type MaterialCorrection = {
  request: MaterialRequestRecord;
  snapshot?: MaterialRequestCreatePayload;
  replaceRemainder?: boolean;
};

export type MaterialOptionLoadState = {
  loading: boolean;
  loaded: boolean;
  error?: string;
};

export type MaterialOptionStatus = {
  locations: MaterialOptionLoadState;
};

export function MaterialRequestForm({
  locations,
  optionStatus,
  correction,
  authorityPending = false,
  active = true,
  onSuccess
}: {
  locations: StorageLocationRecord[];
  optionStatus: MaterialOptionStatus;
  correction?: MaterialCorrection;
  authorityPending?: boolean;
  active?: boolean;
  onSuccess: () => void;
}) {
  const snapshot = correction?.snapshot;
  const saved = correction?.request.draft_payload;
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const permissions = user?.permissions ?? [];
  const canReviewProjects = permissions.includes('projects:read');
  const canManageInventory = permissions.includes('inventory:manage');
  const canManageCatalogue = permissions.includes('inventory:catalogue:manage');
  const [draft, setDraft] = useState<MaterialRequestRecord | undefined>(
    correction?.request.status === 'draft' ? correction.request : undefined
  );
  const supervisor = user?.role === 'site_supervisor' || user?.role === 'senior_site_supervisor';
  const [search, setSearch] = useState('');
  const [itemSearch, setItemSearch] = useState('');
  const [itemOffset, setItemOffset] = useState(0);
  const [project, setProject] = useState<RequestProjectOption>();
  const projectInput = useRef<HTMLSelectElement>(null);
  const projectId = correction?.request.project_id ?? project?.id;
  const activeLocations = locations.filter(
    (location) => location.is_active && (!location.project_id || location.project_id === projectId)
  );
  const hasLocationGap = optionStatus.locations.loaded && activeLocations.length === 0;
  const itemTerm = useDebouncedSearch(itemSearch);
  const itemSearchPending = itemSearch.trim() !== itemTerm;
  const [locationId, setLocationId] = useState(saved?.from_location_id ?? correction?.request.from_location_id ?? '');
  const [reason, setReason] = useState(saved?.reason ?? '');
  const [notes, setNotes] = useState(saved?.notes ?? snapshot?.notes ?? correction?.request.notes ?? '');
  const [evidenceClassification, setEvidenceClassification] = useState<EvidenceClassification | ''>('');
  const [requirements, setRequirements] = useState<MaterialRequestCreatePayload['requirements']>(
    saved ? {
      required_date: saved.required_date ?? '', urgency: saved.urgency ?? 'routine',
      purpose: saved.purpose ?? '', specification: saved.specification ?? '',
      stock_availability: saved.stock_availability
    } : snapshot?.requirements ?? { required_date: '', urgency: 'routine', purpose: '', specification: '' }
  );
  const [evidence, setEvidence] = useState<Record<string, string>>(() =>
    Object.fromEntries((saved?.supporting_document_ids ?? snapshot?.requirements.supporting_document_ids ?? [])
      .map((id, index) => [id, `Previously selected document ${index + 1}`]))
  );
  const [documentSearch, setDocumentSearch] = useState('');
  const [documentOffset, setDocumentOffset] = useState(0);
  const documentTerm = useDebouncedSearch(documentSearch);
  const documents = useQuery({
    queryKey: ['material-evidence-documents', projectId, documentTerm, documentOffset],
    queryFn: ({ signal }) => listDocuments({
      project_id: projectId,
      search: documentTerm || undefined,
      limit: 20,
      offset: documentOffset
    }, signal),
    enabled: active && Boolean(projectId)
  });
  const [lines, setLines] = useState(() =>
    saved?.lines?.length ? saved.lines.map((line) => ({
      ...newLine(), item_id: line.item_id ?? '', quantity: line.quantity ?? ''
    })) : correction?.request.lines.length ? correction.request.lines.filter((line) => !correction.replaceRemainder || stockMilliquantity(line.issued_quantity) < stockMilliquantity(line.quantity)).map((line) => ({
      key: line.id, item_id: line.item_id, quantity: String(correction.replaceRemainder ? unissuedQuantity(line.quantity, line.issued_quantity) : line.quantity)
    })) : [newLine()]
  );
  const [selectedItemLabels, setSelectedItemLabels] = useState<Record<string, MaterialItemLabel>>(() =>
    Object.fromEntries((correction?.request.lines ?? [])
      .filter((line) => line.item_name)
      .map((line) => [line.item_id, {
        id: line.item_id, name: line.item_name!, unit: line.unit ?? ''
      }]))
  );
  const sessionGeneration = getBrowserSession()?.scope.generation ?? 0;
  const materialItems = useQuery({
    queryKey: ['material-request-item-options', user?.id, sessionGeneration, itemTerm, itemOffset],
    queryFn: ({ signal }) => listInventoryItemPage({
      search: itemTerm || undefined,
      active: true,
      item_type: 'consumable',
      limit: 30,
      offset: itemOffset
    }, signal),
    enabled: active && Boolean(user?.id),
    retry: false
  });
  const activeItems = materialItems.isSuccess && !materialItems.isFetching && !itemSearchPending
    ? materialItems.data.items : [];
  const selectedIds = new Set(lines.map((line) => line.item_id).filter(Boolean));
  const selectedItems = [
    ...Object.values(selectedItemLabels)
  ].filter((item, index, rows) => selectedIds.has(item.id) &&
    rows.findIndex((candidate) => candidate.id === item.id) === index);
  const selectedItemById = new Map(selectedItems.map((item) => [item.id, item]));
  const hasItemGap = materialItems.isSuccess && !materialItems.isFetching &&
    !itemSearchPending && materialItems.data.total === 0 && !itemTerm;
  const [error, setError] = useState<string | null>(null);
  const pending = useRef(false);
  const term = useDebouncedSearch(search);
  const projects = useQuery({
    queryKey: ['inventory-request-projects', term],
    queryFn: () => listRequestProjects(term || undefined),
    enabled: active && !correction
  });
  const attached = useQuery({
    queryKey: ['material-request-files', draft?.id],
    queryFn: () => listPhotos({ entityType: 'material_request', entityId: draft?.id }),
    enabled: active && Boolean(draft)
  });
  async function ensureDraft() {
    if (draft) return draft;
    const owner = await createMaterialRequestDraft(projectId!, correction?.request);
    setDraft(owner);
    return owner;
  }
  const save = useMutation({
    mutationFn: async () => {
      const owner = await ensureDraft();
      return saveMaterialRequestDraft(owner.id, {
        expected_revision: owner.revision,
        payload: {
          ...requirements,
          required_date: requirements.required_date || null,
          from_location_id: locationId || null,
          notes,
          reason,
          supporting_document_ids: Object.keys(evidence),
          lines: lines.map(({ item_id, quantity }) => ({ item_id: item_id || null, quantity }))
        }
      });
    },
    onSuccess: (updated) => {
      setDraft(updated);
      void queryClient.invalidateQueries({ queryKey: ['material-requests'] });
    },
    onError: (cause) => setError(formatApiError(cause, 'Unable to save the material request draft.'))
  });
  const media = useMutation({
    mutationFn: async (
      action:
        | { files: File[]; classification: EvidenceClassification }
        | { remove: string }
    ) => {
      if ('remove' in action) {
        await deletePhoto(action.remove);
        return;
      }
      const owner = await ensureDraft();
      try {
        for (const file of action.files) {
          await uploadEntityFiles({
            entityType: 'material_request', entityId: owner.id, files: [file],
            kind: file.type === 'application/pdf' ? 'attachment' : 'photo',
            classification: action.classification,
            idempotencyKey: crypto.randomUUID()
          });
        }
      } finally {
        await queryClient.invalidateQueries({ queryKey: ['material-request-files', owner.id] });
      }
    },
    onSettled: (_result, _error, action) => {
      if ('remove' in action && draft) void attached.refetch();
    }
  });
  const create = useMutation({
    mutationFn: (payload: MaterialRequestCreatePayload) => {
      const existing = draft ?? correction?.request;
      if (existing?.correction_target_id) {
        return submitMaterialCorrectionDraft(existing.id, { ...payload, expected_revision: existing.revision, reason });
      }
      if (existing && correction?.replaceRemainder) {
        return replaceMaterialRequest(existing.id, { ...payload, expected_revision: existing.revision, reason });
      }
      return existing
        ? resubmitMaterialRequest(existing.id, { ...payload, expected_revision: existing.revision, reason: reason || undefined })
        : createMaterialRequest(payload);
    }
  });
  const options = projects.data?.items ?? [];
  const existing = draft ?? correction?.request;
  const submitAction = existing?.correction_target_id ? 'submit_correction'
    : correction?.replaceRemainder ? 'replace_remainder' : 'resubmit';
  const maySubmit = !existing || existing.allowed_actions?.includes(submitAction);
  const maySaveDraft = !draft || draft.allowed_actions?.includes('save_draft');
  const canChooseProject = !correction && !project && !search.trim() && projects.isSuccess && options.length > 0;
  const canProceed = Boolean(maySubmit && projectId && !authorityPending && !projects.isError);

  return (
    <form
      id={!correction ? 'new-material-request' : undefined}
      tabIndex={!correction ? -1 : undefined}
      className="space-y-3 rounded-lg border border-theme-border bg-theme-card p-4"
      onSubmit={async (event) => {
        event.preventDefault();
        if (authorityPending || !maySubmit || !projectId || !locationId || pending.current || media.isPending || save.isPending) return;
        if (new Set(lines.map((line) => line.item_id)).size !== lines.length) {
          setError('Select each inventory item once.');
          return;
        }
        pending.current = true;
        setError(null);
        try {
          await create.mutateAsync({
            project_id: projectId,
            from_location_id: locationId,
            notes,
            requirements: {
              ...requirements,
              supporting_document_ids: Object.keys(evidence)
            },
            lines: lines.map(({ item_id, quantity }) => ({ item_id, quantity }))
          });
          setEvidence({});
          setDraft(undefined);
          setNotes('');
          setLines([newLine()]);
          onSuccess();
        } catch (cause) {
          setError(formatApiError(cause, 'Unable to create the material request.'));
        } finally {
          pending.current = false;
        }
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">
          {correction ? 'Correct material request' : 'Material request'}
        </h3>
        <PageGuide guide={materialGuides.materialRequest} reserve freshAt={projects.dataUpdatedAt}
          hint={correction ? undefined : 'materialRequest'} steps={[
          canChooseProject && 'chooseProject',
          canProceed && !correction && 'enterDetails',
          canProceed && (correction ? 'resubmit' : 'submit'),
          !correction && !project && !search.trim() && projects.isSuccess && options.length === 0 && 'noProject'
        ]} />
      </div>
      {!correction && <>
      {!project && <GuideHint view="materialRequest" eligible={canChooseProject}
        focusTarget={() => projectInput.current?.focus({ preventScroll: true })} />}
      <label className="block text-sm">
        Search eligible projects
        <input
          className="form-field"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </label>
      <label className="block text-sm">
        Request project
        <select
          ref={projectInput}
          className="form-field"
          required
          disabled={Boolean(draft) || media.isPending || save.isPending}
          value={project?.id ?? ''}
          onChange={(event) => {
            setEvidence({}); setDocumentOffset(0); setProject(options.find((option) => option.id === event.target.value));
            setLocationId('');
          }}
        >
          <option value="">Select a project</option>
          {project && !options.some((item) => item.id === project.id) && (
            <option value={project.id}>{project.name}</option>
          )}
          {options.map((option) => (
            <option key={option.id} value={option.id}>
              {option.code} · {option.name}
            </option>
          ))}
        </select>
      </label>
      {projects.isPending && <p role="status">Loading eligible projects…</p>}
      {projects.isError && (
        <p role="alert">{formatApiError(projects.error, 'Unable to load eligible projects.')}</p>
      )}
      {projects.data?.total === 0 && (
        <div role="status" className="space-y-2 text-sm">
          {search.trim() ? (
            <>
              <p>
                No active project matches “{search.trim()}”. Material requests are available only
                for active projects in your current access scope.
              </p>
              <button type="button" className="button-secondary" onClick={() => setSearch('')}>
                Clear project search
              </button>
            </>
          ) : (
            <p>
              No active project is available for a material request. This list includes only active
              projects in your current access scope. If you expected a project here, ask an
              authorized project manager to check its status and your project access.
            </p>
          )}
          {canReviewProjects && (
            <Link className="button-secondary inline-flex" to="/projects">
              Review projects
            </Link>
          )}
        </div>
      )}
      </>}
      <label className="block text-sm">
        Source location
        <select
          className="form-field"
          required
          value={locationId}
          onChange={(event) => setLocationId(event.target.value)}
        >
          <option value="">Select a location</option>
          {activeLocations.map((location) => (
            <option key={location.id} value={location.id}>
              {location.name}
            </option>
          ))}
        </select>
      </label>
      {optionStatus.locations.error && <p role="alert">{optionStatus.locations.error}</p>}
      {!optionStatus.locations.error && optionStatus.locations.loading && (
        <p role="status">Loading source locations…</p>
      )}
      {!optionStatus.locations.error && hasLocationGap && (
        <p role="status">
          {projectId
            ? 'No active source location is available for this project. Material requests need an active project or shared location. Ask an inventory manager to add one.'
            : 'Select a project to see its source locations. A shared location will appear here when one is active.'}
        </p>
      )}
      <div className="space-y-2" aria-label="Material item options">
        <label className="block text-sm" htmlFor="material-item-search">
          Search active consumable items by name, code or category
          <input
            id="material-item-search"
            className="form-field mt-1"
            type="search"
            maxLength={100}
            value={itemSearch}
            onChange={(event) => {
              setItemSearch(event.target.value);
              setItemOffset(0);
            }}
          />
        </label>
        {(materialItems.isPending || materialItems.isFetching || itemSearchPending) && (
          <p role="status">Loading material items…</p>
        )}
        {materialItems.isError && (
          <div className="space-y-2" role="alert">
            <p>{formatApiError(materialItems.error, 'Unable to load material items. Your request details remain unchanged.')}</p>
            <button type="button" className="button-secondary" onClick={() => void materialItems.refetch()}>
              Retry item search
            </button>
          </div>
        )}
        {materialItems.isSuccess && !materialItems.isFetching && !itemSearchPending &&
          materialItems.data.total === 0 && (
            <div role="status" className="space-y-2 text-sm">
              <p>
                {itemTerm
                  ? `No active consumable item matches “${itemTerm}”.`
                  : 'No active consumable item is available for a material request.'}
                {!itemTerm && ' Ask an inventory catalogue manager or inventory manager to add or activate one.'}
              </p>
              {itemTerm && (
                <button type="button" className="button-secondary" onClick={() => setItemSearch('')}>
                  Clear item search
                </button>
              )}
            </div>
          )}
        {materialItems.isSuccess && !materialItems.isFetching && !itemSearchPending &&
          materialItems.data.total > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-theme-text-muted">
              <span role="status">
                Showing {itemOffset + 1}–{Math.min(itemOffset + activeItems.length, materialItems.data.total)}
                {' '}of {materialItems.data.total} active consumable items
              </span>
              <div className="flex gap-2">
                <button type="button" className="button-secondary" disabled={itemOffset === 0}
                  onClick={() => setItemOffset((current) => Math.max(0, current - 30))}>
                  Previous items
                </button>
                <button type="button" className="button-secondary"
                  disabled={itemOffset + activeItems.length >= materialItems.data.total}
                  onClick={() => setItemOffset((current) => current + 30)}>
                  Next items
                </button>
              </div>
            </div>
          )}
      </div>
      {(hasLocationGap || hasItemGap) && (
        <div className="flex flex-wrap gap-2">
          {canManageInventory && (
            <Link className="button-secondary inline-flex" to="/materials#inventory-setup">
              Open inventory setup
            </Link>
          )}
          {!canManageInventory && canManageCatalogue && hasItemGap && (
            <Link className="button-secondary inline-flex" to="/inventory/catalogue">
              Open item catalogue
            </Link>
          )}
        </div>
      )}
      {lines.map((line, index) => (
        <div className="grid gap-2 sm:grid-cols-[2fr_1fr_auto]" key={line.key}>
          <label className="text-sm">
            Item {index + 1}
            <select
              aria-label={`Item ${index + 1}`}
              className="form-field"
              required
              disabled={materialItems.isPending || materialItems.isError || itemSearchPending || materialItems.isFetching}
              value={line.item_id}
              onChange={(event) => {
                const itemId = event.target.value;
                const item = activeItems.find((candidate) => candidate.id === itemId);
                if (item) {
                  const label: MaterialItemLabel = { id: item.id, name: item.name, unit: item.unit };
                  setSelectedItemLabels((current) => ({ ...current, [itemId]: label }));
                }
                setLines((current) => current.map((entry) =>
                  entry.key === line.key ? { ...entry, item_id: itemId } : entry
                ));
              }}
            >
              <option value="">Select an item</option>
              {line.item_id && !activeItems.some((item) => item.id === line.item_id) && (
                <option value={line.item_id}>
                  {selectedItemById.get(line.item_id)
                    ? `${selectedItemById.get(line.item_id)?.name} · ${selectedItemById.get(line.item_id)?.unit}`
                    : 'Previously selected item is unavailable; choose an active item'}
                </option>
              )}
              {activeItems.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name} · {item.unit}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm">
            Quantity {index + 1}
            <input
              className="form-field"
              required
              type="number"
              min="0.001"
              step="0.001"
              value={line.quantity}
              onChange={(event) =>
                setLines((current) =>
                  current.map((entry) =>
                    entry.key === line.key ? { ...entry, quantity: event.target.value } : entry
                  )
                )
              }
            />
          </label>
          <button
            className="button-secondary"
            type="button"
            aria-label={`Remove line ${index + 1}`}
            disabled={lines.length === 1 || create.isPending}
            onClick={() => setLines((current) => current.filter((entry) => entry.key !== line.key))}
          >
            Remove
          </button>
        </div>
      ))}
      <button
        className="button-secondary"
        type="button"
        disabled={lines.length >= 100 || create.isPending}
        onClick={() => setLines((current) => [...current, newLine()])}
      >
        Add line
      </button>
      <label className="block text-sm">
        Notes
        <input
          className="form-field"
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
        />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-sm">
          Required delivery date
          <input className="form-field" type="date" required value={requirements.required_date}
            onChange={(event) => setRequirements({ ...requirements, required_date: event.target.value })} />
        </label>
        <label className="text-sm">
          Urgency
          <select className="form-field" value={requirements.urgency}
            onChange={(event) => setRequirements({
              ...requirements, urgency: event.target.value as typeof requirements.urgency
            })}>
            <option value="routine">Routine</option>
            <option value="urgent">Urgent</option>
            <option value="critical">Critical</option>
          </select>
        </label>
      </div>
      <label className="block text-sm">
        Purpose and work scope
        <textarea className="form-field" required maxLength={2000} value={requirements.purpose}
          onChange={(event) => setRequirements({ ...requirements, purpose: event.target.value })} />
      </label>
      <label className="block text-sm">
        Material description and specification
        <textarea className="form-field" required maxLength={2000} value={requirements.specification}
          onChange={(event) => setRequirements({ ...requirements, specification: event.target.value })} />
      </label>
      <label className="block text-sm">
        Known stock availability (optional)
        <input className="form-field" maxLength={1000} value={requirements.stock_availability ?? ''}
          onChange={(event) => setRequirements({ ...requirements, stock_availability: event.target.value })} />
      </label>
      {projectId && (
        <fieldset className="space-y-2">
          <legend>Supporting project documents ({Object.keys(evidence).length}/10)</legend>
          <label className="block text-sm">Search supporting documents
            <input className="form-field" value={documentSearch} onChange={(event) => {
              setDocumentSearch(event.target.value);
              setDocumentOffset(0);
            }} />
          </label>
          {documents.isPending && <p role="status">Loading documents…</p>}
          {documents.isError && <p role="alert">Unable to load supporting documents.</p>}
          {documents.data?.items.filter((document) => document.active_version != null).map((document) => (
            <button className="form-button" key={document.id} type="button"
              disabled={Boolean(evidence[document.id]) || Object.keys(evidence).length >= 10}
              onClick={() => setEvidence((selected) => ({ ...selected, [document.id]: document.title }))}>
              Select {document.title}
            </button>
          ))}
          {documents.data && !documents.data.items.some((document) => document.active_version != null) &&
            <p>No active documents on this page.</p>}
          {documentOffset > 0 && <button type="button" onClick={() => setDocumentOffset(documentOffset - 20)}>Previous documents</button>}
          {documentOffset + 20 < (documents.data?.total ?? 0) &&
            <button type="button" onClick={() => setDocumentOffset(documentOffset + 20)}>Next documents</button>}
          {Object.entries(evidence).map(([id, label]) => (
            <button type="button" key={id} onClick={() => setEvidence((selected) =>
              Object.fromEntries(Object.entries(selected).filter(([key]) => key !== id)))}>
              Remove {label}
            </button>
          ))}
        </fieldset>
      )}
      {supervisor && projectId && !correction?.replaceRemainder && (
        <div className="space-y-2">
          <EvidenceClassificationField
            disabled={authorityPending || media.isPending || create.isPending || save.isPending}
            onChange={setEvidenceClassification}
            value={evidenceClassification}
          />
          <label className="block text-sm">Upload request evidence
            <input type="file" className="form-field" multiple accept="image/jpeg,image/png,.heic,application/pdf"
              disabled={authorityPending || media.isPending || create.isPending || save.isPending}
              onChange={(event) => {
                const files = Array.from(event.target.files ?? []);
                if (files.length) {
                  if (!evidenceClassification) {
                    setError('Select an evidence classification before uploading.');
                  } else {
                    media.mutate({ files, classification: evidenceClassification });
                  }
                }
                event.target.value = '';
              }} />
          </label>
          {media.isError && <p role="alert">{formatApiError(media.error, 'Unable to update evidence.')}</p>}
          {attached.data?.items.map((file) => (
            <div className="flex gap-2" key={file.id}>
              <span>{file.restricted ? 'Restricted evidence receipt' : file.original_name ?? 'Evidence file'}</span>
              {file.can_delete && <button type="button" disabled={authorityPending || media.isPending || create.isPending || save.isPending}
                onClick={() => media.mutate({ remove: file.id })}>Remove evidence</button>}
            </div>
          ))}
        </div>
      )}
      {(correction?.replaceRemainder || correction?.request.status === 'approved' || draft?.correction_target_id) && (
        <label className="block text-sm">Correction reason
          <textarea className="form-field" required maxLength={2000} value={reason}
            onChange={(event) => setReason(event.target.value)} />
        </label>
      )}
      {error && <p role="alert">{error}</p>}
      {supervisor && !correction?.replaceRemainder && (
        <button className="form-button" type="button"
          disabled={authorityPending || !maySaveDraft || !projectId || create.isPending || media.isPending || save.isPending}
          onClick={() => { setError(null); save.mutate(); }}>
          {save.isPending ? 'Saving draft…' : 'Save draft'}
        </button>
      )}
      {save.isSuccess && <p role="status">Draft saved.</p>}
      <button className="form-button" type="submit" disabled={authorityPending || !maySubmit || !projectId || create.isPending || media.isPending || save.isPending}>
        {create.isPending ? 'Submitting…' : correction ? 'Resubmit request' : 'Submit request'}
      </button>
    </form>
  );
}

export function MaterialRequestReview({
  request,
  locations,
  optionStatus,
  active = true,
  requestScope,
  authorityPending,
  onSuccess
}: {
  request: MaterialRequestRecord;
  locations: StorageLocationRecord[];
  optionStatus: MaterialOptionStatus;
  active?: boolean;
  requestScope: string;
  authorityPending: boolean;
  onSuccess: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const download = usePhotoDownload();
  const [evidenceError, setEvidenceError] = useState<string>();
  const [editing, setEditing] = useState(false);
  const history = useQuery({
    queryKey: ['material-submissions', request.id, request.revision, requestScope],
    queryFn: ({ signal }) => materialSubmissionHistory(request.id, signal),
    enabled: active && expanded
  });
  const recent = history.isSuccess ? history.data.submissions[0] : undefined;
  const actions = request.allowed_actions ?? [];
  const replaceRemainder = actions.includes('replace_remainder');
  const canCorrect = replaceRemainder || actions.includes('resubmit') ||
    actions.includes('submit_correction') || actions.includes('save_draft');

  return (
    <div className="mt-2 space-y-2">
      {request.submission_revision == null && request.status !== 'draft' && (
        <p>Legacy request. Technical verification and GPM approval are required before fulfillment.</p>
      )}
      <details open={expanded} onToggle={(event) => setExpanded(event.currentTarget.open)}>
        <summary className="cursor-pointer text-brand-600">Submission and decision history</summary>
        {evidenceError && <p role="alert">{evidenceError}</p>}
        {history.isPending && expanded && <p role="status">Loading history…</p>}
        {history.isError && (
          <p role="alert">{formatApiError(history.error, 'Unable to load submission history.')}</p>
        )}
        {history.isSuccess && history.data.submissions.map((submission) => (
          <section className="my-2 border-l border-theme-border pl-3" key={submission.submission_revision}>
            <h4 className="font-medium">Submission {submission.submission_revision}</h4>
            <p>Required {submission.requirements.requirements.required_date} · {submission.requirements.requirements.urgency}</p>
            <p>{submission.requirements.requirements.purpose}</p>
            <p>{submission.requirements.requirements.specification}</p>
            <ul>
              {Object.entries(submission.requirements.evidence_versions).map(([documentId, version], index) => (
                <li key={documentId}>
                  <button type="button" onClick={async () => {
                    try {
                      const file = await getDocumentVersionDownloadUrl(documentId, version);
                      downloadProtectedBlob(file.blob, file.filename);
                    } catch (cause) {
                      setEvidenceError(formatApiError(cause, 'Unable to open the submitted document.'));
                    }
                  }}>Open supporting document {index + 1} (version {version})</button>
                </li>
              ))}
              {submission.requirements.evidence_file_ids?.map((fileId, index) => (
                <li key={fileId}>
                  <button type="button" onClick={async () => {
                    try {
                      await download(fileId);
                    } catch (cause) {
                      setEvidenceError(formatApiError(cause, 'Unable to open evidence.'));
                    }
                  }}>Open evidence file {index + 1}</button>
                </li>
              ))}
              {submission.requirements.lines.map((line) => (
                <li key={line.item_id}>{line.name} · {line.quantity} {line.unit}</li>
              ))}
              {history.data?.decisions.filter(
                (decision) => decision.submission_revision === submission.submission_revision
              ).map((decision) => (
                <li key={decision.id}>
                  {materialStageLabels[decision.step_order] ?? `Stage ${decision.step_order}`} · {decision.status}
                  {decision.decision_comments && ` · ${decision.decision_comments}`}
                </li>
              ))}
            </ul>
          </section>
        ))}
        {canCorrect && !editing && history.isSuccess && (
          <button className="form-button" type="button" disabled={authorityPending} onClick={() => setEditing(true)}>
            {request.status === 'draft' ? 'Resume draft' : replaceRemainder ? 'Replace unissued remainder' : 'Correct and resubmit'}
          </button>
        )}
        {editing && canCorrect && (
          <MaterialRequestForm
            locations={locations}
            optionStatus={optionStatus}
            active={active}
            correction={{ request, snapshot: recent?.requirements, replaceRemainder }}
            authorityPending={authorityPending || history.isError}
            onSuccess={() => { setEditing(false); onSuccess(); }}
          />
        )}
      </details>
      <MaterialFulfillment request={request} active={active} authorityPending={authorityPending} onSuccess={onSuccess} />
    </div>
  );
}

function RequestLineAvailability({ itemId, locationId, active }: {
  itemId: string; locationId: string; active: boolean;
}) {
  const stock = useQuery({
    queryKey: ['inventory-stock', itemId],
    queryFn: ({ signal }) => listItemStock(itemId, signal),
    enabled: active
  });
  const balance = stock.data?.find((row) => row.location_id === locationId);
  if (stock.isPending) return <span>Loading availability…</span>;
  if (stock.isError) return <span role="alert">Availability unavailable</span>;
  return <span>{balance?.available_qty ?? '0'} available at source</span>;
}

function MaterialFulfillment({
  request,
  active,
  authorityPending,
  onSuccess
}: {
  request: MaterialRequestRecord;
  active: boolean;
  authorityPending: boolean;
  onSuccess: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [quantities, setQuantities] = useState<Record<string, string>>({});
  const [pending, setPending] = useState<'reserve' | 'issue' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const attempt = useRef<{
    signature: string;
    command: MaterialQuantityCommand;
    key: string;
  } | null>(null);
  const inFlight = useRef(false);
  const actions = request.allowed_actions ?? [];
  const eligible = actions.includes('reserve') || actions.includes('issue');

  async function fulfill(action: 'reserve' | 'issue') {
    if (inFlight.current || authorityPending || !actions.includes(action)) return;
    const command: MaterialQuantityCommand = {
      expected_revision: request.revision,
      lines: request.lines
        .filter((line) => quantities[line.id]?.trim())
        .map((line) => ({ line_id: line.id, quantity: quantities[line.id] }))
    };
    if (!command.lines.length) {
      setError('Enter a quantity for at least one line.');
      return;
    }
    const signature = JSON.stringify([action, command.lines]);
    if (attempt.current?.signature !== signature) {
      attempt.current = { signature, command, key: crypto.randomUUID() };
    }
    const intent = attempt.current;
    inFlight.current = true;
    setPending(action);
    setError(null);
    try {
      await fulfillMaterialRequest(request.id, action, intent.command, intent.key);
      setQuantities({});
      attempt.current = null;
      onSuccess();
    } catch (cause) {
      const status = isAxiosError(cause) ? cause.response?.status : undefined;
      if (status && status >= 400 && status < 500) {
        attempt.current = null;
        if ([401, 403, 404, 409].includes(status)) onSuccess();
      }
      setError(
        formatApiError(
          cause,
          'Unable to confirm the change. Retry the same quantities to check the result.'
        )
      );
    } finally {
      inFlight.current = false;
      setPending(null);
    }
  }

  return (
    <details
      className="mt-2 rounded-md border border-theme-border p-2"
      onToggle={(event) => setExpanded(event.currentTarget.open)}
    >
      <summary className="cursor-pointer font-medium">Request lines</summary>
      {request.lines.map((line) => {
        const itemName = line.item_name ?? line.item_id;
        const outstanding = unissuedQuantity(line.quantity, line.issued_quantity);
        return (
          <div className="mt-2 border-t border-theme-border pt-2" key={line.id}>
            <p>
              {itemName} {line.unit && `(${line.unit})`}
            </p>
            <p className="text-xs text-theme-text-muted">
              {line.quantity} requested · {outstanding} outstanding · {line.reserved_quantity}{' '}
              reserved · {line.issued_quantity} issued
            </p>
            {eligible && (
              <label className="block text-sm">
                Quantity for {itemName}
                <input
                  className="form-field"
                  type="number"
                  min="0.001"
                  step="0.001"
                  disabled={authorityPending || pending !== null}
                  value={quantities[line.id] ?? ''}
                  onChange={(event) =>
                    setQuantities({ ...quantities, [line.id]: event.target.value })
                  }
                />
                {expanded && request.from_location_id && (
                  <RequestLineAvailability
                    itemId={line.item_id}
                    locationId={request.from_location_id}
                    active={active}
                  />
                )}
              </label>
            )}
          </div>
        );
      })}
      {error && (
        <p role="alert" className="mt-2">
          {error}
        </p>
      )}
      {eligible && (
        <div className="mt-2 flex flex-wrap gap-2">
          {actions.includes('reserve') && (
            <button
              className="form-button"
              type="button"
              disabled={authorityPending || pending !== null}
              onClick={() => void fulfill('reserve')}
            >
              {pending === 'reserve' ? 'Reserving…' : 'Reserve selected'}
            </button>
          )}
          {actions.includes('issue') && (
            <button
              className="form-button"
              type="button"
              disabled={authorityPending || pending !== null}
              onClick={() => void fulfill('issue')}
            >
              {pending === 'issue' ? 'Issuing…' : 'Issue selected'}
            </button>
          )}
        </div>
      )}
    </details>
  );
}

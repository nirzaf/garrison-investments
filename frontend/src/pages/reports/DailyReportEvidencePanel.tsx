import { PDF_IMAGE_ACCEPT, REPORT_PHOTO_ACCEPT } from '../../api/fileValidation';
import type { PhotoRecord } from '../../api/photos';
import {
  EvidenceClassificationField,
  type EvidenceClassification
} from '../../components/evidence/EvidenceClassificationField';
import { StatusBadge } from '../../components/shared/StatusBadge';
import { Field, SectionHeader } from './DailyReportFormSections';

export function DailyReportEvidencePanel({
  uploadedFiles,
  queuedDraftPhotos,
  evidenceClassification,
  photoNames,
  attachmentNames,
  busy,
  failedUploadCount,
  retryDisabled,
  onClassification,
  onUpload,
  onPhotoNames,
  onAttachmentNames,
  onRetry
}: {
  uploadedFiles: readonly PhotoRecord[];
  queuedDraftPhotos: number;
  evidenceClassification: EvidenceClassification | '';
  photoNames: string;
  attachmentNames: string;
  busy: boolean;
  failedUploadCount: number;
  retryDisabled: boolean;
  onClassification: (value: EvidenceClassification | '') => void;
  onUpload: (files: FileList | null, kind: 'photo' | 'attachment') => void;
  onPhotoNames: (names: string) => void;
  onAttachmentNames: (names: string) => void;
  onRetry: () => void;
}) {
  return (
    <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
      <SectionHeader title="Photos And Attachments" />
      <p className="mb-3 text-sm text-theme-text-muted">
        {uploadedFiles.filter((file) => file.kind === 'photo').length} of 5 photos saved
        {queuedDraftPhotos > 0 ? ` · ${queuedDraftPhotos} photos queued for this draft` : ''}. JPEG,
        PNG and HEIC photos or PDF, JPEG and PNG attachments, up to 10 MiB per file.
      </p>
      <EvidenceClassificationField
        disabled={busy}
        onChange={onClassification}
        value={evidenceClassification}
      />
      <div className="grid gap-4 md:grid-cols-2">
        <Field label="Upload photos">
          <input
            accept={REPORT_PHOTO_ACCEPT}
            capture="environment"
            className="form-field"
            disabled={busy}
            multiple
            onChange={(event) => {
              onUpload(event.target.files, 'photo');
              event.target.value = '';
            }}
            type="file"
          />
        </Field>
        <Field label="Upload attachments">
          <input
            accept={PDF_IMAGE_ACCEPT}
            className="form-field"
            disabled={busy}
            multiple
            onChange={(event) => {
              onUpload(event.target.files, 'attachment');
              event.target.value = '';
            }}
            type="file"
          />
        </Field>
        <Field label="Photo file names">
          <textarea
            className="form-field min-h-20"
            onChange={(event) => onPhotoNames(event.target.value)}
            placeholder="zone-a.jpg"
            value={photoNames}
          />
        </Field>
        <Field label="Attachment file names">
          <textarea
            className="form-field min-h-20"
            onChange={(event) => onAttachmentNames(event.target.value)}
            placeholder="inspection.pdf"
            value={attachmentNames}
          />
        </Field>
      </div>
      {failedUploadCount ? (
        <>
          <p role="status" className="mt-3 text-sm text-theme-text-muted">
            Failed files are retained on this page for retry. Reselect them if you leave or reload before retrying.
          </p>
          <button
            className="form-field mt-2"
            disabled={retryDisabled}
            onClick={onRetry}
            type="button"
          >
            Retry {failedUploadCount} failed file(s)
          </button>
        </>
      ) : null}
      {uploadedFiles.length > 0 ? (
        <div className="mt-4 grid gap-2 text-sm text-theme-text-secondary">
          {uploadedFiles.map((file) => (
            <div
              className="flex items-center justify-between rounded-md border border-theme-border px-3 py-2"
              key={file.id}
            >
              <span>
                {file.restricted
                  ? 'Restricted evidence receipt'
                  : (file.original_name ?? 'Evidence file')}
              </span>
              <StatusBadge tone={file.restricted ? 'warning' : 'success'}>
                {file.processing_status}
              </StatusBadge>
            </div>
          ))}
        </div>
      ) : null}
    </section>
  );
}

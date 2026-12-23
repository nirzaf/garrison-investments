import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { getBrowserSession } from '../../api/browserSession';
import { formatApiError, isAccessDenied } from '../../api/errors';
import { listPhotos, type PhotoRecord } from '../../api/photos';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { PdfRecordActions } from '../../components/shared/PdfDocumentActions';
import { helpTopics } from '../../guidance/registry';

export function PdfEvidenceActions({
  path, source, photos, projectId, label
}: {
  path: string;
  source: string;
  photos: readonly PhotoRecord[];
  projectId?: string;
  label: string;
}) {
  const [selected, setSelected] = useState<string[]>([]);
  const eligible = photos.filter((photo) =>
    photo.kind === 'photo' && !photo.restricted && !photo.deleted_at &&
    photo.classification !== 'unclassified' && photo.processing_status === 'ready'
  );
  const ids = selected.filter((id) => eligible.some((item) => item.id === id));
  return (
    <div className="space-y-2">
      {eligible.length > 0 && (
        <fieldset className="min-w-0 space-y-1">
          <legend className="font-medium">Include selected photos ({ids.length}/20)</legend>
          {eligible.map((photo, index) => (
            <label className="flex min-h-11 items-center gap-2 break-all" key={photo.id}>
              <input type="checkbox" checked={ids.includes(photo.id)}
                disabled={ids.length >= 20 && !ids.includes(photo.id)}
                onChange={(event) => setSelected(event.target.checked
                  ? [...ids, photo.id] : ids.filter((id) => id !== photo.id))}
              />
              {photo.original_name ?? `Photo ${index + 1}`}
            </label>
          ))}
        </fieldset>
      )}
      <PdfRecordActions label={label} authorized={true} path={path}
        params={{ project_id: projectId, photo_id: ids }}
        sourceIdentity={`${source}:${ids.join(',')}`} />
    </div>
  );
}

export function ReportPdfCopyBody({ reportId, revision }: { reportId: string; revision: number }) {
  const scope = getBrowserSession()?.scope;
  const files = useQuery({
    queryKey: ['report-pdf-photos', scope?.ownerUserId, scope?.generation, reportId, revision],
    queryFn: ({ signal }) => listPhotos({
      entityType: 'daily_report', entityId: reportId, kind: 'photo'
    }, signal),
    enabled: scope !== undefined
  });
  const denied = isAccessDenied(files.error);
  return (
    <>
      {!denied && scope && (
        <>
          <div className="mb-2 flex items-center gap-2">
            <span>Optional photo appendix</span><HelpTooltip topic={helpTopics.pdfEvidenceCopy} />
          </div>
          {files.isPending && <p role="status">Loading available photos…</p>}
          <PdfEvidenceActions
            label="report evidence PDF" path={`/reports/${reportId}/evidence.pdf`}
            source={`${reportId}:${revision}`} photos={files.isSuccess ? files.data.items : []}
          />
        </>
      )}
      {files.isError && (
        <p role="alert">{formatApiError(files.error, 'Could not check the available photos.')}</p>
      )}
    </>
  );
}

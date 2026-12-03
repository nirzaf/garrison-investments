import { useRef, useState, type FormEvent } from 'react';

import { formatApiError as errMsg } from '../../api/errors';
import {
  applyHrWorkbook,
  previewHrWorkbook,
  type WorkbookApplyResponse,
  type WorkbookPreviewResponse
} from '../../api/hr';

export function useHRWorkbook(
  loadCore: () => Promise<unknown>,
  setError: (error: string | null) => void,
  setNotice: (message: string | null) => void
) {
  const [wbFile, setWbFile] = useState<File | null>(null);
  const [wbOverrides, setWbOverrides] = useState('{}');
  const [wbPreview, setWbPreview] = useState<WorkbookPreviewResponse | null>(null);
  const [wbApplyResult, setWbApplyResult] = useState<WorkbookApplyResponse | null>(null);
  const [wbPending, setWbPending] = useState(false);
  const inFlight = useRef(false);

  async function handleWorkbookPreview(e: FormEvent) {
    e.preventDefault();
    if (!wbFile || inFlight.current) return;
    inFlight.current = true;
    setWbPending(true);
    setError(null);
    setNotice(null);
    setWbPreview(null);
    setWbApplyResult(null);
    try {
      const parsed = JSON.parse(wbOverrides || '{}') as Record<string, string>;
      setWbPreview(await previewHrWorkbook(wbFile, parsed));
    } catch (err) {
      setError(errMsg(err, 'Workbook preview failed. Ensure valid CSV/XLSX and JSON overrides.'));
    } finally {
      inFlight.current = false;
      setWbPending(false);
    }
  }

  async function handleWorkbookApply() {
    if (!wbPreview || inFlight.current) return;
    inFlight.current = true;
    setWbPending(true);
    setError(null);
    setNotice(null);
    try {
      const parsed = JSON.parse(wbOverrides || '{}') as Record<string, string>;
      const res = await applyHrWorkbook({
        rows: wbPreview.rows.map((r) => ({
          user_name: r.user_name,
          email_source: r.email_source,
          portal_access_required: r.portal_access_required_raw,
          role_to_assign: r.role_source,
          role_description_auto: r.role_description_auto,
          privileges_auto: r.privileges_auto,
          access_scope_auto: r.access_scope_auto
        })),
        explicit_role_overrides: parsed,
        allow_missing_email_draft: true,
        create_access_requests: true
      });
      setWbApplyResult(res);
      setNotice(
        `Applied workbook: ${res.employees_created} created, ${res.access_requests_created} access requests queued.`
      );
      await loadCore();
    } catch (err) {
      setError(errMsg(err, 'Workbook apply failed.'));
    } finally {
      inFlight.current = false;
      setWbPending(false);
    }
  }

  return {
    wbOverrides,
    wbPending,
    wbPreview,
    wbApplyResult,
    setWbFile,
    setWbOverrides,
    setWbPreview,
    setWbApplyResult,
    handleWorkbookPreview,
    handleWorkbookApply
  };
}

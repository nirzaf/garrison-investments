import { Button } from '../../components/shared/Button';
import type { useHRWorkbook } from './useHRWorkbook';
import { PageGuide } from '../../components/help/PageGuide';
import { hrGuides } from '../../guidance/content/hr';

export function HRWorkbookPanel({ workbook }: { workbook: ReturnType<typeof useHRWorkbook> }) {
  const {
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
  } = workbook;
  return (
    <div className="rounded-lg border border-theme-border bg-theme-card p-5 space-y-4">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <h3 className="text-base font-semibold">Workbook Reconciliation</h3>
        <PageGuide guide={hrGuides.workbook} steps={['preview', wbPreview && 'resolve', wbPreview && 'apply']} />
      </div>
      <form className="space-y-3" onSubmit={(e) => void handleWorkbookPreview(e)}>
        <label className="block space-y-1 text-sm">
          <span>Personnel workbook</span>
          <input
            accept=".csv,.xlsx"
            className="form-field"
            disabled={wbPending}
            onChange={(e) => {
              setWbFile(e.target.files?.[0] ?? null);
              setWbPreview(null);
              setWbApplyResult(null);
            }}
            required
            type="file"
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span>Role mappings</span>
          <textarea
            className="w-full rounded border border-theme-border bg-theme-input px-2.5 py-1.5 font-mono text-xs"
            disabled={wbPending}
            onChange={(e) => {
              setWbOverrides(e.target.value);
              setWbPreview(null);
              setWbApplyResult(null);
            }}
            placeholder='{"Quantity Surveyor": "quantity_surveyor"}'
            rows={2}
            value={wbOverrides}
          />
        </label>
        <Button variant="primary" disabled={wbPending} type="submit">
          Preview workbook
        </Button>
      </form>
      {wbPreview && (
        <div className="space-y-3 text-xs">
          <p>
            Rows: {wbPreview.total_rows} · Ready: {wbPreview.ready_employee_rows} · Missing Email:{' '}
            {wbPreview.blocked_missing_email_rows} · Unmapped Titles: {wbPreview.unmapped_role_rows}
          </p>
          <ul className="space-y-2" aria-label="Workbook issues">
            {wbPreview.rows
              .filter((row) => (row.issues?.length ?? 0) > 0)
              .map((row) => (
                <li key={row.row_number}>
                  <strong>{row.user_name || `Entry ${row.row_number}`}</strong>
                  <ul className="ml-4 list-disc">
                    {row.issues?.map((issue) => (
                      <li key={issue}>{issue}</li>
                    ))}
                  </ul>
                </li>
              ))}
          </ul>
          <Button
            variant="secondary"
            disabled={wbPending}
            onClick={() => void handleWorkbookApply()}
            type="button"
          >
            Apply workbook reconciliation
          </Button>
        </div>
      )}
      {wbApplyResult && (
        <p className="text-xs text-theme-text-secondary">
          Applied: {wbApplyResult.employees_created} created,{' '}
          {wbApplyResult.access_requests_created} access requests queued.
        </p>
      )}
    </div>
  );
}

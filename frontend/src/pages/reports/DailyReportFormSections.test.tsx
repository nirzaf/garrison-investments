import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

import { DailyReportDraftStatus } from './DailyReportDraftStatus';
import { ReportMetadata } from './DailyReportFormSections';
import { createEmptyPayload, mapReportValidationIssues } from './dailyReportForm';

describe('daily report memoized sections', () => {
  it('wraps DailyReportDraftStatus and ReportMetadata in React.memo and renders expected controls', () => {
    expect((DailyReportDraftStatus as unknown as { $$typeof?: symbol }).$$typeof).toBe(
      Symbol.for('react.memo')
    );
    expect((ReportMetadata as unknown as { $$typeof?: symbol }).$$typeof).toBe(
      Symbol.for('react.memo')
    );

    const stableHandler = vi.fn();
    const initialForm = createEmptyPayload();
    const html = renderToStaticMarkup(
      <div>
        <DailyReportDraftStatus
          draftStatus="saved"
          syncConflicts={0}
          savedReportId={null}
          isOnline={true}
          isSaving={false}
          draftHydrated={true}
          queuedUploadIssues={[]}
          queuedUploadPending={false}
          queuedUploads={0}
          draftAccessMessage={null}
          reloadServerDraft={stableHandler}
          copyDraftText={stableHandler}
          saveDraft={stableHandler}
          removeQueuedUpload={stableHandler}
          retryQueuedUploads={stableHandler}
          checkDraftAccess={stableHandler}
        />
        <ReportMetadata
          form={initialForm}
          projects={[]}
          errors={{}}
          onChange={stableHandler}
          onExtraChange={stableHandler}
        />
      </div>
    );

    expect(html).toContain('Draft saved to server.');
    expect(html).toContain('Work area / location');
  });
});

describe('daily report validation mapping', () => {
  it('maps compact server row indexes to the matching form row after blank rows are filtered', () => {
    const form = createEmptyPayload();
    form.material_consumption = [
      { material_name: '', unit: '', quantity: '0', remarks: '' },
      { material_name: 'Grinding Disc', unit: 'piece', quantity: '3', remarks: '' }
    ];
    expect(mapReportValidationIssues(form, [
      { field: 'material_consumption.0.unit', message: 'Check this value.' }
    ])).toEqual({
      fieldErrors: { 'material_consumption.1.unit': 'Enter a unit for this material' },
      unmappedCount: 0
    });
  });

  it('keeps unknown safe server paths in the summary instead of attaching them to a wrong control', () => {
    const result = mapReportValidationIssues(createEmptyPayload(), [
      { field: 'unrecognized_field', message: 'Check this value.' }
    ]);
    expect(result).toEqual({ fieldErrors: {}, unmappedCount: 1 });
  });
});

import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

import { DailyReportDraftStatus } from './DailyReportDraftStatus';
import { ReportMetadata } from './DailyReportFormSections';
import { createEmptyPayload } from './dailyReportForm';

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

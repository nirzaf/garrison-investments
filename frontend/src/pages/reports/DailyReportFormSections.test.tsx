import { renderToStaticMarkup } from 'react-dom/server';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, expect, it, vi } from 'vitest';

import { AuthContext } from '../../context/auth-context';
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
    const queryClient = new QueryClient();
    const html = renderToStaticMarkup(
      <QueryClientProvider client={queryClient}>
        <AuthContext.Provider value={{
          user: {
            id: '00000000-0000-4000-8000-000000000001',
            email: 'test@example.com',
            full_name: 'Test User',
            is_active: true,
            must_change_password: false,
            role: 'managing_director',
            permissions: []
          },
          isAuthenticated: true,
          isLoading: false,
          login: async () => ({ challengeId: 'challenge', expiresAt: '2026-12-11T00:00:00Z' }),
          verifyOtp: async () => undefined,
          changePassword: async () => undefined,
          logout: async () => undefined
        }}>
          <div>
            <DailyReportDraftStatus
              draftStatus="saved"
              savedReportId={null}
              isOnline={true}
              isSaving={false}
              draftHydrated={true}
              queuedUploadIssues={[]}
              queuedUploadPending={false}
              queuedUploads={0}
              recoveryReason={null}
              startNewReport={stableHandler}
              reloadServerDraft={stableHandler}
              copyDraftText={stableHandler}
              saveDraft={stableHandler}
              removeQueuedUpload={stableHandler}
              retryQueuedUploads={stableHandler}
              checkDraftAccess={stableHandler}
            />
            <ReportMetadata
              form={initialForm}
              errors={{}}
              onChange={stableHandler}
              onExtraChange={stableHandler}
            />
          </div>
        </AuthContext.Provider>
      </QueryClientProvider>
    );

    expect(html).toContain('Draft saved to server.');
    expect(html).toContain('Work area / location');
  });
});

describe('daily report validation mapping', () => {
  it('maps a submitted row to its current form row after blank rows were filtered', () => {
    const current = createEmptyPayload();
    current.material_consumption = [
      { material_name: '', unit: '', quantity: '0', remarks: '' },
      { material_name: 'Grinding Disc', unit: '  ', quantity: '3', remarks: '' }
    ];
    const submitted = createEmptyPayload();
    submitted.material_consumption = [
      { material_name: 'Grinding Disc', unit: '  ', quantity: '3', remarks: '' }
    ];
    expect(mapReportValidationIssues(current, [
      { field: 'material_consumption.0.unit', message: 'Check this value.' }
    ], submitted)).toEqual({
      fieldErrors: { 'material_consumption.1.unit': 'Enter a unit for this material' },
      unmappedCount: 0
    });
  });

  it('does not attach a delayed server row error after that row was removed or changed', () => {
    const submitted = createEmptyPayload();
    submitted.material_consumption = [
      { material_name: 'Grinding Disc', unit: '  ', quantity: '3', remarks: '' }
    ];
    const current = createEmptyPayload();
    current.material_consumption = [
      { material_name: 'Safety Gloves', unit: 'pair', quantity: '5', remarks: '' }
    ];
    expect(mapReportValidationIssues(current, [
      { field: 'material_consumption.0.unit', message: 'Check this value.' }
    ], submitted)).toEqual({ fieldErrors: {}, unmappedCount: 1 });
  });

  it('uses the report-level fallback for legacy row errors without a submitted snapshot', () => {
    const current = createEmptyPayload();
    current.material_consumption = [
      { material_name: 'Grinding Disc', unit: '  ', quantity: '3', remarks: '' }
    ];
    expect(mapReportValidationIssues(current, [
      { field: 'material_consumption.0.unit', message: 'Check this value.' }
    ])).toEqual({ fieldErrors: {}, unmappedCount: 1 });
  });

  it('keeps unknown safe server paths in the summary instead of attaching them to a wrong control', () => {
    const result = mapReportValidationIssues(createEmptyPayload(), [
      { field: 'unrecognized_field', message: 'Check this value.' }
    ]);
    expect(result).toEqual({ fieldErrors: {}, unmappedCount: 1 });
  });
});

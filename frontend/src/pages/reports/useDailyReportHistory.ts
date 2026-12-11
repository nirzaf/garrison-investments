import { useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';

import { getBrowserSession } from '../../api/browserSession';
import { formatApiError, isAccessDenied } from '../../api/errors';
import { sameScope, type OfflineScope } from '../../api/offlineDb';
import { getDailyReport, listDailyReports, type DailyReportRecord } from '../../api/reports';

const emptyReports: DailyReportRecord[] = [];
export const REPORT_HISTORY_PAGE_SIZE = 20;

export function useDailyReportHistory(
  scope: OfflineScope | undefined,
  projectId: string,
  focusedReportId: string | null,
  setError: (message: string) => void
) {
  const [reportResult, setReportResult] = useState<{
    scope: OfflineScope;
    projectId: string;
    offset: number;
    total: number;
    items: DailyReportRecord[];
  }>();
  const [page, setPage] = useState({ projectId, offset: 0 });
  const offset = page.projectId === projectId ? page.offset : 0;
  const currentOffset = useRef(offset);
  useLayoutEffect(() => {
    currentOffset.current = offset;
  }, [offset]);
  const setReportOffset = useCallback(
    (next: number) => setPage({ projectId, offset: Math.max(0, next) }),
    [projectId]
  );
  const visibleReportResult =
    reportResult?.projectId === projectId && sameScope(scope, reportResult.scope)
      ? reportResult
      : undefined;
  const reportList = visibleReportResult?.items ?? emptyReports;
  const reportRequest = useRef<AbortController | null>(null);
  const currentProject = useRef(projectId);
  useLayoutEffect(() => {
    currentProject.current = projectId;
  }, [projectId]);
  const focusedReport = useQuery({
    queryKey: [
      'daily-report',
      'detail',
      scope?.namespace,
      scope?.ownerUserId,
      scope?.generation,
      focusedReportId
    ],
    queryFn: ({ signal }) => getDailyReport(focusedReportId!, scope, signal),
    enabled: Boolean(
      scope && focusedReportId && !reportList.some((report) => report.id === focusedReportId)
    ),
    retry: false
  });
  const linkedReport = scope && focusedReport.isSuccess ? focusedReport.data : null;
  const reports = useMemo(
    () =>
      linkedReport && !reportList.some((report) => report.id === linkedReport.id)
        ? [linkedReport, ...reportList]
        : reportList,
    [linkedReport, reportList]
  );
  const linkedReportError = focusedReport.isError
    ? formatApiError(focusedReport.error, 'Unable to open linked report.')
    : null;

  const loadReports = useCallback(
    async (projectId = '') => {
      if (!scope || currentProject.current !== projectId) return;
      reportRequest.current?.abort();
      const controller = new AbortController();
      reportRequest.current = controller;
      try {
        const pageOffset = currentOffset.current;
        const response = await listDailyReports(
          { project_id: projectId || undefined, limit: REPORT_HISTORY_PAGE_SIZE, offset: pageOffset },
          controller.signal
        );
        if (!controller.signal.aborted && sameScope(getBrowserSession()?.scope, scope)) {
          setReportResult({
            scope,
            projectId,
            offset: pageOffset,
            total: response.total,
            items: response.items
          });
        }
      } catch (failure) {
        if (controller.signal.aborted || !sameScope(getBrowserSession()?.scope, scope)) return;
        if (isAccessDenied(failure)) setReportResult(undefined);
        throw failure;
      }
    },
    [scope]
  );

  useEffect(() => {
    let active = true;
    void loadReports(projectId).catch((failure) => {
      if (active) setError(formatApiError(failure, 'Unable to load reports.'));
    });
    return () => {
      active = false;
      reportRequest.current?.abort();
    };
  }, [projectId, offset, loadReports, setError]);

  const removeProjectReports = useCallback((deniedProject: string) => {
    setReportResult(
      (result) =>
        result && {
          ...result,
          items: result.items.filter((row) => row.project_id !== deniedProject)
        }
    );
  }, []);

  return {
    reports,
    linkedReportError,
    visibleReportResult,
    loadReports,
    removeProjectReports,
    reportOffset: offset,
    reportTotal: visibleReportResult?.total ?? 0,
    setReportOffset
  };
}

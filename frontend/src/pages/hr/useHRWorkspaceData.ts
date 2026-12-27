import { useCallback, useEffect, useRef, useState } from 'react';

import {
  isAbortError,
  listAccessRequests,
  listDepartments,
  listEmployees,
  listExpiringCompliance,
  listHrDocuments,
  listLeaveTypes,
  listOffboardingCases,
  listPolicies,
  listPositions,
  listRequisitions,
  type AccessRequestRecord,
  type DepartmentRecord,
  type EmployeeDirectoryRecord,
  type ExpiringComplianceResponse,
  type HrDocumentRecord,
  type LeaveTypeRecord,
  type OffboardingCaseRecord,
  type PolicyDocumentRecord,
  type PositionRecord,
  type RequisitionRecord
} from '../../api/hr';
import { isAccessDenied, normalizeApiError, type NormalizedApiError } from '../../api/errors';

export type HrTab =
  | 'site'
  | 'overview'
  | 'directory'
  | 'access'
  | 'recruitment'
  | 'documents'
  | 'attendance'
  | 'leave'
  | 'operations'
  | 'training'
  | 'payroll'
  | 'performance';

export type CoreResource =
  | 'departments'
  | 'positions'
  | 'employees'
  | 'accessRequests'
  | 'compliance'
  | 'requisitions'
  | 'documents'
  | 'leaveTypes'
  | 'policies'
  | 'offboarding';

export const coreResourceLabels: Record<CoreResource, string> = {
  departments: 'Departments',
  positions: 'Positions',
  employees: 'Employee directory',
  accessRequests: 'Access requests',
  compliance: 'Compliance records',
  requisitions: 'Recruitment requisitions',
  documents: 'HR documents',
  leaveTypes: 'Leave types',
  policies: 'HR policies',
  offboarding: 'Offboarding cases'
};

export const tabResources: Partial<Record<HrTab, CoreResource[]>> = {
  overview: ['departments'],
  directory: ['departments', 'positions', 'employees'],
  access: ['accessRequests'],
  recruitment: ['requisitions'],
  documents: ['documents', 'compliance'],
  attendance: [],
  leave: ['leaveTypes'],
  operations: ['policies', 'offboarding']
};

export function useHRWorkspaceData({
  tab,
  userId,
  role,
  permissions,
  employeeSearch,
  debouncedEmployeeSearch,
  employeeOffset
}: {
  tab: HrTab | undefined;
  userId: string | undefined;
  role: string | undefined;
  permissions: readonly string[];
  employeeSearch: string;
  debouncedEmployeeSearch: string;
  employeeOffset: number;
}) {
  const permissionKey = permissions.join('|');
  const [coreLoading, setCoreLoading] = useState<Partial<Record<CoreResource, boolean>>>({});
  const [coreErrors, setCoreErrors] = useState<Partial<Record<CoreResource, NormalizedApiError>>>(
    {}
  );
  const coreRequests = useRef<Partial<Record<CoreResource, number>>>({});
  const coreControllers = useRef<Partial<Record<CoreResource, AbortController>>>({});
  const automaticLoad = useRef<{ scope: string; search: string; offset: number } | undefined>(
    undefined
  );
  const [departments, setDepartments] = useState<DepartmentRecord[]>([]);
  const [positions, setPositions] = useState<PositionRecord[]>([]);
  const [employees, setEmployees] = useState<EmployeeDirectoryRecord[]>([]);
  const [accessRequests, setAccessRequests] = useState<AccessRequestRecord[]>([]);
  const [requisitions, setRequisitions] = useState<RequisitionRecord[]>([]);
  const [documents, setDocuments] = useState<HrDocumentRecord[]>([]);
  const [compliance, setCompliance] = useState<ExpiringComplianceResponse | null>(null);
  const [leaveTypes, setLeaveTypes] = useState<LeaveTypeRecord[]>([]);
  const [policies, setPolicies] = useState<PolicyDocumentRecord[]>([]);
  const [offboarding, setOffboarding] = useState<OffboardingCaseRecord[]>([]);
  const [employeeTotal, setEmployeeTotal] = useState(0);
  const identity = JSON.stringify([userId, role, permissionKey]);
  const previousIdentity = useRef(identity);
  useEffect(() => {
    if (previousIdentity.current === identity) return;
    previousIdentity.current = identity;
    Object.values(coreControllers.current).forEach((controller) => controller?.abort());
    coreControllers.current = {};
    automaticLoad.current = undefined;
    setCoreLoading({});
    setCoreErrors({});
    setDepartments([]);
    setPositions([]);
    setEmployees([]);
    setAccessRequests([]);
    setRequisitions([]);
    setDocuments([]);
    setCompliance(null);
    setLeaveTypes([]);
    setPolicies([]);
    setOffboarding([]);
    setEmployeeTotal(0);
  }, [identity]);

  useEffect(
    () => () => {
      Object.values(coreControllers.current).forEach((controller) => controller?.abort());
    },
    []
  );

  const loadCore = useCallback(
    async (only?: CoreResource) => {
      const allowedPermissions = new Set(permissionKey.split('|'));
      const hasPerm = (permission: string) => allowedPermissions.has(permission);
      const clearResource: Record<CoreResource, () => void> = {
        departments: () => setDepartments([]),
        positions: () => setPositions([]),
        employees: () => {
          setEmployees([]);
          setEmployeeTotal(0);
        },
        accessRequests: () => setAccessRequests([]),
        requisitions: () => setRequisitions([]),
        documents: () => setDocuments([]),
        compliance: () => setCompliance(null),
        leaveTypes: () => setLeaveTypes([]),
        policies: () => setPolicies([]),
        offboarding: () => setOffboarding([])
      };
      const load = async <T>(
        resource: CoreResource,
        request: (signal: AbortSignal) => Promise<T>,
        accept: (result: T) => void
      ) => {
        if (only && only !== resource) return;
        coreControllers.current[resource]?.abort();
        const controller = new AbortController();
        coreControllers.current[resource] = controller;
        const version = (coreRequests.current[resource] ?? 0) + 1;
        coreRequests.current[resource] = version;
        setCoreLoading((current) => ({ ...current, [resource]: true }));
        setCoreErrors((current) => ({ ...current, [resource]: undefined }));
        try {
          const result = await request(controller.signal);
          if (controller.signal.aborted || coreRequests.current[resource] !== version) return;
          accept(result);
        } catch (failure) {
          if (
            controller.signal.aborted ||
            isAbortError(failure) ||
            coreRequests.current[resource] !== version
          ) {
            return;
          }
          if (isAccessDenied(failure)) clearResource[resource]();
          setCoreErrors((current) => ({
            ...current,
            [resource]: normalizeApiError(
              failure,
              `Unable to load ${coreResourceLabels[resource].toLowerCase()}.`
            )
          }));
        } finally {
          if (coreControllers.current[resource] === controller) {
            setCoreLoading((current) => ({ ...current, [resource]: false }));
          }
        }
      };

      const requests: Promise<void>[] = [];
      if ((tab === 'overview' || tab === 'directory') && hasPerm('hr:employees:read')) {
        requests.push(
          load(
            'departments',
            (signal) => listDepartments(signal),
            (result) => setDepartments(result.items)
          )
        );
      }
      if (tab === 'directory' && hasPerm('hr:employees:read')) {
        requests.push(
          load(
            'positions',
            (signal) => listPositions(signal),
            (result) => setPositions(result.items)
          )
        );
        requests.push(
          load(
            'employees',
            (signal) =>
              listEmployees(
                {
                  search: debouncedEmployeeSearch || undefined,
                  offset: employeeOffset,
                  limit: 50
                },
                signal
              ),
            (result) => {
              setEmployees(result.items);
              setEmployeeTotal(result.total);
            }
          )
        );
      }
      if (tab === 'access' && (hasPerm('hr:employees:read') || hasPerm('users:manage'))) {
        requests.push(
          load(
            'accessRequests',
            (signal) => listAccessRequests(undefined, signal),
            (result) => setAccessRequests(result.items)
          )
        );
      }
      if (tab === 'documents' && hasPerm('hr:compliance:manage')) {
        requests.push(
          load('compliance', (signal) => listExpiringCompliance(60, signal), setCompliance)
        );
      }
      if (tab === 'recruitment' && hasPerm('hr:recruitment:manage')) {
        requests.push(
          load(
            'requisitions',
            (signal) => listRequisitions(signal),
            (result) => setRequisitions(result.items)
          )
        );
      }
      if (tab === 'documents' && hasPerm('hr:documents:manage')) {
        requests.push(
          load(
            'documents',
            (signal) => listHrDocuments(undefined, signal),
            (result) => setDocuments(result.items)
          )
        );
      }
      if (tab === 'leave' && hasPerm('hr:leave:manage')) {
        requests.push(
          load(
            'leaveTypes',
            (signal) => listLeaveTypes(signal),
            (result) => setLeaveTypes(result.items)
          )
        );
      }
      if (tab === 'operations' && hasPerm('hr:employees:read')) {
        requests.push(
          load(
            'policies',
            (signal) => listPolicies(signal),
            (result) => setPolicies(result.items)
          )
        );
      }
      if (tab === 'operations' && hasPerm('hr:offboarding:manage')) {
        requests.push(
          load(
            'offboarding',
            (signal) => listOffboardingCases(undefined, signal),
            (result) => setOffboarding(result.items)
          )
        );
      }
      await Promise.all(requests);
    },
    [permissionKey, tab, debouncedEmployeeSearch, employeeOffset]
  );

  const resourceScope = JSON.stringify([tab, userId, role, permissionKey]);
  useEffect(() => {
    const previous = automaticLoad.current;
    const sameScope = previous?.scope === resourceScope;
    if (!sameScope && previous !== undefined) {
      Object.values(coreControllers.current).forEach((controller) => controller?.abort());
      coreControllers.current = {};
      setCoreLoading({});
    }
    if (tab === 'directory' && employeeSearch.trim() !== debouncedEmployeeSearch) return;
    if (
      previous &&
      sameScope &&
      previous.search === debouncedEmployeeSearch &&
      previous.offset === employeeOffset
    )
      return;
    automaticLoad.current = {
      scope: resourceScope,
      search: debouncedEmployeeSearch,
      offset: employeeOffset
    };
    if (!sameScope || tab === 'directory') void loadCore(sameScope ? 'employees' : undefined);
  }, [loadCore, resourceScope, tab, employeeSearch, debouncedEmployeeSearch, employeeOffset]);

  return {
    coreLoading,
    coreErrors,
    departments,
    positions,
    employees,
    accessRequests,
    requisitions,
    documents,
    compliance,
    leaveTypes,
    policies,
    offboarding,
    employeeTotal,
    loadCore
  };
}

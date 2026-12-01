import { isAxiosError } from 'axios';

export type ApiFieldIssue = { field: string; message: string };
type ErrorGuidance = { message: string; reason: string; resolution: string };
export type NormalizedApiError = ErrorGuidance & {
  code: string | null;
  fieldIssues: ApiFieldIssue[];
  retryable: boolean;
  status?: number;
  retryAfter?: number;
  retryAfterTooLong?: boolean;
  cancelled?: boolean;
};

export function isAccessDenied(error: unknown): boolean {
  return isAxiosError(error) && [401, 403, 404].includes(error.response?.status ?? 0);
}

const guidance: Record<string, ErrorGuidance> = {
  DOCUMENT_VERSION_ARCHIVED: {
    message: 'Archived — contact an administrator.',
    reason: 'This version is held in the archive.',
    resolution: 'Contact an administrator if you need a copy of this version.'
  },
  DOCUMENT_VERSION_RECOVERY_PENDING: {
    message: 'Recovery in progress — contact an administrator.',
    reason: 'This version is currently unavailable for download.',
    resolution: 'Contact an administrator for an update.'
  },
  PDF_RENDER_FAILED: {
    message: 'The PDF could not be generated.',
    reason: 'The document renderer encountered an error.',
    resolution: 'Try again or contact support if the error continues.'
  },
  PDF_GENERATION_BUSY: {
    message: 'PDF generation is busy.',
    reason: 'The active document requests reached the generation limit.',
    resolution: 'Wait a few seconds and try again.'
  },
  PDF_LIMIT_EXCEEDED: {
    message: 'This PDF exceeds the document limit.',
    reason: 'The selected content is too large for one PDF.',
    resolution: 'Narrow the filters, shorten the content, or select fewer photos.'
  },
  PDF_UNSUPPORTED_TEXT: {
    message: 'The document contains characters the available fonts cannot print.',
    reason: 'The PDF could not reproduce the source text accurately.',
    resolution: 'Review the source text or contact support.'
  },
  PDF_SOURCE_CHANGED: {
    message: 'The document source changed.',
    reason: 'The record or its authorized contents changed while preparing the PDF.',
    resolution: 'Refresh the record and prepare the PDF again.'
  },
  PDF_SOURCE_NOT_FINAL: {
    message: 'The source has not been finalized.',
    reason: 'This document requires an approved source.',
    resolution: 'Return to the record and check its status.'
  },
  QUOTATION_PDF_TOTAL_MISMATCH: {
    message: 'The itemized total must match the saved quotation amount.',
    reason: 'The entered quantities, discounts and tax produce a different total.',
    resolution: 'Review the items or use Edit to update the saved quotation amount.'
  },
  QUOTATION_PDF_PREVIEW_CHANGED: {
    message: 'The quotation PDF preview changed.',
    reason: 'The saved request and its preview describe different document inputs.',
    resolution: 'Preview the current inputs before saving a PDF.'
  },
  PROJECT_CREATE_KEY_CONFLICT: {
    message: 'This save key already belongs to another project request.',
    reason: 'The earlier saved request used different project details.',
    resolution: 'Review the project register before starting another save.'
  },
  REPORT_CREATE_KEY_CONFLICT: {
    message: 'This save key already belongs to another report request.',
    reason: 'The earlier request used different report details.',
    resolution: 'Review the saved report and keep this draft until the result is confirmed.'
  },
  PHOTO_UPLOAD_KEY_CONFLICT: {
    message: 'This upload key already belongs to another upload request.',
    reason: 'The saved upload intent differs from this request.',
    resolution: 'Review the saved attachments before trying to upload again.'
  },
  DAILY_REPORT_REVISION_CONFLICT: {
    message: 'This report changed.',
    reason: 'The saved report has a newer revision.',
    resolution: 'Review the saved report before submitting any changes.'
  },
  VALIDATION_ERROR: {
    message: 'Check the highlighted fields.',
    reason: 'Some request fields are missing or invalid.',
    resolution: 'Correct the fields and submit again.'
  },
  INVALID_PROJECT_STATUS: {
    message: 'The selected project status is unavailable.',
    reason: 'The action requires an allowed project status.',
    resolution: 'Choose one of the available statuses.'
  },
  PROJECT_REVISION_CONFLICT: {
    message: 'This record changed.',
    reason: 'The project was updated after you opened it.',
    resolution: 'Compare the saved details with your changes before trying again.'
  },
  QUOTATION_REVISION_CONFLICT: {
    message: 'This quotation changed. Reload it before saving.',
    reason: 'The saved quotation has a newer revision.',
    resolution: 'Compare the saved details with your changes before trying again.'
  },
  PROJECT_READ_ONLY: {
    message: 'This project is finalized and cannot be edited.',
    reason: 'Completed and cancelled projects are read-only.',
    resolution: 'Contact a director if a correction is required.'
  },
  PROJECT_FORBIDDEN: {
    message: 'This project is unavailable to your account.',
    reason: 'Your current project access does not permit the action.',
    resolution: 'Return to the project register or contact a director.'
  },
  PROJECT_MEMBER_EXISTS: {
    message: 'This person is already on the project team.',
    reason: 'The project already has an active membership for this person.',
    resolution: 'Refresh the team before making any more changes.'
  },
  PROJECT_MEMBER_NOT_FOUND: {
    message: 'This membership is unavailable.',
    reason: 'The current project team may have changed.',
    resolution: 'Refresh the team and review the current members.'
  },
  PERMISSION_DENIED: {
    message: 'Your account cannot perform this action.',
    reason: 'Current permissions or assignment do not allow it.',
    resolution: 'Return to an accessible view or contact the person responsible for the workflow.'
  },
  AUTH_REQUIRED: {
    message: 'Your session ended or your access changed.',
    reason: 'This action requires a current signed-in session.',
    resolution: 'Sign in again to continue.'
  },
  RATE_LIMITED: {
    message: 'Too many requests.',
    reason: 'The portal is limiting requests for this action.',
    resolution: 'Wait and try again later.'
  },
  INTERNAL_SERVER_ERROR: {
    message: 'The portal could not complete the request.',
    reason: 'The server returned an error.',
    resolution: 'Refresh to check the saved result before retrying a change.'
  },
  FINANCE_WRITE_FORBIDDEN: {
    message: 'Financial changes are unavailable here.',
    reason: 'This action is disabled by the current finance policy.',
    resolution: 'Use the approved finance process.'
  },
  INVENTORY_ANALYTICS_FORBIDDEN: {
    message: 'Material analytics are unavailable to your account.',
    reason: 'This action requires inventory viewing access.',
    resolution: 'Choose an available analytics export.'
  },
  ANALYTICS_PROJECT_NOT_FOUND: {
    message: 'This project is unavailable.',
    reason: 'The project cannot be included under your current access.',
    resolution: 'Clear the project filter and review accessible results.'
  },
  INVALID_ANALYTICS_DATE_RANGE: {
    message: 'The activity end date must be on or after the start date.',
    reason: 'The date range is reversed.',
    resolution: 'Correct the activity dates and apply the filters again.'
  },
  HISTORICAL_DATE_INVALID: {
    message: 'Choose a past date for historical attendance.',
    reason: 'Historical attendance is limited to past work dates.',
    resolution: 'Choose a past date or switch to normal attendance.'
  },
  HISTORICAL_REASON_REQUIRED: {
    message: 'Enter a reason for historical attendance.',
    reason: 'The historical record requires a reason before review.',
    resolution: 'Add a reason and submit again.'
  },
  REPORT_SELF_APPROVAL_FORBIDDEN: {
    message: 'An independent reviewer must approve this report.',
    reason: 'The report cannot be approved by its author.',
    resolution: 'Leave the report for an eligible reviewer.'
  },
  DAILY_REPORT_APPROVAL_FORBIDDEN: {
    message: 'Your account cannot approve this report.',
    reason: 'Report approval requires current review authority.',
    resolution: 'Leave the report for an eligible reviewer.'
  },
  INVALID_LETTER_TEMPLATE: {
    message: 'Use named placeholders such as {full_name} and double braces for literal braces.',
    reason: 'A letter template contains an invalid placeholder.',
    resolution: 'Correct the template and save it again.'
  },
  HR_CASE_REVIEW_STALE: {
    message: 'The case changed since review. Review it again.',
    reason: 'The saved case has a newer revision.',
    resolution: 'Reopen the case and review the current state.'
  },
  INSUFFICIENT_STOCK: {
    message: 'Insufficient stock for this movement.',
    reason: 'The requested quantity exceeds the available stock.',
    resolution: 'Check the unreserved quantity before retrying.'
  }
};

const unavailable: ErrorGuidance = {
  message: 'This page or record is unavailable.',
  reason: 'It may no longer be available under your current access.',
  resolution: 'Return to the register and check the records you can open.'
};

const fieldMessages: Record<string, string> = {
  PROJECT_DATE_ORDER: 'End date must be on or after the start date.',
  PROJECT_MILESTONE_DUPLICATE: 'Milestone names must be unique.',
  BOQ_DUPLICATE_ITEM_CODE: 'BOQ item codes must be unique.',
  BOQ_UNKNOWN_MILESTONE: 'Select a milestone included in this project.',
  BOQ_AMOUNT_TOO_LARGE: 'The planned amount is too large.',
  PROJECT_TASK_INVALID_MILESTONE: 'Milestone does not belong to this project.',
  PROJECT_TASK_INVALID_DEPENDENCY: 'Dependency task does not belong to this project.',
  PROJECT_TASK_DEPENDENCY_CYCLE: 'The dependency would create a cycle.'
};

const validationMessages: Record<string, string> = {
  missing: 'This field is required.',
  greater_than: 'Enter a value above the minimum.',
  greater_than_equal: 'Enter a value at or above the minimum.',
  less_than: 'Enter a value below the maximum.',
  less_than_equal: 'Enter a value at or below the maximum.',
  string_too_short: 'Enter more characters.',
  string_too_long: 'Shorten this value.',
  decimal_parsing: 'Enter a valid decimal amount.',
  date_from_datetime_parsing: 'Enter a valid date.',
  date_parsing: 'Enter a valid date.',
  uuid_parsing: 'Select a valid record.'
};

const legacyMessages = new Set([
  'Must be positive',
  'Payment exceeds the outstanding balance.',
  'This employee already has an overlapping allocation.',
  'The profile changed after you opened it. Reload the latest details before saving.',
  'The birth date cannot be in the future.',
  'This benefit overlaps existing coverage.',
  'The request exceeds the remaining coverage ceiling.',
  'The external amount and currency must match the payable.',
  'The payroll policy changed or its review version is missing. Open it again.',
  'Time or leave changed after calculation. Resolve outstanding records and prepare a new run if the reviewed inputs changed.',
  'The payment exceeds the outstanding amount.',
  'The historical dates must be within the approved range and match its units.',
  'Review attendance, pending corrections and overtime before locking.'
]);

const legacyMessageCodes = new Set([
  'APP_ERROR', 'REVISION_CONFLICT', 'BENEFIT_CEILING_EXCEEDED',
  'PAYROLL_EXAMPLE_MISMATCH', 'PAYROLL_POLICY_REVIEW_STALE', 'PAYROLL_SOURCES_CHANGED'
]);

const consumptionMessages: Record<string, string> = {
  item_not_found: 'inventory item could not be matched.',
  item_ambiguous: 'inventory item name or code matches multiple items.',
  item_not_consumable: 'item is inactive or is not consumable.',
  unit_mismatch: 'unit does not match the inventory item.',
  quantity_invalid: 'quantity must be greater than zero.',
  project_stock_missing: 'no active stock is recorded at this project.',
  insufficient_project_stock: 'available project stock is insufficient.'
};

function safeLegacyMessage(detail: unknown): string | undefined {
  if (typeof detail !== 'string') return undefined;
  if (legacyMessages.has(detail)) return detail;
  const example = /^Worked example (\d{1,3}) differs from the payroll calculation\.$/.exec(detail);
  return example ? `Worked example ${example[1]} differs from the payroll calculation.` : undefined;
}

function ownValue<T>(values: Record<string, T>, key: string | null): T | undefined {
  return key && Object.prototype.hasOwnProperty.call(values, key) ? values[key] : undefined;
}

const reservedFieldSegments = new Set(['__proto__', 'constructor', 'prototype']);
const fieldName = /^[a-zA-Z_][\w-]{0,79}$/;
const fieldIndex = /^\d{1,6}$/;

function safeFieldPath(value: string): boolean {
  if (value.length > 160 || !/^[a-zA-Z_][\w-]*(?:\[\d{1,6}\]|\.[\w-]+)*$/.test(value)) {
    return false;
  }
  const segments = value.replace(/\[(\d+)\]/g, '.$1').split('.');
  return segments.length <= 16 && segments.every((segment) =>
    !reservedFieldSegments.has(segment) && (fieldName.test(segment) || fieldIndex.test(segment)));
}

const MAX_RETRY_AFTER_MS = 24 * 60 * 60 * 1000;

function retryWindow(value: unknown): Pick<NormalizedApiError, 'retryAfter' | 'retryAfterTooLong'> {
  if (typeof value !== 'string' || value.length > 40) return {};
  const header = value.trim();
  const now = Date.now();
  const delay = /^\d{1,10}$/.test(header) ? Number(header) * 1000
    : /^[A-Z][a-z]{2}, \d{2} [A-Z][a-z]{2} \d{4} \d{2}:\d{2}:\d{2} GMT$/.test(header)
      ? Date.parse(header) - now : NaN;
  if (!Number.isFinite(delay)) return {};
  if (delay > MAX_RETRY_AFTER_MS) return { retryAfterTooLong: true };
  return { retryAfter: now + Math.max(0, delay) };
}

function fieldIssue(entry: unknown, code: string | null): ApiFieldIssue[] {
  if (entry === null || typeof entry !== 'object') return [];
  if ('loc' in entry && Array.isArray(entry.loc) &&
      'msg' in entry && typeof entry.msg === 'string' && entry.msg.trim()) {
    if (entry.loc.length > 17) return [];
    const path: unknown[] = [...entry.loc];
    if (typeof path[0] === 'string' && ['body', 'query', 'path', 'header'].includes(path[0])) path.shift();
    if (!path.every((part) => typeof part === 'number'
      ? Number.isSafeInteger(part) && part >= 0 && part <= 999999
      : typeof part === 'string' && fieldName.test(part))) return [];
    const field = path.join('.');
    if (field && !safeFieldPath(field)) return [];
    const kind = 'type' in entry && typeof entry.type === 'string' ? entry.type : '';
    const message = ownValue(validationMessages, kind) ?? safeLegacyMessage(entry.msg) ?? 'Check this value.';
    return [{ field, message }];
  }
  if (!('field' in entry) || typeof entry.field !== 'string' ||
      !safeFieldPath(entry.field) || !('message' in entry) || typeof entry.message !== 'string') {
    return [];
  }
  const field = entry.field;
  if (code === 'DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED') {
    const index = /^material_consumption\[(\d{1,6})\]$/.exec(field);
    const message = ownValue(consumptionMessages, entry.message);
    return index && message ? [{ field, message: `Material line ${Number(index[1]) + 1}: ${message}` }] : [];
  }
  const message = ownValue(fieldMessages, code) ?? safeLegacyMessage(entry.message) ?? 'Check this value.';
  return [{ field, message }];
}

export function normalizeApiError(error: unknown, fallback: string): NormalizedApiError {
  const normalized: NormalizedApiError = {
    code: null, message: fallback, reason: '', resolution: '', fieldIssues: [], retryable: false
  };
  if ((error instanceof DOMException && error.name === 'AbortError') ||
      (isAxiosError(error) && error.code === 'ERR_CANCELED')) {
    return { ...normalized, message: '', cancelled: true };
  }
  if (!isAxiosError<{ detail?: unknown; error_code?: unknown; errors?: unknown }>(error)) {
    return normalized;
  }
  const data = error.response?.data;
  const responseStatus = error.response?.status;
  const status = typeof responseStatus === 'number' && Number.isInteger(responseStatus) &&
    responseStatus >= 100 && responseStatus <= 599 ? responseStatus : undefined;
  const code = typeof data?.error_code === 'string' && /^[A-Z0-9_ ]{1,80}$/.test(data.error_code)
    ? data.error_code : null;
  if (status === 404) return { ...normalized, ...unavailable, status, code };
  const entries = Array.isArray(data?.errors) ? data.errors
    : Array.isArray(data?.detail) ? data.detail : [];
  const fieldIssues = entries.slice(0, 50).flatMap((entry) => fieldIssue(entry, code));
  const known = ownValue(guidance, code);
  const fallbackGuidance = status === 401 ? guidance.AUTH_REQUIRED
    : status === 403 ? guidance.PERMISSION_DENIED
    : status === 409 ? {
        ...normalized,
        reason: 'The current record or its state may have changed.',
        resolution: 'Refresh the saved record and review it before retrying.'
      }
    : status === 422 ? guidance.VALIDATION_ERROR
    : status === 429 ? guidance.RATE_LIMITED
    : status !== undefined && status >= 500 ? guidance.INTERNAL_SERVER_ERROR
    : !error.response || status === 408 ? {
        ...normalized,
        reason: status === 408 ? 'The request timed out.' : 'No response was received from the portal.',
        resolution: 'Check your connection. Refresh to confirm any save before you retry.'
      } : normalized;

  const allowedMessage = (!code || legacyMessageCodes.has(code)) ? safeLegacyMessage(data?.detail) : undefined;
  const mappedFieldMessage = ownValue(fieldMessages, code);
  const message = code === 'DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED' && fieldIssues.length
    ? fieldIssues.map((issue) => issue.message).join(' ')
    : (known?.message ?? mappedFieldMessage ?? allowedMessage ?? fallbackGuidance.message);
  return {
    ...(known ?? fallbackGuidance),
    code,
    message,
    fieldIssues,
    status,
    ...(status === 429 || status === 503 ? retryWindow(error.response?.headers?.['retry-after']) : {}),
    retryable: !error.response || status === 408 || status === 429 || (status !== undefined && status >= 500)
  };
}

export function formatApiError(error: unknown, fallback: string): string {
  const result = normalizeApiError(error, fallback);
  if (result.code === 'DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED') return result.message;
  return result.fieldIssues.length
    ? result.fieldIssues.map(({ field, message }) => field ? `${field}: ${message}` : message).join(' ')
    : result.message;
}

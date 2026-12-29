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
  requestId?: string;
  supportReference?: string;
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
  DAILY_REPORT_REVISION_REQUIRED: {
    message: 'The report was not saved.',
    reason: 'The server needs the revision currently saved for this report.',
    resolution: 'Reload the report and save your changes from the current version.'
  },
  DAILY_REPORT_APPROVED_LOCKED: {
    message: 'The approved report was not changed.',
    reason: 'Approved reports are locked.',
    resolution: 'Contact the report owner or an authorized director if a correction is needed.'
  },
  DAILY_REPORT_SUBMITTED_LOCKED: {
    message: 'The submitted report was not changed.',
    reason: 'Submitted reports are locked while they are under review.',
    resolution: 'Ask an eligible reviewer to return the report for correction.'
  },
  DAILY_REPORT_LOCKED: {
    message: 'The report was not submitted.',
    reason: 'Only draft or returned reports can be submitted.',
    resolution: 'Refresh the report and check its current status.'
  },
  DAILY_REPORT_NOT_SUBMITTED: {
    message: 'The report decision was not recorded.',
    reason: 'Only a currently submitted report can be approved or rejected.',
    resolution: 'Refresh the report list and review its current status.'
  },
  DAILY_REPORT_TARGET_CONFIRMATION_REQUIRED: {
    message: 'The report was not approved.',
    reason: 'The required target coverage confirmation was not recorded.',
    resolution: 'Confirm the report target was covered, then submit the approval again.'
  },
  DAILY_REPORT_REJECTION_REASON_REQUIRED: {
    message: 'The report was not rejected.',
    reason: 'A reason is required for this decision.',
    resolution: 'Enter the reason in the report review form and submit again.'
  },
  DAILY_REPORT_NUMBER_CONFLICT: {
    message: 'The report was not saved.',
    reason: 'A report already uses the number assigned for this project and date.',
    resolution: 'Refresh the report register and contact support if the duplicate remains.'
  },
  DAILY_REPORT_LATE_REASON_REQUIRED: {
    message: 'The report was not saved.',
    reason: 'This report is dated before today, so it needs a reason for being late.',
    resolution: 'Fill in "Why is this report late?" under the report date, then save or submit again.'
  },
  DAILY_REPORT_PAST_DATE_UNSUPPORTED: {
    message: 'The report was not saved.',
    reason: 'Daily reports can only be dated today or later.',
    resolution: 'Change the report date to today. To record an earlier day, ask your project manager how it should be logged.'
  },
  DAILY_REPORT_ENGINEER_REQUIRED: {
    message: 'The report was not saved.',
    reason: 'This account cannot author official daily reports.',
    resolution: 'Use the report workflow available to your role or contact a project director.'
  },
  DAILY_REPORT_FORBIDDEN: {
    message: 'The report was not opened.',
    reason: 'Your current report access does not allow this request.',
    resolution: 'Return to reports you can access or contact the project owner.'
  },
  DAILY_REPORT_OVERRIDE_FORBIDDEN: {
    message: 'The report override was not applied.',
    reason: 'Overrides are not available under the current role policy.',
    resolution: 'Use the normal review workflow or contact an authorized director.'
  },
  DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED: {
    message: 'Report approval was not recorded.',
    reason: 'One or more material lines could not be matched to the catalogue or available project stock.',
    resolution: 'Ask the report author to correct the listed lines and resubmit. For a catalogue or stock issue, contact the catalogue manager or inventory team.'
  },
  INVALID_SUPERVISOR_UPDATE_REFERENCE: {
    message: 'The report was not saved.',
    reason: 'A linked supervisor update reference is invalid.',
    resolution: 'Remove the unavailable update and select a current update from this project.'
  },
  SUPERVISOR_UPDATE_PROJECT_MISMATCH: {
    message: 'The report was not saved.',
    reason: 'A selected supervisor update belongs to another project.',
    resolution: 'Select updates from the report’s project only.'
  },
  SUPERVISOR_UPDATE_ALREADY_VERIFIED: {
    message: 'The report was not saved.',
    reason: 'This update is already retained on another report.',
    resolution: 'Choose the latest eligible update that is not already linked.'
  },
  SUPERVISOR_CORRECTION_REPORT_LINK_FORBIDDEN: {
    message: 'The report was not saved.',
    reason: 'Only the latest confirmed correction in an unlinked progress chain can be selected.',
    resolution: 'Refresh supervisor updates and select the latest eligible correction.'
  },
  SUPERVISOR_UPDATE_VERIFICATION_LOCKED: {
    message: 'The report was not changed.',
    reason: 'Verified supervisor evidence and its project are locked on this report.',
    resolution: 'Keep the verified evidence linked or contact the report owner.'
  },
  SUPERVISOR_UPDATE_LOCKED: {
    message: 'The supervisor update was not changed.',
    reason: 'This update is locked in its current workflow state.',
    resolution: 'Refresh the update and use an available action.'
  },
  SUPERVISOR_UPDATE_EXISTS: {
    message: 'A second site update was not created.',
    reason: 'An update already exists for this project and reporting date.',
    resolution: 'Open the existing update or use the recovery choices on this page. Your current entries and selected evidence are kept; do not change the date unless it accurately reflects the work.'
  },
  PREVIOUS_DATE_UPDATE_UNSUPPORTED: {
    message: 'The site update was not saved.',
    reason: 'Its reporting date is earlier than the server-supported period.',
    resolution: 'No draft date or evidence was changed. Contact Operations about legitimate late completion; do not change the date unless it accurately reflects the work.'
  },
  SUPERVISOR_UPDATE_FORBIDDEN: {
    message: 'The supervisor update was not opened.',
    reason: 'Your current project or review access does not allow this request.',
    resolution: 'Return to updates available to your account or contact the project owner.'
  },
  SUPERVISOR_EVIDENCE_PROJECT_LOCKED: {
    message: 'The supervisor evidence was not changed.',
    reason: 'The project is locked for this evidence action.',
    resolution: 'Refresh the project and check its current status.'
  },
  SUPERVISOR_REVIEW_STAGE_INVALID: {
    message: 'The review was not recorded.',
    reason: 'This review stage is not currently available.',
    resolution: 'Refresh the update and continue with the active review stage.'
  },
  SITE_UPDATE_REVISION_CONFLICT: {
    message: 'The supervisor update changed.',
    reason: 'A newer revision was saved while it was open.',
    resolution: 'Reload the update and review the current details before deciding.'
  },
  SUBMISSION_REVISION_CONFLICT: {
    message: 'The action was not recorded because this submission changed since you opened it.',
    reason: 'The submitted revision no longer matches the version open in this page.',
    resolution: 'Refresh the submission and review its current details before continuing.'
  },
  APPROVAL_FINAL: {
    message: 'The decision was not recorded.',
    reason: 'This approval already has a final outcome.',
    resolution: 'Refresh the inbox to see the recorded outcome.'
  },
  APPROVAL_FORBIDDEN: {
    message: 'The approval action was not recorded.',
    reason: 'Your account is not the eligible reviewer for this step.',
    resolution: 'Leave the item for its assigned reviewer or contact the workflow owner.'
  },
  APPROVAL_REQUIRES_OWNING_WORKFLOW: {
    message: 'The approval action was not recorded.',
    reason: 'This record must be decided in its own workflow.',
    resolution: 'Open the owning report or document workflow and use its review action.'
  },
  APPROVAL_ALREADY_OPEN: {
    message: 'A second approval was not created.',
    reason: 'An approval workflow is already open for this request.',
    resolution: 'Refresh the approval inbox and continue with the existing workflow.'
  },
  APPROVAL_ALREADY_PENDING: {
    message: 'A second approval was not created.',
    reason: 'This request already has a pending approval.',
    resolution: 'Refresh the approval inbox and open the pending review.'
  },
  APPROVER_NOT_CONFIGURED: {
    message: 'The approval was not submitted.',
    reason: 'No active eligible reviewer is configured for this step.',
    resolution: 'Contact the workflow owner to restore the approved reviewer assignment.'
  },
  REQUEST_STATUS_INVALID: {
    message: 'The request action was not recorded.',
    reason: 'The requested action is not available in this workflow state or review stage.',
    resolution: 'Refresh the request and use an action shown for its current stage.'
  },
  REJECTION_REASON_REQUIRED: {
    message: 'The rejection was not recorded.',
    reason: 'A reason is required for this decision.',
    resolution: 'Enter a reason and submit the decision again.'
  },
  INVALID_BOX: {
    message: 'The approval list was not opened.',
    reason: 'The selected approval box is not recognized.',
    resolution: 'Choose an available approval view.'
  },
  APPROVAL_STATUS_FILTER_CONFLICT: {
    message: 'The approval list was not loaded.',
    reason: 'The requested status filter is not compatible with this view.',
    resolution: 'Choose a status filter available in this approval box.'
  },
  APPROVAL_TYPE_FORBIDDEN: {
    message: 'The approval was not created.',
    reason: 'This approval type is not available through this action.',
    resolution: 'Start the request in its owning workflow.'
  },
  DELEGATION_TO_SELF_FORBIDDEN: {
    message: 'The approval was not delegated.',
    reason: 'An approver cannot delegate a request to themselves.',
    resolution: 'Choose an eligible independent reviewer.'
  },
  DELEGATION_TO_SUBMITTER_FORBIDDEN: {
    message: 'The approval was not delegated.',
    reason: 'The request creator or submitter cannot approve their own request.',
    resolution: 'Choose an eligible independent reviewer.'
  },
  DELEGATION_ROLE_FORBIDDEN: {
    message: 'The approval was not delegated.',
    reason: 'The selected person is not eligible for this approval step.',
    resolution: 'Choose a reviewer with the required role who is independent of earlier decisions.'
  },
  DELEGATION_PROJECT_FORBIDDEN: {
    message: 'The approval was not delegated.',
    reason: 'The selected reviewer is not eligible for this project.',
    resolution: 'Choose an authorized reviewer assigned to the project.'
  },
  WORKER_IMPORT_INVALID_ROW: {
    message: 'Check the worker workbook.',
    reason: 'A worker row is missing required information or contains invalid values.',
    resolution: 'Correct the workbook and validate it again.'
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
  PROJECT_CONFLICT: {
    message: 'The project or BOQ item was not saved.',
    reason: 'Its project code or BOQ item code conflicts with an existing record.',
    resolution: 'Check the current register and use an unused code.'
  },
  PROJECT_MEMBER_EXISTS: {
    message: 'The team member was not added.',
    reason: 'This person already has active access to the project.',
    resolution: 'Refresh the team list and confirm the existing assignment.'
  },
  PROJECT_MEMBER_NOT_FOUND: {
    message: 'The team change was not applied.',
    reason: 'This membership is no longer active or available.',
    resolution: 'Refresh the team list and review the current assignments.'
  },
  USER_INACTIVE: {
    message: 'The account action was not completed.',
    reason: 'Inactive accounts cannot be assigned to projects or receive recovery codes.',
    resolution: 'Ask an authorized administrator to review the account before continuing.'
  },
  INVENTORY_ITEM_CODE_CONFLICT: {
    message: 'The inventory item was not saved.',
    reason: 'Another active catalogue item already uses this code.',
    resolution: 'Choose an unused item code and save again.'
  },
  ITEM_CODE_REQUIRED: {
    message: 'The inventory item was not saved.',
    reason: 'This item type requires a material code.',
    resolution: 'Enter a unique code and save again.'
  },
  INVENTORY_ITEM_IN_USE: {
    message: 'The catalogue change was not applied.',
    reason: 'This item has inventory history or activity that must be retained.',
    resolution: 'Keep the historical item and deactivate it if it should no longer be selected.'
  },
  INVENTORY_ITEM_REVISION_CONFLICT: {
    message: 'The inventory item changed.',
    reason: 'A newer catalogue revision was saved while it was open.',
    resolution: 'Refresh the item and review its current details before saving again.'
  },
  ITEM_INACTIVE: {
    message: 'The material request was not saved.',
    reason: 'The selected catalogue item is inactive.',
    resolution: 'Choose an active item or ask the catalogue manager about its status.'
  },
  REQUEST_CREATE_FORBIDDEN: {
    message: 'The material request was not created.',
    reason: 'Your current role cannot submit this request.',
    resolution: 'Use an available workflow or contact the project owner.'
  },
  REQUEST_REVISION_CONFLICT: {
    message: 'The material request changed.',
    reason: 'A newer request revision was saved while it was open.',
    resolution: 'Reload the request and review the latest details before continuing.'
  },
  REQUEST_PROJECT_INVALID: {
    message: 'The material request was not saved.',
    reason: 'A correction must remain on the request’s original project.',
    resolution: 'Restore the original project and submit the correction again.'
  },
  REQUEST_HAS_STOCK_ACTIVITY: {
    message: 'The material request was not changed.',
    reason: 'Stock has already been reserved or issued against it.',
    resolution: 'Keep the recorded stock activity and contact the inventory team if it needs review.'
  },
  REQUEST_QUANTITY_UNAVAILABLE: {
    message: 'The selected material quantity was not issued.',
    reason: 'The quantity exceeds the request line or available stock.',
    resolution: 'Refresh the request and ask inventory staff to verify the available quantity.'
  },
  REQUEST_LINE_INVALID: {
    message: 'The material request was not updated.',
    reason: 'A selected line is not part of this request.',
    resolution: 'Refresh the request and select one of its current lines.'
  },
  MATERIAL_REQUEST_AMOUNT_TOO_LARGE: {
    message: 'The material request was not saved.',
    reason: 'The request exceeds the configured submission limit.',
    resolution: 'Review the request with its authorized approver before submitting again.'
  },
  MATERIAL_APPROVALS_REQUIRED: {
    message: 'The material request was not processed.',
    reason: 'Not every required reviewer has recorded a decision for this submission.',
    resolution: 'Refresh the approval stages and wait for the remaining eligible reviewers.'
  },
  MATERIAL_REQUEST_WORKFLOW_REQUIRED: {
    message: 'The stock action was not recorded.',
    reason: 'This request must use its approved material workflow.',
    resolution: 'Open the material request and follow its current approval and fulfillment actions.'
  },
  TRANSFER_SAME_LOCATION: {
    message: 'The transfer was not created.',
    reason: 'The source and destination are the same location.',
    resolution: 'Choose a different destination location.'
  },
  IMPORT_FILE_TOO_LARGE: {
    message: 'The import was not processed.',
    reason: 'The file or row count exceeds the import limit.',
    resolution: 'Use a smaller file or split the import into supported batches.'
  },
  IMPORT_INVALID_CSV: {
    message: 'The import was not processed.',
    reason: 'The CSV file is not valid UTF-8 CSV data.',
    resolution: 'Export a well-formed CSV using the selected template and upload it again.'
  },
  IMPORT_INVALID_XLSX: {
    message: 'The import was not processed.',
    reason: 'The spreadsheet could not be read as a valid workbook.',
    resolution: 'Save a well-formed XLSX workbook from the selected template and upload it again.'
  },
  IMPORT_SHEET_NOT_FOUND: {
    message: 'The import was not processed.',
    reason: 'The workbook has no readable worksheet.',
    resolution: 'Add the template worksheet and upload the workbook again.'
  },
  IMPORT_SHARED_STRING_INVALID: {
    message: 'The import was not processed.',
    reason: 'The workbook contains a cell reference the importer cannot read.',
    resolution: 'Open and resave the workbook with a spreadsheet application, then upload it again.'
  },
  IMPORT_BATCH_NOT_ELIGIBLE: {
    message: 'The import batch was not run.',
    reason: 'The batch is no longer in a state that can be processed.',
    resolution: 'Refresh the import list and review the batch status.'
  },
  IMPORT_REPLAY_CONFLICT: {
    message: 'The import was not repeated.',
    reason: 'This request key was already used for a different file or template.',
    resolution: 'Review the import history and start a new import for the corrected file.'
  },
  IMPORT_SCOPE_FORBIDDEN: {
    message: 'The import was not processed.',
    reason: 'This import type is restricted to an authorized company-level role.',
    resolution: 'Use an import type available to your role or contact an authorized director.'
  },
  IMPORT_ACTOR_ACCESS_REVOKED: {
    message: 'The import was not processed.',
    reason: 'Your import access changed while the batch was being prepared.',
    resolution: 'Refresh your session and confirm your current access before starting another import.'
  },
  IMPORT_ACTOR_UNAVAILABLE: {
    message: 'The queued import was not processed.',
    reason: 'The account that submitted it is no longer active.',
    resolution: 'Ask an authorized administrator to confirm the account before starting another import.'
  },
  IMPORT_PAYLOAD_UNAVAILABLE: {
    message: 'The queued import was not processed.',
    reason: 'The protected upload could not be read for processing.',
    resolution: 'Contact support with the batch reference before starting another import.'
  },
  IMPORT_PAYLOAD_CHECKSUM_MISMATCH: {
    message: 'The queued import was not processed.',
    reason: 'The saved upload did not pass its integrity check.',
    resolution: 'Contact support with the batch reference before starting another import.'
  },
  IMPORT_EXECUTION_FAILED: {
    message: 'The queued import did not complete.',
    reason: 'The processing service could not finish this batch.',
    resolution: 'Check the batch status and contact support with its reference before retrying.'
  },
  IMPORT_UNKNOWN: {
    message: 'The import was not processed.',
    reason: 'The selected template is not available.',
    resolution: 'Choose a template shown in the import page.'
  },
  USER_ROLE_ASSIGNMENT_FORBIDDEN: {
    message: 'The user import was not completed.',
    reason: 'Your role cannot assign one or more requested roles.',
    resolution: 'Correct the role assignments or ask an authorized administrator to review them.'
  },
  UPLOAD_BATCH_TOO_LARGE: {
    message: 'The files were not uploaded.',
    reason: 'A batch can contain at most 100 files and 60 MiB in total.',
    resolution: 'Upload a smaller group of files.'
  },
  FILE_TOO_LARGE: {
    message: 'The file was not uploaded.',
    reason: 'The file exceeds this upload’s size limit.',
    resolution: 'Choose a smaller file.'
  },
  FILE_STORAGE_UNAVAILABLE: {
    message: 'The file request did not complete.',
    reason: 'File storage is temporarily unavailable.',
    resolution: 'Check the record and contact support if the problem continues; verify its state before retrying.'
  },
  BLOCKED_FILE_TYPE: {
    message: 'The file was not uploaded.',
    reason: 'This file extension is blocked.',
    resolution: 'Choose a supported evidence file.'
  },
  UNSUPPORTED_PHOTO_TYPE: {
    message: 'The photo was not uploaded.',
    reason: 'This image format is not supported for photos.',
    resolution: 'Choose a supported photo file whose contents match its file type.'
  },
  UNSUPPORTED_ATTACHMENT_TYPE: {
    message: 'The attachment was not uploaded.',
    reason: 'This format is not supported for attachments.',
    resolution: 'Choose a PDF, JPEG, or PNG file.'
  },
  UNSUPPORTED_FILE_TYPE: {
    message: 'The file was not uploaded.',
    reason: 'The file contents do not match a supported format.',
    resolution: 'Choose a valid file in a supported format.'
  },
  INVALID_IMAGE: {
    message: 'The photo was not uploaded.',
    reason: 'The image data could not be read.',
    resolution: 'Open the image and export a new JPEG or PNG copy before uploading.'
  },
  PHOTO_UPLOAD_LOCKED: {
    message: 'The file was not uploaded.',
    reason: 'Evidence can only be added to an editable draft.',
    resolution: 'Refresh the report and check its current status.'
  },
  REPORT_PHOTO_LIMIT_REACHED: {
    message: 'The photo was not uploaded.',
    reason: 'This report already has the maximum five active photos.',
    resolution: 'Keep the existing photos or ask an authorized reviewer to remove an eligible one.'
  },
  PHOTO_SAVE_FAILED: {
    message: 'The file was not confirmed as uploaded.',
    reason: 'The storage service could not finish saving it.',
    resolution: 'Keep the local file and check the report before explicitly retrying.'
  },
  INVALID_FILE_KIND: {
    message: 'The file was not uploaded.',
    reason: 'The selected evidence kind is not supported.',
    resolution: 'Choose Photo or Attachment using the record’s upload control.'
  },
  INVALID_ENTITY_TYPE: {
    message: 'The file was not uploaded.',
    reason: 'This record type does not accept evidence uploads.',
    resolution: 'Open the file control on a supported record.'
  },
  ENTITY_ID_REQUIRED: {
    message: 'The file list was not loaded.',
    reason: 'Recent files must be requested for a specific record.',
    resolution: 'Open the record before viewing its files.'
  },
  INVALID_VERSIONED_UPLOAD: {
    message: 'The file was not uploaded.',
    reason: 'This upload requires a single versioned report file and an upload key.',
    resolution: 'Reopen the report and add the file using its current upload control.'
  },
  IDEMPOTENCY_KEY_TOO_LARGE: {
    message: 'The files were not uploaded.',
    reason: 'The upload key exceeds the supported length.',
    resolution: 'Start a new upload from the portal and check the saved attachments before retrying.'
  },
  UPLOAD_REPLAY_UNAVAILABLE: {
    message: 'The upload result could not be confirmed.',
    reason: 'The earlier upload receipt is not currently available.',
    resolution: 'Check the record’s files before explicitly retrying with the same selected content.'
  },
  EVIDENCE_CLASSIFICATION_INVALID: {
    message: 'The evidence classification was not saved.',
    reason: 'The selected classification is not available for this record.',
    resolution: 'Refresh the record and choose an available classification.'
  },
  EVIDENCE_CLASSIFICATION_CONFLICT: {
    message: 'The evidence classification was not changed.',
    reason: 'The file’s classification changed while it was open.',
    resolution: 'Refresh the file details and review its current classification.'
  },
  PHOTO_OWNER_FORBIDDEN: {
    message: 'The file was not uploaded.',
    reason: 'This record type does not accept evidence uploads.',
    resolution: 'Open an eligible record and use its evidence controls.'
  },
  SELF_APPROVAL_BLOCKED: {
    message: 'The request was not approved.',
    reason: 'The requester or subject cannot approve their own request.',
    resolution: 'Leave the request for an independent authorized reviewer.'
  },
  HR_ACCOUNT_IDENTITY_MISMATCH: {
    message: 'The account was not linked to the employee.',
    reason: 'The verified work email does not match an active portal account.',
    resolution: 'Confirm the employee’s verified work email and use the matching active account.'
  },
  EMPLOYEE_PROFILE_NOT_LINKED: {
    message: 'My HR could not load your employee profile.',
    reason: 'No active employee profile is linked to this account.',
    resolution: 'Submit an HR access request or ask HR to confirm the account link.'
  },
  EMPLOYEE_ALREADY_LINKED: {
    message: 'The account was not linked.',
    reason: 'The employee already has a different portal account linked.',
    resolution: 'Review the existing link through the approved HR access workflow.'
  },
  USER_ALREADY_LINKED: {
    message: 'The access request was not fulfilled.',
    reason: 'The account is already linked to another employee.',
    resolution: 'Review the current account link through the approved HR access workflow.'
  },
  NO_LINKED_USER: {
    message: 'The access request was not fulfilled.',
    reason: 'This account action requires a linked portal user.',
    resolution: 'Complete the approved account-linking step before fulfilling this request.'
  },
  INVALID_ACCESS_ACTION: {
    message: 'The access request was not fulfilled.',
    reason: 'This request type cannot use the selected account action.',
    resolution: 'Refresh the request and use the action available for its type.'
  },
  HR_SERVICE_REQUEST_CONFLICT: {
    message: 'The HR request was not changed.',
    reason: 'A newer request revision or workflow state was saved.',
    resolution: 'Refresh the request and review the current owner and status before continuing.'
  },
  HR_SERVICE_REQUEST_ASSIGNED_ELSEWHERE: {
    message: 'The HR decision was not recorded.',
    reason: 'Another HR user currently owns this action.',
    resolution: 'Ask the assigned HR user to act or use the existing reassignment workflow.'
  },
  INVALID_STATE: {
    message: 'The request action was not completed.',
    reason: 'This action is unavailable in the request’s current state.',
    resolution: 'Refresh the request and use an action currently shown for it.'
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
  EMPLOYEE_NOT_ELIGIBLE_FOR_PROJECT: {
    message: 'The assignment was not added.',
    reason: 'This employee is not eligible for the selected project assignment.',
    resolution: 'Check the employee’s current eligibility and choose an available assignment.'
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

const safeWorkflowNotFound = new Set([
  'IMPORT_UNKNOWN',
  'PROJECT_MEMBER_NOT_FOUND',
  'EMPLOYEE_PROFILE_NOT_LINKED'
]);

const fieldMessages: Record<string, string> = {
  HEADCOUNT_LIMIT_EXCEEDED: 'The position is full. Check the authorized headcount before retrying.',
  DUPLICATE_PASSPORT: 'This passport and issuing country are already registered.',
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
  item_not_found: 'does not match an inventory catalogue item.',
  item_ambiguous: 'matches more than one inventory item.',
  item_not_consumable: 'is inactive or cannot be consumed.',
  unit_mismatch: 'uses a different unit than the inventory catalogue.',
  quantity_invalid: 'quantity must be greater than zero.',
  project_stock_missing: 'has no active stock recorded for this project.',
  insufficient_project_stock: 'exceeds the available project stock.'
};

const materialCatalogueFailures = new Set(['item_not_found', 'item_ambiguous', 'item_not_consumable', 'unit_mismatch']);
const materialStockFailures = new Set(['project_stock_missing', 'insufficient_project_stock']);

function materialFailureDetails(entries: unknown[]): ErrorGuidance | undefined {
  const codes = entries.flatMap((entry) => {
    if (entry === null || typeof entry !== 'object' || !('message' in entry) ||
        typeof entry.message !== 'string' || !ownValue(consumptionMessages, entry.message)) return [];
    return [entry.message];
  });
  if (!codes.length) return undefined;
  const needsCatalogue = codes.some((code) => materialCatalogueFailures.has(code));
  const needsStock = codes.some((code) => materialStockFailures.has(code));
  const resolution = [
    needsCatalogue ? 'Use the exact catalogue item and unit, or ask the catalogue manager to correct the item.' : '',
    needsStock ? 'Ask the inventory team to check active stock for this project.' : '',
    'Then ask the report author to correct the material lines and resubmit.'
  ].filter(Boolean).join(' ');
  return {
    message: 'Report approval was not recorded.',
    reason: 'One or more submitted material lines could not be matched to the catalogue or available project stock.',
    resolution
  };
}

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

const safeRequestIdPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function responseRequestId(error: unknown): string | undefined {
  if (!isAxiosError(error)) return undefined;
  const headers = error.response?.headers;
  const value = typeof headers?.get === 'function'
    ? headers.get('x-request-id')
    : headers?.['x-request-id'];
  return typeof value === 'string' && safeRequestIdPattern.test(value.trim())
    ? value.trim()
    : undefined;
}

function safeSupervisorDateFieldMessage(value: unknown): string | undefined {
  if (typeof value !== 'string' || value.length > 500) return undefined;
  const match = /^The site update date is earlier than the permitted reporting period\. The server business date is (\d{4}-\d{2}-\d{2}); the earliest permitted date is (\d{4}-\d{2}-\d{2}) in ([A-Za-z0-9_+/-]{1,64})\. No draft date or evidence was changed\. If this is a legitimate late completion, contact Operations\. Do not change the date unless it accurately reflects the work\.$/.exec(value);
  if (!match) return undefined;
  const [, businessDate, earliestDate, timeZone] = match;
  const validDate = (date: string) => {
    const instant = new Date(`${date}T00:00:00.000Z`);
    return Number.isFinite(instant.getTime()) && instant.toISOString().slice(0, 10) === date;
  };
  if (!validDate(businessDate) || !validDate(earliestDate)) return undefined;
  try {
    new Intl.DateTimeFormat('en', { timeZone });
  } catch {
    return undefined;
  }
  return `Server business date: ${businessDate}. Earliest permitted reporting date: ${earliestDate} (${timeZone}). No draft date or evidence was changed. Contact Operations about legitimate late completion; do not change the date unless it accurately reflects the work.`;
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
  if (code === 'WORKER_IMPORT_INVALID_ROW') {
    const match = /^row\[(\d{1,3})\](?:\.(\w+))?$/.exec(field);
    if (!match) return [];
    const [, row, column] = match;
    const message = column === 'category_code'
      ? 'Use an active code from Worker categories.'
      : column === 'columns' ? 'Use the downloaded template headings.' : 'Check this value.';
    return [{ field: column ? `Row ${row}, ${column}` : `Row ${row}`, message }];
  }
  if (code === 'PREVIOUS_DATE_UPDATE_UNSUPPORTED' && field === 'update_date') {
    return [{
      field,
      message: safeSupervisorDateFieldMessage(entry.message) ??
        'The reporting date is outside the permitted period. Check the server date guidance before saving.'
    }];
  }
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
  const requestId = responseRequestId(error);
  if (status === 404 && !safeWorkflowNotFound.has(code ?? '')) return {
    ...normalized,
    ...unavailable,
    status,
    code,
    ...(requestId ? { requestId, supportReference: requestId } : {})
  };
  const entries = Array.isArray(data?.errors) ? data.errors
    : Array.isArray(data?.detail) ? data.detail : [];
  const fieldIssues = entries.slice(0, 50).flatMap((entry) => fieldIssue(entry, code));
  const materialGuidance = code === 'DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED'
    ? materialFailureDetails(entries)
    : undefined;
  const known = materialGuidance ?? ownValue(guidance, code);
  const allowedMessage = (!code || legacyMessageCodes.has(code)) ? safeLegacyMessage(data?.detail) : undefined;
  const mappedFieldMessage = ownValue(fieldMessages, code);
  const recognizedCause = Boolean(known || mappedFieldMessage || allowedMessage || fieldIssues.length);
  const fallbackGuidance = recognizedCause ? {
    ...normalized,
    resolution: allowedMessage
      ? 'Review the affected record or field and correct the issue before trying again.'
      : fieldIssues.length ? 'Correct the highlighted fields and submit again.' : ''
  } : status === 401 ? guidance.AUTH_REQUIRED
    : status === 403 ? guidance.PERMISSION_DENIED
    : status === 409 ? {
        ...normalized,
        message: 'The request was not completed.',
        reason: 'The server returned a conflict without a recognized cause.',
        resolution: 'Refresh the record and confirm its current state before deciding whether to retry.'
      }
    : status === 422 ? guidance.VALIDATION_ERROR
    : status === 429 ? guidance.RATE_LIMITED
    : status !== undefined && status >= 500 ? guidance.INTERNAL_SERVER_ERROR
    : !error.response || status === 408 ? {
        ...normalized,
        reason: status === 408 ? 'The request timed out.' : 'No response was received from the portal.',
        resolution: 'Check your connection. Refresh to confirm any save before you retry.'
      } : normalized;

  const message = materialGuidance
    ? [materialGuidance.message, ...fieldIssues.map((issue) => issue.message)].join(' ')
    : (known?.message ?? mappedFieldMessage ?? allowedMessage ?? fallbackGuidance.message);
  return {
    ...(known ?? fallbackGuidance),
    code,
    message,
    fieldIssues,
    status,
    ...(requestId ? { requestId } : {}),
    ...(requestId && !recognizedCause ? { supportReference: requestId } : {}),
    ...(status === 429 || status === 503 ? retryWindow(error.response?.headers?.['retry-after']) : {}),
    retryable: !error.response || status === 408 || status === 429 || (status !== undefined && status >= 500)
  };
}

export function formatApiError(error: unknown, fallback: string): string {
  const result = normalizeApiError(error, fallback);
  const message = result.code === 'DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED'
    ? result.message
    : result.fieldIssues.length
    ? result.fieldIssues.map(({ field, message }) => field ? `${field}: ${message}` : message).join(' ')
    : result.message;
  return [message, result.fieldIssues.length ? '' : result.reason, result.resolution,
    result.supportReference ? `Support reference: ${result.supportReference}.` : '']
    .filter((part, index, values) => part && values.indexOf(part) === index)
    .join(' ');
}

export type StoredApiFailure = { code?: string; status?: number; requestId?: string };

/** Rebuilds safe guidance for failures persisted by the background sync worker. */
export function formatStoredApiError(failure: StoredApiFailure, fallback: string): string {
  const code = typeof failure.code === 'string' && /^[A-Z0-9_ ]{1,80}$/.test(failure.code)
    ? failure.code
    : null;
  const status = typeof failure.status === 'number' && Number.isInteger(failure.status) &&
    failure.status >= 100 && failure.status <= 599 ? failure.status : undefined;
  const known = ownValue(guidance, code);
  const statusGuidance = status === 401 ? guidance.AUTH_REQUIRED
    : status === 403 ? guidance.PERMISSION_DENIED
    : status === 404 ? unavailable
    : status === 409 ? {
        message: 'The request was not completed.',
        reason: 'The server returned a conflict without a recognized cause.',
        resolution: 'Refresh the record and confirm its current state before deciding whether to retry.'
      }
    : status === 422 ? guidance.VALIDATION_ERROR
    : status === 429 ? guidance.RATE_LIMITED
    : status !== undefined && status >= 500 ? guidance.INTERNAL_SERVER_ERROR
    : undefined;
  const result = known ?? statusGuidance;
  const requestId = typeof failure.requestId === 'string' && safeRequestIdPattern.test(failure.requestId)
    ? failure.requestId
    : undefined;
  return [result?.message ?? fallback, result?.reason, result?.resolution,
    !known && requestId ? `Support reference: ${requestId}.` : '']
    .filter(Boolean)
    .join(' ');
}

import type { GuideEntry, HelpEntry, HelpTarget } from './types';

function tooltip(label: string, text: string): HelpEntry {
  return { kind: 'tooltip', label, text, revision: 1 };
}

export const guideLabels = {
  open: 'Guide',
  heading: 'What to do next',
  close: 'Close guide',
  dismiss: 'Dismiss tip',
  storage: 'Tip dismissals last until you leave this page when browser storage is unavailable.',
  offline: 'Connect to check which server actions are available.',
  refresh: 'Refresh this view to check which server actions are currently available.'
} as const;

export const helpTopics = {
  boq: tooltip(
    'Bill of quantities',
    'The bill of quantities lists planned work and materials, with a unit and quantity for each item.'
  ),
  milestone: tooltip('Linked milestone', 'Link the item to a project stage if it belongs to one.'),
  projectAccess: tooltip(
    'Project access',
    'Project membership controls access to its records and files.'
  ),
  reportDraft: tooltip(
    'Local and server drafts',
    'A local draft stays on this device until the portal confirms a server save.'
  ),
  pdfEvidenceCopy: tooltip(
    'PDF evidence copy',
    'Choose the available photos to include in this copy. It leaves the retained official report unchanged.'
  ),
  supervisorDraft: tooltip(
    'Site update drafts',
    'Check the save status before opening a draft on another device.'
  ),
  materialStages: tooltip(
    'Material request quantities',
    'Requested is the quantity needed. Reserved stock is set aside, and issued stock has been released.'
  ),
  approvalRevision: tooltip(
    'Submission revision',
    'The submission revision identifies which version a decision applies to.'
  ),
  billableInvoices: tooltip(
    'Billable invoices',
    'The billable total excludes draft and rejected invoices. Recorded payments are shown separately.'
  ),
  leaveRouting: tooltip(
    'Leave routing',
    'Routing determines who can review a submitted leave request. Needs rerouting or setup filters to submitted requests that require attention.'
  ),
  myLeaveBalance: tooltip(
    'Leave entitlement to date',
    'Entitlement to date shows what has accrued under the current policy. Check the available balance before planning leave.'
  ),
  payrollSnapshot: tooltip(
    'Payroll snapshot',
    'A snapshot records the calculated payroll amounts and the inputs used at calculation time.'
  ),
  quotationStatus: tooltip(
    'Quotation status',
    'The status records the client’s response. It is independent of the PDF.'
  ),
  quotationPdfPreview: tooltip(
    'Quotation PDF preview',
    'The preview compares itemized amounts with the saved quotation. Confirm it separately to keep a new PDF version.'
  ),
  quotationPdfHistory: tooltip(
    'Quotation PDF history',
    'PDF history distinguishes retained uploads from generated versions. Use a version’s actions to retrieve those exact bytes.'
  ),
  offlineNavigation: tooltip('Offline access', 'Open report drafts can stay available offline.')
} as const;

export const helpSources = {
  boq: 'schemas/projects.py:BoqItemResponse',
  milestone: 'schemas/projects.py:BoqItemResponse.milestone_id',
  projectAccess: 'services/project_service.py:revoke_member',
  reportDraft: 'DailyReportDraftStatus.tsx',
  pdfEvidenceCopy: 'services/report_pdf_evidence.py:report_evidence_document',
  supervisorDraft: 'SupervisorUpdatePage.tsx:saveDraft',
  materialStages: 'schemas/inventory.py:MaterialRequestLineResponse',
  approvalRevision: 'schemas/approvals.py:ApprovalResponse.submission_revision',
  billableInvoices: 'services/finance_service.py:budget_summary',
  leaveRouting: 'schemas/hr.py:LeaveRequestDecisionState',
  myLeaveBalance: 'schemas/hr.py:LeaveBalanceItem',
  payrollSnapshot: 'HRPayroll.tsx:readPayrollSnapshot',
  quotationStatus: 'schemas/quotations.py:QuotationStatus',
  quotationPdfPreview: 'services/quotation_service.py:preview_source,generate_pdf',
  quotationPdfHistory: 'schemas/quotations.py:QuotationAttachmentResponse',
  offlineNavigation: 'api/browserSession.ts; public/sw.js'
} as const satisfies Record<HelpId, string>;

export const guideContent = {
  projects: {
    label: 'Projects',
    steps: {
      browse: 'Search by name or code. Select a project to open it.',
      create: 'Choose New project and enter the project details and dates.',
      awaitAssignment: 'Track projects awaiting assignment in the register.'
    }
  },
  projectDetails: {
    label: 'Project details',
    steps: {
      overview: 'Check the current status in Overview and scheduled work in Timeline.',
      edit: 'Use Edit project to update the status or other available fields.',
      boq: 'Open BOQ to see planned quantities by item and milestone.',
      addBoq: 'Choose Add BOQ Item and enter a code, description, unit and quantity.',
      team: 'Use Team to see the project’s current assignments.',
      assignTeam: 'Use Assign team member to add an eligible user.',
      revokeTeam: 'Choose Remove to review the access change.',
      tasks: 'Use Timeline to manage the project’s tasks.',
      finalized: 'This project is finalized. You can review its saved records.'
    }
  },
  dailyReports: {
    label: 'Daily reports',
    steps: {
      read: 'Review each report’s recorded work, date and status.',
      readHistory: 'Expand Show workflow history to see recorded decisions.',
      history: 'Check Recent Daily Reports for the status of reports you can access.',
      chooseProject: 'Choose an eligible project before recording the day’s work.',
      start:
        'Record the date, location, completed work and next-day plan. Classify any evidence you attach.',
      draft: 'Save a draft and check its local or server status before leaving.',
      submit: 'Choose Submit report to send it for independent review.',
      edit: 'Choose Resume report to continue an editable draft or make corrections.',
      conflict: 'Review the draft conflict notice before using either recovery option.',
      queued: 'Queued evidence awaits upload. Check its status before submitting.',
      saved: 'The server has saved this draft. Check its status again after further edits.',
      reconnect: 'Keep working on the local draft and reconnect when ready to sync.'
    }
  },
  supervisorUpdate: {
    label: 'Supervisor site update',
    steps: {
      history: 'Check the status of your updates in Recent Site Updates.',
      choose: 'Choose an eligible project before recording location and progress.',
      draft: 'Save a draft and check its local or server status.',
      submit: 'Choose Submit update when progress and evidence are ready.',
      edit: 'Use Resume draft or Correct and resubmit on an update that offers that action.',
      correct: 'Choose Correct confirmed progress and enter a reason.'
    }
  },
  supervisorReview: {
    label: 'Supervisor update review',
    steps: {
      read: 'Choose a project to focus the list, then filter by status, date, or supervisor.',
      qs: 'Check quantities, areas, and photos. Verify to forward to the assigned reviewer, or give a reason to return or reject.',
      engineer: 'Review the update and any QS decision before confirming. Give a reason to return or reject.'
    }
  },
  inventory: {
    label: 'Inventory and stores',
    steps: {
      stock: 'Find stock by location under Inventory items.',
      track: 'Use Request lifecycle to track accessible requests.',
      draft: 'Save unfinished changes from the request editor.',
      correct: 'Open the correction editor under Submission and decision history.',
      resubmit: 'Review the requested changes and give a reason before resubmitting.',
      replaceRemainder: 'Use Replace unissued remainder to keep the existing issued quantities.',
      reserve: 'Open Request lines and enter the quantities before choosing Reserve selected.',
      issue: 'Enter the issued quantities in Request lines, then choose Issue selected.',
      cancel: 'Use Cancel request only if you want to close that request.'
    }
  },
  materialRequest: {
    label: 'Material request',
    steps: {
      chooseProject: 'Choose an eligible project before filling in the request.',
      enterDetails:
        'Enter a source location, required date, purpose, specification and quantity for each item.',
      submit: 'Submit when quantities and supporting information are ready.',
      resubmit: 'Check the quantities and enter a reason before resubmitting.',
      noProject: 'No eligible project is currently available in this form.'
    }
  },
  approvals: {
    label: 'Approvals',
    steps: {
      outbox: 'Track your own requests in My submitted requests.',
      reports: 'Check the work and evidence in Report approvals.',
      workflow: 'Check the current stage and expand View submission when it is available.',
      approve: 'Use Approve after reviewing the submission.',
      reject: 'Enter a reason before choosing Reject.',
      return: 'Use Return for correction and explain what needs to change.',
      delegate: 'Choose an eligible delegate and enter a reason.',
      clear: 'Change the status filter to check other stages.'
    }
  },
  finance: {
    label: 'Finance',
    steps: {
      find: 'Filter by project or status to find invoices in your scope.',
      budget: 'Compare budget, billable invoices and payments for the selected project.',
      detail: 'Open an invoice to review its recorded amounts and payment history.'
    }
  },
  hrWorkspace: {
    label: 'HR workspace',
    steps: {
      tabs: 'Use the available tabs to find workforce records.',
      directory: 'Find an employee in the directory and select their record.',
      overview: 'Use Overview to review the workforce and attendance summaries.'
    }
  },
  hrLeave: {
    label: 'Leave requests',
    steps: {
      find: 'Filter the leave queue by status or select Needs rerouting or setup.',
      review: 'Check the dates and routing before deciding an assigned request.',
      reroute: 'Check the current route before changing it.'
    }
  },
  hrOffer: {
    label: 'Recruitment offer',
    steps: {
      pending_approval: 'Review the saved draft before sending it for approval.',
      approved: 'Approve the reviewed offer before recording its issue.',
      issued: 'Mark the offer issued when it has been sent to the candidate.',
      accepted: 'Record acceptance after the candidate confirms it.',
      expired: 'Mark the offer expired if the response deadline has passed.',
      reissue: 'Reissue the offer to save a new version and keep the prior version in the record.',
      convert: 'Enter the verified employee details to start onboarding from this accepted offer.'
    }
  },
  hrOnboarding: {
    label: 'Onboarding checklist',
    steps: {
      complete: 'Add evidence before completing an outstanding onboarding task.'
    }
  },
  hrPayroll: {
    label: 'Payroll',
    steps: {
      read: 'Use a payroll run ID to open a snapshot you are authorized to review.',
      pending: 'Review the frozen inputs on the snapshot awaiting independent approval.',
      approved: 'Use the approved summary PDF for the locked snapshot.',
      published: 'Published payslips are available in each employee’s My HR view.'
    }
  },
  myHr: {
    label: 'My HR',
    steps: {
      overview: 'Use the self-service sections to find your records.',
      leave: 'Check the balances and current status of your own leave requests.',
      request: 'Choose leave dates and an available type before submitting.',
      edit: 'Use Edit leave request to revise your own draft or rejected request.',
      cancel: 'Use Cancel leave only on a request that shows that action.'
    }
  },
  quotations: {
    label: 'Quotations',
    steps: {
      find: 'Search by quotation number or client, or use the status and issued-date filters.',
      pdf: 'Use Preview PDF or Download PDF on a quotation with an attachment.',
      create: 'Use Add quotation to record an issued quotation and its current status.',
      edit: 'Use Edit on an editable record to update the client response.',
      attach: 'Use Attach PDF on an editable quotation without an attachment.',
      replace: 'Use Replace PDF on an editable record to attach its updated copy.',
      compose: 'Use Compose PDF to preview explicit items and save a new version.',
      history: 'Use PDF history to view the record summary and retained versions.'
    }
  }
} as const satisfies Record<string, GuideEntry>;

export const guideHints = {
  dailyReports: {
    id: 'first-project',
    revision: 1,
    text: 'Choose a project to start a daily report.',
    action: 'Choose project',
    target: 'dailyReportProject'
  },
  materialRequest: {
    id: 'eligible-project',
    revision: 1,
    text: 'Choose a project to start a material request.',
    action: 'Choose project',
    target: 'materialRequestProject'
  }
} as const satisfies Record<
  string,
  { id: string; revision: number; text: string; action: string; target: HelpTarget }
>;

export type HelpId = keyof typeof helpTopics;
export type GuideId = keyof typeof guideContent;
export type GuideStep<View extends GuideId> = keyof (typeof guideContent)[View]['steps'] & string;
export type GuideHintView = keyof typeof guideHints;

export const guideSources = {
  projects: 'services/project_service.py:create_project; api/v1/projects.py:list_projects',
  projectDetails: 'services/project_service.py:allowed_actions, can_manage_manual_membership',
  dailyReports: 'services/report_service.py:_can_edit_or_submit; DailyReportDraftStatus.tsx',
  supervisorUpdate: 'services/reporting_service.py:describe_updates; SupervisorUpdatePage.tsx',
  supervisorReview: 'services/reporting_service.py:describe_updates; SupervisorReviewPage.tsx',
  inventory:
    'services/inventory_service.py:material_request_actions; schemas/inventory.py:MaterialRequestAction',
  materialRequest:
    'MaterialRequestControls.tsx; services/inventory_service.py:material_request_actions',
  approvals: 'services/approval_service.py:describe_approvals',
  finance: 'services/finance_service.py:budget_summary, _deny_finance_write',
  hrWorkspace: 'HRWorkspacePage.tsx:tabs',
  hrLeave: 'services/hr_workforce_service.py:leave_request_allowed_actions',
  hrOffer: 'HRHiringPanel.tsx:OfferRecord.allowed_actions',
  hrOnboarding: 'HRHiringPanel.tsx:OnboardingCaseRecord.can_complete_tasks',
  hrPayroll: 'HRPayroll.tsx:canRead, readPayrollSnapshot',
  myHr: 'HRMePage.tsx:sectionResources, editLeave; schemas/hr.py:LeaveRequestAllowedAction',
  quotations: 'schemas/quotations.py:QuotationResponse.can_edit'
} as const satisfies Record<GuideId, string>;

// Only these steps describe reading visible records or supported device-local work.
export const offlineSteps: Partial<{ [View in GuideId]: readonly GuideStep<View>[] }> = {
  projects: ['browse'],
  projectDetails: ['overview', 'boq', 'team', 'finalized'],
  dailyReports: [
    'read',
    'readHistory',
    'history',
    'draft',
    'reconnect',
    'conflict',
    'queued',
    'saved'
  ],
  supervisorUpdate: ['history', 'draft'],
  supervisorReview: ['read'],
  inventory: ['stock', 'track'],
  approvals: ['outbox', 'reports', 'workflow', 'clear'],
  finance: ['find', 'budget', 'detail'],
  hrWorkspace: ['tabs', 'overview', 'directory'],
  hrLeave: ['find'],
  myHr: ['overview', 'leave'],
  quotations: ['find']
};

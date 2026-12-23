import { defineGuide } from '../types';

export const recordHelp = {
  approvalRevision: {
    label: 'Submission revision',
    text: 'The submission revision identifies which version a decision applies to.'
  },
  billableInvoices: {
    label: 'Billable invoices',
    text: 'The billable total excludes draft and rejected invoices. Recorded payments are shown separately.'
  },
  quotationStatus: {
    label: 'Quotation status',
    text: 'The status records the client’s response. It is independent of the PDF.'
  },
  quotationPdfPreview: {
    label: 'Quotation PDF preview',
    text: 'The preview compares itemized amounts with the saved quotation. Confirm it separately to keep a new PDF version.'
  },
  quotationPdfHistory: {
    label: 'Quotation PDF history',
    text: 'PDF history distinguishes retained uploads from generated versions. Use a version’s actions to retrieve those exact bytes.'
  },
  classification: {
    label: 'Classification',
    text: 'Classification decides who can open a file. Files stay restricted until someone other than the uploader reviews them.'
  },
  tds: {
    label: 'Technical data sheet',
    text: 'The manufacturer’s product specification, kept as evidence of what the supplier provides.'
  },
  compliance: {
    label: 'Compliance status',
    text: 'Your record of whether the supplier’s required documents have been checked.'
  }
} as const;

export const recordGuides = {
  approvals: defineGuide({
    label: 'Approvals',
    purpose: 'Decide on work sent to you, and follow requests you sent.',
    steps: {
      outbox: 'Track your own requests in My submitted requests.',
      reports: 'Check the work and evidence in Report approvals.',
      workflow: 'Check the current stage and expand View submission when it is available.',
      approve: {
        text: 'Use Approve after reviewing the submission.',
        result: 'It moves to the next stage, or completes.'
      },
      reject: { text: 'Enter a reason before choosing Reject.', result: 'The sender sees your reason.' },
      return: 'Use Return for correction and explain what needs to change.',
      delegate: 'Choose an eligible delegate and enter a reason.',
      clear: 'Change the status filter to check other stages.'
    },
    offline: ['outbox', 'reports', 'workflow', 'clear']
  }),
  finance: defineGuide({
    label: 'Finance',
    purpose: 'Compare project budgets with recorded invoices and payments.',
    steps: {
      find: 'Filter by project or status to find invoices in your scope.',
      budget: 'Compare budget, billable invoices and payments for the selected project.',
      detail: 'Open an invoice to review its recorded amounts and payment history.'
    },
    offline: ['find', 'budget', 'detail'],
    keepOpen: true
  }),
  quotations: defineGuide({
    label: 'Quotations',
    purpose: 'The register of quotations sent to clients, with their response and PDF.',
    steps: {
      find: 'Search by quotation number or client, or use the status and issued-date filters.',
      pdf: 'Use Preview PDF or Download PDF on a quotation with an attachment.',
      create: {
        text: 'Use Add quotation to record an issued quotation and its current status.',
        needs: 'the quotation number, client, issue date and amount'
      },
      edit: 'Use Edit on an editable record to update the client response.',
      attach: 'Use Attach PDF on an editable quotation without an attachment.',
      replace: 'Use Replace PDF on an editable record to attach its updated copy.',
      compose: {
        text: 'Use Compose PDF to preview explicit items and save a new version.',
        avoid: 'item totals that differ from the saved quotation amount'
      },
      history: 'Use PDF history to view the record summary and retained versions.'
    },
    offline: ['find'],
    keepOpen: true
  }),
  documents: defineGuide({
    label: 'Document library',
    purpose: 'Controlled project and company files, with every version kept.',
    steps: {
      find: 'Filter by project, type or title, then preview or download the active version.',
      upload: {
        text: 'Upload a file with a title, type and project.',
        result: 'It waits for approval and becomes the active version once approved.',
        avoid: 'uploading a revised file as a new document. Use Upload replacement instead.'
      },
      replace: 'Choose Upload replacement. The current version stays active until approval.',
      approve: {
        text: 'Open the pending version, check it, then approve it.',
        needs: 'someone other than the uploader'
      },
      classify: 'Choose Review classification and give a reason before others can open the file.'
    },
    offline: ['find']
  }),
  photos: defineGuide({
    label: 'Photos and attachments',
    purpose: 'Photos and files added to reports and site updates.',
    steps: {
      find: 'Use Media type to narrow the list, then open or download a file.',
      upload: 'Add new files from the daily report or site update they belong to.',
      remove: {
        text: 'Remove a file added to a draft by mistake.',
        avoid: 'relying on this for submitted evidence. Submitted files cannot be removed.'
      },
      classify: 'Choose Review classification and give a reason before others can open the file.'
    },
    offline: ['find']
  }),
  suppliers: defineGuide({
    label: 'Suppliers',
    purpose: 'Supplier contacts, compliance status and technical documents.',
    steps: {
      find: 'Search by name, or filter by state and compliance status.',
      add: {
        text: 'Choose New supplier and enter the company and contact details.',
        avoid: 'adding a duplicate. Search inactive suppliers first.'
      },
      edit: 'Use Edit supplier to update details or compliance status.',
      tds: 'Choose a file and use Upload TDS document to attach a technical data sheet.',
      deactivate: {
        text: 'Use Deactivate supplier when you no longer buy from them.',
        result: 'Existing records keep the supplier. New ones cannot select it.'
      }
    },
    offline: ['find']
  }),
  analytics: defineGuide({
    label: 'Analytics and exports',
    purpose: 'Progress, reporting and material figures for the projects you can access.',
    steps: {
      filter: {
        text: 'Choose a project and dates, then select Apply filters.',
        avoid: 'reading totals before applying. Figures change only after Apply filters.'
      },
      dates: 'Dates apply to reports and material movements. Progress and money totals are current.',
      export: 'Exports use the filters you applied. An empty selection gives an empty file.'
    }
  })
};

export const recordSources = {
  approvals: 'services/approval_service.py:describe_approvals',
  finance: 'services/finance_service.py:budget_summary, _deny_finance_write',
  quotations: 'schemas/quotations.py:QuotationResponse.can_edit',
  documents: 'DocumentsPage.tsx:allowed_actions',
  photos: 'PhotosPage.tsx:can_delete, canReviewClassification',
  suppliers: 'SuppliersPage.tsx:allowed_actions',
  analytics: 'AnalyticsPage.tsx:Apply filters',
  approvalRevision: 'schemas/approvals.py:ApprovalResponse.submission_revision',
  billableInvoices: 'services/finance_service.py:budget_summary',
  quotationStatus: 'schemas/quotations.py:QuotationStatus',
  quotationPdfPreview: 'services/quotation_service.py:preview_source,generate_pdf',
  quotationPdfHistory: 'schemas/quotations.py:QuotationAttachmentResponse',
  classification: 'DocumentsPage.tsx, PhotosPage.tsx:Review classification',
  tds: 'SuppliersPage.tsx:upload_tds',
  compliance: 'SuppliersPage.tsx:Compliance status'
};

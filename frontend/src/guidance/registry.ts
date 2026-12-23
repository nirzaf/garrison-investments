import { defineGuide, type HelpTarget } from './types';

// Copy for the views that load at startup. Every other view keeps its copy in ./content,
// so it downloads with the page that shows it.

export const guideLabels = {
  open: 'Guide',
  heading: 'What to do next',
  needs: 'You need:',
  result: 'Result:',
  avoid: 'Avoid:',
  close: 'Close guide',
  dismiss: 'Dismiss tip',
  storage: 'Tip dismissals last until you leave this page when browser storage is unavailable.',
  offline: 'Connect to check which server actions are available.',
  refresh: 'Refresh this view to check which server actions are currently available.'
} as const;

export const helpTopics = {
  reportDraft: {
    label: 'Local and server drafts',
    text: 'A local draft stays on this device until the portal confirms a server save.'
  },
  pdfEvidenceCopy: {
    label: 'PDF evidence copy',
    text: 'Choose the available photos to include in this copy. It leaves the retained official report unchanged.'
  },
  supervisorDraft: {
    label: 'Site update drafts',
    text: 'Check the save status before opening a draft on another device.'
  },
  offlineNavigation: {
    label: 'Offline access',
    text: 'Open report drafts can stay available offline.'
  }
} as const;

export const guideContent = {
  dashboard: defineGuide({
    label: 'Dashboard',
    purpose: 'Your work for today, taken from the records you can access.',
    steps: {
      act: 'Start with Action needed. Each item opens the task it describes.',
      numbers: 'Select a number to open the records behind it.',
      create: 'Use Quick create to start a new record.'
    },
    offline: ['act', 'numbers']
  }),
  dailyReports: defineGuide({
    label: 'Daily reports',
    purpose: 'One report for each project and day, reviewed by someone else.',
    steps: {
      read: 'Review each report’s recorded work, date and status.',
      readHistory: 'Expand Show workflow history to see recorded decisions.',
      history: 'Check Recent Daily Reports for the status of reports you can access.',
      chooseProject: 'Choose an eligible project before recording the day’s work.',
      start:
        'Record the date, location, completed work and next-day plan. Classify any evidence you attach.',
      draft: 'Save a draft and check its local or server status before leaving.',
      submit: {
        text: 'Choose Submit report to send it for independent review.',
        avoid: 'submitting while evidence is still waiting to upload'
      },
      edit: 'Choose Resume report to continue an editable draft or make corrections.',
      conflict: 'Review the draft conflict notice before using either recovery option.',
      queued: 'Queued evidence awaits upload. Check its status before submitting.',
      saved: 'The server has saved this draft. Check its status again after further edits.',
      reconnect: 'Keep working on the local draft and reconnect when ready to sync.'
    },
    offline: ['read', 'readHistory', 'history', 'draft', 'reconnect', 'conflict', 'queued', 'saved']
  }),
  supervisorUpdate: defineGuide({
    label: 'Supervisor site update',
    purpose: 'Record what your crew finished today, with photos.',
    steps: {
      history: 'Check the status of your updates in Recent Site Updates.',
      choose: 'Choose an eligible project before recording location and progress.',
      draft: 'Save a draft and check its local or server status.',
      submit: {
        text: 'Choose Submit update when progress and evidence are ready.',
        result: 'It goes for review. You can correct it if it is returned.'
      },
      edit: 'Use Resume draft or Correct and resubmit on an update that offers that action.',
      correct: 'Choose Correct confirmed progress and enter a reason.'
    },
    offline: ['history', 'draft']
  }),
  supervisorReview: defineGuide({
    label: 'Supervisor update review',
    purpose: 'Site updates from supervisors, with quantities, areas and photos.',
    steps: {
      read: 'Choose a project to focus the list, then filter by status, date, or supervisor.',
      qs: 'Check quantities, areas, and photos. Verify to forward to the assigned reviewer, or give a reason to return or reject.',
      engineer:
        'Review the update and any QS decision before confirming. Give a reason to return or reject.'
    },
    offline: ['read']
  })
};

export const registrySources = {
  dashboard: 'DashboardPage.tsx; MyWorkPanel.tsx',
  dailyReports: 'services/report_service.py:_can_edit_or_submit; DailyReportDraftStatus.tsx',
  supervisorUpdate: 'services/reporting_service.py:describe_updates; SupervisorUpdatePage.tsx',
  supervisorReview: 'services/reporting_service.py:describe_updates; SupervisorReviewPage.tsx',
  reportDraft: 'DailyReportDraftStatus.tsx',
  pdfEvidenceCopy: 'services/report_pdf_evidence.py:report_evidence_document',
  supervisorDraft: 'SupervisorUpdatePage.tsx:saveDraft',
  offlineNavigation: 'api/browserSession.ts; public/sw.js'
};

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

export type GuideHintView = keyof typeof guideHints;

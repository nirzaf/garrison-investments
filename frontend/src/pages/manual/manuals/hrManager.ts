import type { Manual } from './common';

export const hrManagerManual: Manual = {
  roleKey: 'hr_manager',
  roleLabel: 'HR Manager',
  tagline: 'Maintain the workforce register and review HR decisions.',
  overview:
    'Open HR & Workforce to manage employee records, review submitted changes, and track onboarding, time, leave, and separation.',
  permissions: [
    'Review and activate employee drafts and update protected fields.',
    'Review employment, document, attendance, and leave decisions.',
    'Approve HR access requests for a director to fulfill.',
    'Record clearance and verify account deactivation before closing offboarding.'
  ],
  limitations: [
    'A different reviewer must decide a document version you uploaded or a request you made.',
    'Directors fulfill account changes. Payroll, bank details, and restricted cases are unavailable.'
  ],
  sections: [
    {
      id: 'hr-site-workers',
      title: 'Register and allocate a site worker',
      icon: '🏗️',
      content: 'Open Site Workforce. Check the trade and headcount, search for an existing record, then register the worker without a login. Assign a published shift before deployment. A director reviews salary proposals. Use the worker profile to change identity or propose a new amount.'
    },
    {
      id: 'hr-account-handoff',
      title: 'Account handoff',
      icon: '🔐',
      steps: [
        {
          step: 1,
          action: 'Review the employee draft',
          detail: 'Confirm the work email, employee code, and phone.'
        },
        {
          step: 2,
          action: 'Approve the request',
          detail: 'Review the requested role and reason under Access & Workbook.'
        },
        {
          step: 3,
          action: 'Check fulfillment',
          detail: 'A director completes the approved request under Access & Workbook.'
        }
      ]
    },
    {
      id: 'hr-file-review',
      title: 'Review a personnel document',
      icon: '📄',
      content:
        'Open Docs & Compliance and review a pending version. An approved replacement supersedes the active version.'
    },
    {
      id: 'hr-project-assignment',
      title: 'Request a project assignment',
      icon: '📋',
      content:
        'In Directory & Org, inspect an employee with a linked portal account. Under Project assignment requests, find the project, choose whether to add or remove team access, and provide a reason. An authorized project manager or director reviews the request on the project Team tab. Return to My requests to see the decision.'
    },
    {
      id: 'hr-probation-review',
      title: 'Record a probation decision',
      icon: '📋',
      content:
        'In Recruitment, open the completed onboarding case and start its dated probation period. To extend it, record the new end date and reason. To confirm employment, record the reason and choose the agreed employment category if the record still uses Probation. Use Offboarding for a separation.'
    },
    {
      id: 'hr-candidate-cv',
      title: 'Review a candidate CV',
      icon: '📄',
      content:
        'Open Recruitment and find Candidate CVs. Select the candidate and upload the confidential file. A different HR Manager downloads the pending version for review and records the decision. Upload a replacement to keep the version history together.'
    },
    {
      id: 'hr-requisitions-offers',
      title: 'Manage requisitions and versioned offers',
      icon: '📝',
      content:
        'Enter the requested headcount when creating a requisition. To reject a submitted requisition, record the reason on the requisition row. For offers, optionally set an acceptance deadline; past-deadline offers must be marked expired or reissued with new terms. Reissuing preserves the superseded version in history and blocks stale acceptance or conversion.'
    },
    {
      id: 'hr-letter-preview',
      title: 'Preview an employee letter',
      icon: '📄',
      content:
        'Open Policies & Requests and find HR letters. Save a template, find the employee by name or code, choose both records and select Preview letter. Employee details come from the directory. Review the preview before sharing it through the request or personnel document workflow.'
    },
    {
      id: 'hr-calendar-review',
      title: 'Review and publish a work calendar',
      icon: '📅',
      content:
        'In Attendance, open Work calendars, holidays and shifts. Verify the submitted workdays, effective dates, timezone and holidays. Approve a calendar prepared by another person, then publish it before assigning shifts. To change a published schedule, see Change rest days or final-day rules.'
    },
    {
      id: 'hr-shift-correction',
      title: 'Correct a worker’s shift or site',
      icon: '🔁',
      content:
        'In Attendance, open Work calendars, holidays and shifts, then use Find a shift. A shift marked No project does not put the worker on a site attendance roster. Select Change shift, then move it to another project or stop it from a chosen day, and give a reason. Earlier days stay as they are. To correct the hours, calendar or worker, stop the shift and add a new one with the right Site project.'
    },
    {
      id: 'hr-rest-and-final-day',
      title: 'Change rest days or final-day rules',
      icon: '🌙',
      content:
        'Workers are not counted as missing on rest days or holidays in their shift’s calendar, but work on those days can still be recorded. To change rest days, prepare a new calendar that starts on a future date and runs at least to the end of the current one. The Sri Lanka and Maldives buttons fill in a starting point. Tick Require attendance on rest days and holidays only if every day must be marked. After another HR Manager approves it, choose Publish and replace. The last working day can always be recorded. In Leave policies, Count the last working day controls whether it earns leave.'
    }
  ]
};

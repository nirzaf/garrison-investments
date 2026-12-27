import { defineGuide } from '../types';

export const workforceHelp = {
  identityCountry: {
    label: 'Passport issuer',
    text: 'Use the two-letter country code of the issuing authority. A matching passport and issuer will prevent a duplicate registration.'
  },
  shiftWindow: {
    label: 'Shift dates',
    text: 'Choose a published calendar covering the full shift. Leave the end blank to use the calendar end. A primary project alone does not put a worker on the roster.'
  }
};
export const workforceGuides = {
  workers: defineGuide({
    label: 'Site workforce',
    purpose: 'Manage employees who work on site without a portal account.',
    steps: {
      create:
        'Check the register first. Choose an active trade with capacity and enter verified passport details and basic salary. A director must review the proposal.',
      edit: 'Open a worker to update their phone or trade. Ask the HR Manager to handle employment changes.',
      allocate:
        'Assign a project and published shift. To transfer, choose the first day at the new site. End and replace the shift if calendars differ.',
      pay: 'Enter the new amount and start date. Check the salary register for the independent decision.',
      categories: 'Set the authorized headcount for each trade before deploying a team.'
    }
  }),
  salaryReview: defineGuide({
    label: 'Site salary decisions',
    purpose: 'Review pending site-worker salary proposals independently.',
    steps: {
      decide:
        'Check the worker, start date, amount, currency and pay frequency against the authorization. Reject discrepancies with a reason.'
    }
  }),
  workforceReport: defineGuide({
    label: 'Workforce attendance report',
    purpose: 'Compare daily staffing and independent review progress across accessible sites.',
    steps: {
      filter:
        'Run up to 31 days. Each expected worker counts once per day. Unmarked means no site submission. Only confirmed rows passed both reviews.',
      group:
        'Choose a breakdown and select a group to inspect its workers. Project changes refer to consecutive observations within the selected scope.',
      export:
        'PDF and Excel include all matching rows, regardless of the group you opened. Narrow the dates if the export is too large.'
    }
  })
};
export const workforceSources = {
  workers: 'SiteWorkforce.tsx and services/site_workforce.py',
  salaryReview: 'SiteWorkforce.decide_salary',
  workforceReport: 'services/workforce_report.py:report',
  identityCountry: 'SiteWorkforce.save_identity',
  shiftWindow: 'SiteWorkforce.allocate'
};

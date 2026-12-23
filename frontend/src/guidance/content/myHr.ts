import { defineGuide } from '../types';

export const myHrHelp = {
  myLeaveBalance: {
    label: 'Leave entitlement to date',
    text: 'Entitlement to date shows what has accrued under the current policy. Check the available balance before planning leave.'
  }
} as const;

export const myHrGuides = {
  myHr: defineGuide({
    label: 'My HR',
    purpose: 'Your own HR record, leave, attendance and requests.',
    steps: {
      overview: 'Use the self-service sections to find your records.',
      contact: 'Update your contact details, then save. Ask HR to correct anything you cannot edit.',
      leave: 'Check the balances and current status of your own leave requests.',
      request: {
        text: 'Choose leave dates and an available type before submitting.',
        result: 'Your supervisor decides, and the status changes here.',
        avoid: 'treating a submitted request as approved'
      },
      edit: 'Use Edit leave request to revise your own draft or rejected request.',
      cancel: 'Use Cancel leave only on a request that shows that action.',
      attendance: 'If a day is wrong, use Request an attendance correction and explain why.',
      requests: 'Send HR a request with a clear subject. Their response appears in the same place.',
      policies: 'Read each published policy, then acknowledge the edition.'
    },
    offline: ['overview', 'leave']
  }),
  leaveApprovals: defineGuide({
    label: 'Leave approvals',
    purpose: 'Leave requests from people who report to you.',
    steps: {
      decide: {
        text: 'Check the dates and team cover, then approve or reject with a note.',
        result: 'Your decision is final and the employee sees it.'
      }
    }
  }),
  managerReviews: defineGuide({
    label: 'Line-manager reviews',
    purpose: 'Advice to HR on requests from people who report to you.',
    steps: {
      recommend: {
        text: 'Recommend the request, or flag it for HR if something needs checking.',
        result: 'HR makes the final decision.'
      }
    }
  }),
  timeRequests: defineGuide({
    label: 'My time requests',
    purpose: 'Send your own timesheets and overtime to HR.',
    steps: {
      submit: 'Choose the request type, enter the dates and hours, then submit.',
      correct: 'Use Edit timesheet to correct and resubmit one that was returned.'
    }
  })
};

export const myHrSources = {
  myHr: 'HRMePage.tsx:sectionResources, editLeave; schemas/hr.py:LeaveRequestAllowedAction',
  leaveApprovals: 'HRMeWorkflowPanel.tsx:SupervisorLeaveQueue',
  managerReviews: 'HRMeWorkflowPanel.tsx:ManagerReviewQueue',
  timeRequests: 'HRMeWorkflowPanel.tsx:My time requests',
  myLeaveBalance: 'schemas/hr.py:LeaveBalanceItem'
};

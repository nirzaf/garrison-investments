import { defineGuide } from '../types';

export const hrHelp = {
  leaveRouting: {
    label: 'Leave routing',
    text: 'Routing determines who can review a submitted leave request. Needs rerouting or setup filters to submitted requests that require attention.'
  },
  restDays: {
    label: 'Attendance on rest days',
    text: 'Leave this off to expect attendance on scheduled workdays only. Work on a rest day can still be recorded.'
  },
  lastWorkingDay: {
    label: 'Last working day',
    text: 'When this is on, someone who leaves on the last day of a month earns that month’s leave.'
  },
  managedProfile: {
    label: 'Managed entitlement profile',
    text: 'A managed profile applies fixed Garrisons entitlement rules. Choose the generic rules to set your own days and frequency.'
  },
  privateVault: {
    label: 'Private vault',
    text: 'Identity details are encrypted. Reveal them only when needed. Each reveal is recorded.'
  },
  managerReview: {
    label: 'Line-manager review',
    text: 'Lets the employee’s current manager recommend future requests. HR still decides. Changing the manager clears it.'
  },
  openingBalance: {
    label: 'Opening leave balance',
    text: 'The leave an employee already had before the portal kept their record. Enter it once, from verified HR records.'
  },
  headcount: {
    label: 'Requested headcount',
    text: 'The number of people to hire. The requisition is filled when that many offers become employees.'
  }
} as const;

export const hrGuides = {
  workspace: defineGuide({
    label: 'HR workspace',
    purpose: 'Employee records and HR work, grouped into the tabs your role can open.',
    steps: {
      overview: 'Use Overview to review the workforce and attendance summaries.',
      directory: {
        text: 'Find an employee in the directory and select their record.',
        result: 'Their details and available actions open beside the list.'
      },
      createEmployee: {
        text: 'Add the department and position first, then create the employee.',
        result: 'The record starts as a draft until it is activated.'
      },
      dataQuality: 'Check the data quality findings and correct the listed employee records.',
      access: 'Use this tab to request, review or fulfill portal account changes.',
      recruitment: 'Start with a requisition, then add candidates, interviews and offers in order.',
      documents: 'Upload employee and policy files here, and watch for documents about to expire.',
      attendance: 'Publish a work calendar first, then add shifts, roster days and time records.',
      leave: 'Set up leave types and policies first, then review requests.',
      training: 'Add courses, set who must take them, then enroll and verify employees.',
      performance: 'Open a review cycle, add goals, then follow each review.',
      payroll: 'Prepare, review and publish payroll in the order shown on this tab.',
      operations: 'Manage letters, company policies, service requests and offboarding.',
      tabs: 'Use the available tabs to find workforce records.'
    },
    offline: ['tabs', 'overview', 'directory']
  }),
  accessRequests: defineGuide({
    label: 'Portal access requests',
    purpose: 'Changes to portal accounts pass through a request, an HR review and a director.',
    steps: {
      request: {
        text: 'Choose the employee, the change and the role, then submit the request.',
        needs: 'a verified work email, employee code and work phone'
      },
      review: {
        text: 'Check the requested role and reason, then choose HR approve.',
        avoid: 'approving your own request. A different HR Manager must review it.'
      },
      fulfill: {
        text: 'Choose Fulfill access request once HR has approved it.',
        result: 'The account is created or changed. Share a temporary password privately.'
      }
    }
  }),
  workbook: defineGuide({
    label: 'Workbook reconciliation',
    purpose: 'Compare a personnel workbook with the directory before changing anything.',
    steps: {
      preview: 'Choose the file and select Preview workbook. Nothing is saved yet.',
      resolve: 'Check missing emails, existing matches and role mappings in the list of issues.',
      apply: {
        text: 'Apply the reconciliation once the preview is correct.',
        result: 'Employee drafts are created. Portal accounts still need the access request steps.'
      }
    }
  }),
  projectAssignment: defineGuide({
    label: 'Project assignment requests',
    purpose: 'Ask for an employee to join or leave a project team.',
    steps: {
      send: {
        text: 'Find the project, choose add or remove, and give a reason.',
        needs: 'an employee with a linked portal account',
        result: 'The project manager or a director decides on the project’s Team tab.'
      },
      track: 'Check My requests for the decision.'
    }
  }),
  employmentChanges: defineGuide({
    label: 'Reviewed employment changes',
    purpose: 'Transfers, promotions, category changes, renewals and name corrections.',
    steps: {
      propose: {
        text: 'Choose the change type, enter the new details and an effective date.',
        result: 'Another HR Manager reviews it.'
      },
      review: 'Compare the proposal with the employee’s record before approving or rejecting.',
      apply: {
        text: 'On the effective date, choose Apply due employment change.',
        avoid: 'editing the employee after approval. That makes a new proposal necessary.'
      },
      rehire: {
        text: 'Use Propose rehire for someone who left.',
        needs: 'a completed separation marked eligible for rehire'
      }
    }
  }),
  recruitment: defineGuide({
    label: 'Recruitment',
    purpose: 'Take a vacancy from requisition to an accepted offer.',
    steps: {
      requisition: 'Create a requisition and have it approved before adding applications.',
      candidate: 'Add the candidate, then an application for the open requisition.',
      interview: {
        text: 'Shortlist the application, schedule an interview and record it as completed.',
        avoid: 'inviting the wrong person. Check the employee code when names match.'
      },
      offer: {
        text: 'Draft the offer after the evaluation is recorded.',
        result: 'An accepted offer can start onboarding.'
      }
    }
  }),
  applications: defineGuide({
    label: 'Applications and interviews',
    purpose: 'Move each application forward, or close it with a recorded reason.',
    steps: {
      advance: 'Move an application to screening, then choose Shortlist application.',
      schedule: 'Schedule an interview, then choose Record interview completed.',
      withdraw: {
        text: 'Use Withdraw application when the candidate steps back.',
        result: 'Its interviews are cancelled and its open offers close.'
      },
      reject: {
        text: 'Reject the application with an internal reason.',
        result: 'The candidate is not told. Prepare Candidate correspondence separately.'
      }
    }
  }),
  probation: defineGuide({
    label: 'Probation decision',
    purpose: 'Confirm the employee, or extend probation to a later date.',
    steps: {
      decide: {
        text: 'Choose the outcome and record the reason.',
        needs: 'a finished onboarding checklist',
        result: 'The decision is kept in the employee’s history.',
        avoid: 'using this to end employment. Use Offboarding instead.'
      }
    }
  }),
  candidateFiles: defineGuide({
    label: 'Candidate files',
    purpose: 'Confidential candidate files, checked by a second HR Manager.',
    steps: {
      upload: 'Find the candidate, then upload the file.',
      review: {
        text: 'Download the pending version, check it, then approve or reject it.',
        needs: 'a reviewer who did not upload it'
      }
    }
  }),
  offer: defineGuide({
    label: 'Recruitment offer',
    purpose: 'The next step for this offer, from draft to onboarding.',
    steps: {
      pending_approval: 'Review the saved draft before sending it for approval.',
      approved: 'Approve the reviewed offer before recording its issue.',
      issued: 'Mark the offer issued when it has been sent to the candidate.',
      accepted: 'Record acceptance after the candidate confirms it.',
      expired: 'Mark the offer expired if the response deadline has passed.',
      reissue: 'Reissue the offer to save a new version and keep the prior version in the record.',
      convert: {
        text: 'Enter the verified employee details to start onboarding from this accepted offer.',
        needs: 'an open requisition with a vacancy'
      }
    }
  }),
  onboarding: defineGuide({
    label: 'Onboarding checklist',
    purpose: 'The checks to finish before this person’s employment is active.',
    steps: {
      complete: 'Add evidence before completing an outstanding onboarding task.'
    }
  }),
  time: defineGuide({
    label: 'Attendance and time',
    purpose: 'Attendance, corrections, timesheets and overtime recorded by HR.',
    steps: {
      record: {
        text: 'Choose a record type and employee, enter the date and hours, then save.',
        avoid: 'entering site workers here. Their attendance comes from Site attendance.'
      },
      review: {
        text: 'Approve or return each waiting record. Give a reason when you return one.',
        result: 'Approved time can be used for payroll.'
      },
      correct: 'Use Attendance correction to fix a recorded day.'
    }
  }),
  attendanceImport: defineGuide({
    label: 'Attendance import',
    purpose: 'Load many attendance records from a CSV file.',
    steps: {
      header: 'Download the CSV header and keep its columns in the same order.',
      preview: 'Choose Preview attendance and correct any row it lists.',
      apply: { text: 'Choose Apply attendance import.', result: 'The rows join the records waiting for review.' }
    }
  }),
  schedules: defineGuide({
    label: 'Work calendars and shifts',
    purpose: 'Calendars set workdays and holidays. Shifts place each worker on a calendar and site.',
    steps: {
      calendar: {
        text: 'Create a calendar, submit it, have another person approve it, then publish it.',
        needs: 'workdays, daily hours, a timezone and dates'
      },
      replace: {
        text: 'To change rest days, publish a new calendar that starts on a future date.',
        result: 'The current calendar ends the day before and later shifts move across.'
      },
      shift: {
        text: 'Add an employee shift on a published calendar.',
        avoid: 'leaving Site project empty for a site worker. They would not appear on the site’s attendance.'
      },
      changeShift: 'Use Change shift to move a worker to another project or stop the shift.'
    }
  }),
  roster: defineGuide({
    label: 'Workforce roster',
    purpose: 'Put one employee on a project for one day.',
    steps: {
      allocate: {
        text: 'Choose the employee, project and date, then Allocate shift.',
        needs: 'a published calendar or shift that covers the date',
        result: 'The worker appears on that day’s site attendance.'
      },
      cancel: 'View the roster for the dates, then use Cancel allocation and give a reason.'
    }
  }),
  leavePolicies: defineGuide({
    label: 'Leave policies',
    purpose: 'A policy decides how many days a leave type gives, and to whom.',
    steps: {
      propose: {
        text: 'Choose the leave type and rules, then propose the policy.',
        needs: 'an approved written policy and an effective date'
      },
      review: {
        text: 'Another HR Manager checks the rules and approves or rejects them.',
        result: 'Employees can request the leave type once its policy is approved and effective.'
      }
    }
  }),
  leaveBalances: defineGuide({
    label: 'Leave balance changes',
    purpose: 'Check a balance change before it is posted. Posted entries stay on the record.',
    steps: {
      preview: 'Choose the employee, leave type and period, then preview the change.',
      accrual: {
        text: 'Confirm the accrual if the days match the approved policy.',
        result: 'The days are added to the balance.'
      },
      baseline: {
        text: 'Enter the verified balance and the credits it already includes.',
        avoid: 'estimating dates or days. Use the verified HR source.'
      },
      rollover: {
        text: 'Confirm the rollover when every request for the year is settled.',
        result: 'That leave year closes for this employee and leave type.'
      }
    }
  }),
  leaveEvidence: defineGuide({
    label: 'Legacy leave work dates',
    purpose: 'Add missing workdays to older approved leave that spans two months.',
    steps: {
      find: 'Use Find leave with missing work dates, then open a request.',
      propose: {
        text: 'Enter the workdays shown in the historical evidence.',
        result: 'A different reviewer approves or rejects the dates.'
      }
    }
  }),
  leave: defineGuide({
    label: 'Leave requests',
    purpose: 'Leave waiting for a decision, and requests that need a new reviewer.',
    steps: {
      find: 'Filter the leave queue by status or select Needs rerouting or setup.',
      review: 'Check the dates and routing before deciding an assigned request.',
      reroute: {
        text: 'Check the current route before changing it.',
        avoid: 'taking over a request its supervisor can still decide'
      },
      reverse: 'Use Reverse approved leave to return the days when approved leave is not taken.'
    },
    offline: ['find']
  }),
  training: defineGuide({
    label: 'Training',
    purpose: 'Courses, who must take them, and verified certificates.',
    steps: {
      course: 'Create the course before enrolling anyone.',
      rules: {
        text: 'Under Mandatory training rules, choose a course and a position, site or both.',
        result: 'A rule with both applies only to employees who match both.'
      },
      enroll: 'Find the employee, choose the course and select Enroll employee.',
      verify: {
        text: 'Upload the certificate, have it approved, then choose Verify completion.',
        avoid: 'verifying without approved evidence'
      }
    }
  }),
  letters: defineGuide({
    label: 'HR letters',
    purpose: 'Letters made from templates, checked by a second person before issue.',
    steps: {
      template: {
        text: 'Create a template using the placeholders listed on the form.',
        avoid: 'typing one employee’s details into a template'
      },
      preview: 'Choose the template and employee, then preview the letter.',
      review: {
        text: 'Save the draft for independent review.',
        result: 'Once issued, the employee can open it in My HR.'
      }
    }
  }),
  policies: defineGuide({
    label: 'HR policies',
    purpose: 'Company policies that employees read and acknowledge in My HR.',
    steps: {
      read: 'Check the current edition and its effective date.',
      publish: {
        text: 'Enter the edition, attach the approved file and choose Publish policy.',
        needs: 'a company policy file already approved under Docs & Compliance'
      },
      replace: 'For a new edition, choose the one it replaces.'
    }
  }),
  serviceRequests: defineGuide({
    label: 'Service requests',
    purpose: 'Questions and requests employees send to HR.',
    steps: {
      assign: 'Assign the request and give a handoff reason.',
      respond: {
        text: 'Write the response, attach an issued letter if needed, then complete the request.',
        result: 'The employee sees your response and can reopen the request.',
        avoid: 'internal notes in the response. The employee reads it.'
      }
    }
  }),
  offboarding: defineGuide({
    label: 'Offboarding',
    purpose: 'The clearances to finish when someone leaves.',
    steps: {
      start: {
        text: 'Choose the employee, separation type and last working day.',
        result: 'Attendance can still be recorded up to and including the last working day.'
      },
      clear: 'Record each clearance with its evidence reference.',
      complete: {
        text: 'Set rehire eligibility and choose Complete offboarding.',
        needs: 'every clearance recorded, and portal access removed by a director'
      }
    }
  }),
  directorOffboarding: defineGuide({
    label: 'Offboarding handover',
    purpose: 'IT handover and settlement checks for someone who is leaving.',
    steps: {
      open: 'Enter the case ID that HR gave you.',
      custody: 'Record each device as returned, outstanding or waived, with an evidence reference.',
      settlement: {
        text: 'Propose the settlement outcome with its evidence reference.',
        result: 'A different director reviews it.'
      }
    }
  }),
  cases: defineGuide({
    label: 'Employee relations',
    purpose: 'Restricted cases. You see only the cases you opened.',
    steps: {
      open: {
        text: 'Enter a case code, type, title and the facts, then open the case.',
        avoid: 'putting names or details in the title. Keep them in the case details.'
      },
      update: 'Choose Review case, set the new status and add resolution notes.',
      close: 'Close a case only when its resolution is final. A closed case cannot be edited.'
    }
  })
};

export const hrSources = {
  workspace: 'HRWorkspacePage.tsx:tabs',
  accessRequests: 'HRAccessForms.tsx:canRequest, canReview, canFulfill',
  workbook: 'HRWorkbookPanel.tsx',
  projectAssignment: 'HRProjectAssignments.tsx; docs/HR_WORKFORCE.md:Project assignments',
  employmentChanges: 'HREmploymentChanges.tsx; docs/HR_WORKFORCE.md:Reviewed employment changes',
  recruitment: 'HRHiringPanel.tsx; docs/HR_WORKFORCE.md:Recruitment',
  applications: 'HRHiringPanel.tsx; docs/HR_WORKFORCE.md:Application shortlist, Application withdrawal',
  probation: 'HRProbationReview.tsx; docs/HR_WORKFORCE.md:Probation',
  candidateFiles: 'HRCandidateCVs.tsx:canReview',
  offer: 'HRHiringPanel.tsx:OfferRecord.allowed_actions',
  onboarding: 'HRHiringPanel.tsx:OnboardingCaseRecord.can_complete_tasks',
  time: 'HRTimePanel.tsx:canReview',
  attendanceImport: 'HRAttendanceImport.tsx',
  schedules: 'HRWorkCalendar.tsx; docs/HR_WORKFORCE.md:Rest days and the last working day',
  roster: 'HRRoster.tsx',
  leavePolicies: 'HRLeavePolicies.tsx',
  leaveBalances: 'HRLeaveAccrual.tsx; HRLeaveBaseline.tsx; HRLeaveRollover.tsx',
  leaveEvidence: 'HRLeaveDateEvidence.tsx:can_propose, can_review',
  leave: 'services/hr_workforce_service.py:leave_request_allowed_actions',
  training: 'HRTraining.tsx; HRTrainingRequirements.tsx',
  letters: 'HRLettersPanel.tsx:canCreate, canRender, canIssue',
  policies: 'HRPolicyPublication.tsx:canPublish',
  serviceRequests: 'HRWorkspacePage.tsx:canLoadServiceRequests',
  offboarding: 'HROffboarding.tsx; docs/HR_WORKFORCE.md:Offboarding',
  directorOffboarding: 'HROffboardingCustody.tsx; HRSeparationSettlement.tsx',
  cases: 'HRCasePage.tsx; docs/HR_WORKFORCE.md:Restricted employee-relations cases',
  leaveRouting: 'schemas/hr.py:LeaveRequestDecisionState',
  restDays: 'models/hr.py:HrWorkCalendar.expect_attendance_on_rest_days',
  lastWorkingDay: 'models/hr.py:HrLeavePolicy.count_last_working_day',
  managedProfile: 'HRLeavePolicies.tsx:Garrisons managed entitlement profile',
  privateVault: 'HRWorkspacePage.tsx:Encrypted Private Vault',
  managerReview: 'docs/HR_WORKFORCE.md:Line-manager review and employee time submission',
  openingBalance: 'HRWorkspacePage.tsx:opening_balance',
  headcount: 'docs/HR_WORKFORCE.md:Recruitment'
};

import { defineGuide } from '../types';

export const supportHelp = {
  custodyMode: {
    label: 'Custody mode',
    text: 'Single-owner custody lets one owner confirm changes with a passkey. Paired custody needs a second operator to review them.'
  },
  recoveryPosture: {
    label: 'Recovery posture',
    text: 'The overall state of backups and restore drills. A backup alone does not prove that a restore works.'
  },
  permissionKey: {
    label: 'Permission key',
    text: 'The exact permission name, such as financial:view. Read it from the person’s profile or the role matrix.'
  },
  viewType: {
    label: 'View type',
    text: 'Each type shows one masked, read-only part of the account. None of them signs you in as the person.'
  },
  requestId: {
    label: 'Request ID',
    text: 'The reference shown with a portal error. It must already be linked to this case.'
  }
} as const;

export const supportGuides = {
  overview: defineGuide({
    label: 'Overview',
    purpose: 'Current signals from the systems you can monitor, and the tools for acting on them.',
    steps: {
      read: {
        text: 'Check each card and the time it was observed.',
        avoid: 'reading “Unavailable” as healthy. The source could not be checked.'
      },
      tools: 'Choose a link to open the section that has the details.'
    }
  }),
  people: defineGuide({
    label: 'People & Access',
    purpose: 'Business accounts, their role, project access and sign-in state.',
    steps: {
      find: 'Search by name, email or code, then choose Open User 360.',
      create: {
        text: 'Choose Create or invite user, enter the details and preview the change.',
        needs: 'a verified email address and a business role',
        result: 'Confirm with your passkey to create the account.'
      },
      bulk: {
        text: 'Select several people to apply one lifecycle change to all of them.',
        avoid: 'mixing people who need different outcomes'
      }
    }
  }),
  userProfile: defineGuide({
    label: 'User 360',
    purpose: 'One person’s access, sessions and recovery, with the reason for each limit.',
    steps: {
      diagnose: 'Choose a project under “Why can’t this person access a project?” to see the cause.',
      change: {
        text: 'Give a reason and prepare the change, then check the before and after states.',
        result: 'Nothing changes until you confirm with your passkey.'
      },
      sessions: 'Revoke one session, or all of them if the account may be compromised.',
      recovery: {
        text: 'Choose Send recovery instructions when someone cannot sign in.',
        needs: 'a verified recovery email on the account'
      },
      preview: {
        text: 'Use View as User for a masked, read-only preview.',
        needs: 'an open support case for this person'
      }
    }
  }),
  operations: defineGuide({
    label: 'Projects & Operations',
    purpose: 'Company activity, background jobs and service health.',
    steps: {
      analytics: 'Read the oversight figures. Add a case ID to limit them to one case.',
      jobs: 'Choose a window and queue, then look for failed or stale work.',
      retry: {
        text: 'Under job re-queue, enter the job source, its ID and a reason.',
        result: 'The original job runs again after you confirm with your passkey.',
        avoid: 'retrying before the cause is fixed'
      },
      inspect: 'Use the data inspector to look up registered, non-sensitive records.',
      health: 'Choose Check service health to test each dependency now.'
    }
  }),
  support: defineGuide({
    label: 'Support & Audit',
    purpose: 'Cases, and the evidence and account actions that belong to them.',
    steps: {
      incidents: 'Load the incident summary to see repeated failures in the window.',
      cases: 'Create or open a case first. The other tools ask for its reference.',
      account: 'Look up the case account to check its role, state and recent sign-ins.',
      review: {
        text: 'Load an account action by its references to review or carry it out.',
        avoid: 'approving an action you have not compared with the case'
      },
      view: 'Load a reviewed support view with its approved reference.',
      audit: 'Read the case audit to see who did what in the case.',
      logs: 'Search request evidence with the case reference and request ID.'
    }
  }),
  cases: defineGuide({
    label: 'Support cases',
    purpose: 'A case records why support access is needed and limits what it covers.',
    steps: {
      create: {
        text: 'Enter the incident reference, severity and reason, then create the case.',
        avoid: 'personal details in the reason'
      },
      investigate: 'Choose Start investigation on the open case, with a reason.',
      mitigate: 'Choose Mark mitigated when the impact has stopped, with a reason.',
      propose: {
        text: 'Use Propose case action to add the person, project or event the case needs.',
        result: 'The action applies once it is confirmed or reviewed.'
      }
    }
  }),
  evidence: defineGuide({
    label: 'Evidence export',
    purpose: 'A checked file of request evidence for one case.',
    steps: {
      request: {
        text: 'Enter the case, linked request, window and purpose, then request the export.',
        result: 'It must be approved before it can be downloaded.'
      },
      download: {
        text: 'Enter the export reference, choose Download once and confirm with your passkey.',
        avoid: 'starting the download before you are ready to save it. It works once.'
      }
    }
  }),
  feedback: defineGuide({
    label: 'Feedback inbox',
    purpose: 'Reports and suggestions sent from the business portal.',
    steps: {
      read: 'Open a report to read it and see any failed request summaries.',
      triage: {
        text: 'Set the status to Investigating, then Resolved when the work is done.',
        avoid: 'copying report text into public issues'
      }
    }
  }),
  recovery: defineGuide({
    label: 'Recovery',
    purpose: 'Backups, restore drills and account recovery requests.',
    steps: {
      posture: 'Choose Check recovery posture to see the last backup and restore drill.',
      backup: {
        text: 'Choose Back up now to capture a complete recovery set.',
        result: 'Saving pauses briefly while the set is captured.'
      },
      restore: {
        text: 'Choose a verified restore point, then check the destination before confirming.',
        result: 'It restores to an isolated copy, not the live portal.'
      },
      account: 'Enter the case ID and action reference to see whether a recovery was delivered.'
    }
  }),
  settings: defineGuide({
    label: 'Settings',
    purpose: 'Runtime configuration, and the few display settings that can be changed here.',
    steps: {
      check: 'Choose Check configuration posture to see the running configuration.',
      edit: {
        text: 'Choose Edit setting, enter the value and a reason, then preview the change.',
        result: 'It applies after you confirm with your passkey.'
      },
      locked: 'Security, secret and audit retention settings stay locked here.'
    }
  }),
  security: defineGuide({
    label: 'Owner Security',
    purpose: 'Your own session, passkeys and recent technical sign-ins.',
    steps: {
      check: {
        text: 'Refresh the posture, then check your passkeys and recent sign-ins.',
        avoid: 'relying on a single passkey. Losing it can lock you out.'
      },
      custody: 'Use Operator custody to change another operator’s access.'
    }
  }),
  custody: defineGuide({
    label: 'Operator custody',
    purpose: 'Changes to operators, their capabilities and their passkeys.',
    steps: {
      propose: {
        text: 'Choose the action and operator, then create the proposal.',
        result: 'You get a proposal reference to share with the reviewer.'
      },
      decide: 'Enter the proposal reference, choose the decision and confirm with your passkey.',
      invite: {
        text: 'Send each device invitation through the approved private channel.',
        avoid: 'waiting. An invitation expires after 10 minutes.'
      }
    }
  })
};

export const supportSources = {
  overview: 'SupportCockpit.tsx:capabilities',
  people: 'SupportUsersPage.tsx:canReadDirectory, canManageAccounts',
  userProfile: 'SupportUserDetailPage.tsx:available_actions; docs/ROLES_AND_PERMISSIONS.md:View as User',
  operations: 'SupportShell.tsx:operations',
  support: 'SupportShell.tsx:support',
  cases: 'SupportCasesPanel.tsx; SupportCaseActionsPanel.tsx',
  evidence: 'SupportEvidenceExportPanel.tsx',
  feedback: 'SupportFeedbackInbox.tsx; docs/LOGGING_AND_REMOTE_CLI.md:User feedback and triage',
  recovery: 'SupportRecoverySets.tsx; SupportBackupsPanel.tsx; SupportRecoveryStatusPanel.tsx',
  settings: 'SupportConfigPanel.tsx; SupportSafeSettingsPanel.tsx:canManage',
  security: 'SupportOwnerSecurityPanel.tsx:canManageOperators',
  custody: 'SupportCustodyPanel.tsx',
  custodyMode: 'SupportOwnerSecurityPanel.tsx:custody_mode',
  recoveryPosture: 'SupportBackupsPanel.tsx:overall_recovery_posture',
  permissionKey: 'SupportPolicyExplainPanel.tsx:permissionKey',
  viewType: 'SupportPermissionViewPanel.tsx:Adapter',
  requestId: 'docs/LOGGING_AND_REMOTE_CLI.md:Support request evidence'
};
